"""Set up a repo for the sdd flow; the `init` skill runs it.

Usage:
  sdd-init detect                          print a proposed .claude/sdd.json for this repo as
                                           JSON, then `#` lines with what each adapter needs
  sdd-init apply <sdd.json file | ->       write the repo's sdd files from that config
                 [--local-templates]       and copy the spec and plan templates to
                                           <specs>/_template/

`apply` writes `.claude/sdd.json`, the overlay (`docs.overlay`), the root `INSIGHTS.md`, the
skills index `.claude/skills/README.md`, and `check.sh` in each project whose `check` is
`./check.sh` and that has none. It never overwrites a file: it reports the ones it kept. Then
it prints what each adapter needs and the `CLAUDE.md` and `permissions.deny` snippets, since a
plugin can't ship either. Exit 2 on a config error.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

from sdd import config as sdd_config
from sdd.adapters import Stage, builtin_adapters

SKIP = {"docs", "node_modules", "dist", "build", "vendor", "target", "venv", "tests", "test", "scripts"}
BUILD_FILES = (
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "Gemfile",
    "composer.json",
    "mix.exs",
    "CMakeLists.txt",
    "Makefile",
    "package.json",
    "setup.py",
)
SECRETS_KEEP = ".claude/settings.local.json"


def stack(folder: Path) -> str | None:
    """The adapter a folder's files show: a built-in one, else `generic` for any build file."""
    for adapter in builtin_adapters():
        if adapter.name != "generic" and adapter.detect(folder):
            return adapter.name
    return "generic" if any((folder / name).is_file() for name in BUILD_FILES) else None


def subfolders(folder: Path) -> list[Path]:
    return sorted(
        sub for sub in folder.iterdir() if sub.is_dir() and not sub.name.startswith((".", "_")) and sub.name not in SKIP
    )


def parts(folder: Path, adapter: str) -> dict:
    """Subfolders with a stack other than the project's own."""
    found = {}
    for sub in subfolders(folder):
        name = stack(sub)
        if name and name != adapter:
            found[sub.name] = {"adapter": name}
    return found


def stage_letters(names: list[str]) -> str:
    letters = "".join(dict.fromkeys(name[0].upper() for name in names if name[:1].isalpha()))
    return letters if len(letters) == len(names) and letters else "S"


def detect(root: Path) -> dict:
    """A proposed sdd.json: the root as one project when it has a stack, else each top-level
    folder that has one; a project's subfolders with another stack become its parts."""
    projects: dict[str, dict] = {}
    own = stack(root)
    if own:
        projects[root.name] = {"path": ".", "adapter": own}
        if found := parts(root, own):
            projects[root.name]["parts"] = found
    else:
        for folder in subfolders(root):
            if name := stack(folder):
                projects[folder.name] = {"adapter": name}
                if found := parts(folder, name):
                    projects[folder.name]["parts"] = found
    letters = stage_letters(list(projects))
    roadmaps = [f"roadmap-{name}.md" for name in projects] if len(projects) > 1 and letters != "S" else ["roadmap.md"]
    return {
        "owner_term": "owner",
        "timezone": "UTC",
        "docs": {
            "root": "docs",
            "overlay": "docs/README.md",
            "specs": "docs/specs",
            "numbered": {"REQ": "product.md", "ARCH": "architecture.md", "DEV": "roadmap.md"},
            "requirements": ["REQ"],
            "roadmaps": roadmaps,
            "stage_letters": letters,
            "tooling_folder": "tooling",
        },
        "projects": projects,
        "git": {
            "guard": True,
            "branch_prefix": "feature/",
            "exempt_agents": ["sdd:spec-editor"],
            "never_stage": ["**/.env", SECRETS_KEEP],
        },
    }


def needs(cfg: sdd_config.Config) -> list[str]:
    """What each project's and part's adapter needs, one line each."""
    lines = []
    for project in cfg.projects.values():
        for label, adapter in [(project.name, project.adapter)] + [
            (f"{project.name}/{part.name}", part.adapter) for part in project.parts
        ]:
            if adapter.needs:
                lines.append(f"{label} ({adapter.name}) needs {adapter.needs}")
    return lines


def rel(path: Path, start: Path) -> str:
    return Path(os.path.relpath(path, start)).as_posix()


def layout(cfg: sdd_config.Config) -> str:
    """The overlay's layout table rows (conventions 1.2), from the config."""
    docs = cfg.docs_root
    stage_ids = ", ".join(f"`{letter}0.1`" for letter in cfg.stage_letters) or "—"
    stages = 'stages, their items and "Done when"'
    holds = {
        "ARCH": "Overall structure: projects and module boundaries, contracts, data flow, tech stack, deploy, invariants",
        "DEV": "Order of work and stage status",
    }
    rows: list[tuple[list[str], str, str]] = []
    order = [*cfg.requirements, *(p for p in cfg.numbered if p not in cfg.requirements)]
    for prefix in order:
        path = cfg.numbered[prefix]
        text = holds.get(prefix, "What the product does and for whom" if prefix in cfg.requirements else "Numbered doc")
        ids = f"`{prefix}-3.1`"
        if path in cfg.roadmaps:
            text, ids = f"{text}; {stages}", f"{ids}, {stage_ids}"
        rows.append(([rel(path, docs)], text, ids))
    rows.insert(len(cfg.requirements), (["glossary.md"], "Product and domain terms", "—"))
    numbered = set(cfg.numbered.values())
    rows += [([rel(r, docs)], stages[0].upper() + stages[1:], stage_ids) for r in cfg.roadmaps if r not in numbered]
    specs = rel(cfg.specs, docs)
    rows += [
        (
            [f"{specs}/<project>/main-spec.md"],
            "How one project is built: concepts, module map, decisions and the building blocks that become its feature specs. Permanent",
            "`D-1`",
        ),
        (
            [f"{specs}/<project>/<stage-id>-<slug>/spec.md"],
            "Feature spec for one stage item or a tight group. Permanent",
            "`AC-1`, `D-1`",
        ),
        (
            [f"{specs}/<project>/<stage-id>-<slug>/plan.md"],
            "Implementation plan for that spec. Temporary: deleted when the spec is `done`",
            "—",
        ),
        (
            [f"{specs}/{cfg.tooling_folder}/<slug>/"],
            "One piece of repo tooling work: a temporary `plan.md`, and a permanent `spec.md` when the owner asks for one",
            "`AC-1`, `D-1`",
        ),
    ]
    if (cfg.specs / "_template").is_dir():
        rows.append(([f"{specs}/_template/"], "Local templates for `spec.md` and `plan.md`", "—"))
    rows.append((["guides/<slug>.md"], "How-to guides, one task each. Result doc", "—"))
    rows += [
        ([rel(p.path / "README.md", docs)], f"Running and operating `{p.name}`. Result doc", "—")
        for p in cfg.projects.values()
    ]
    folders = [cfg.root, *(p.path for p in cfg.projects.values() if p.path != cfg.root)]
    rows.append(([rel(folder / "INSIGHTS.md", docs) for folder in folders], "Engineering findings", "—"))
    return "\n".join(f"| {', '.join(f'`{path}`' for path in paths)} | {text} | {ids} |" for paths, text, ids in rows)


def check_script(cfg: sdd_config.Config, project: sdd_config.Project) -> str:
    """A check.sh for the project: its adapter's stages, then each part's, run in the part's folder."""
    stages: list[tuple[Stage, str | None]] = [(stage, None) for stage in project.adapter.check_stages(project.path)]
    for part in project.parts:
        stages += [(stage, rel(part.path, project.path)) for stage in part.adapter.check_stages(part.path)]
    used: set[str] = set()
    lines = {"fast": [], "full": []}
    for stage, folder in stages:
        name = stage.name if stage.name not in used else f"{Path(folder or project.name).name}-{stage.name}"
        used.add(name)
        command = f"cd {shlex.quote(folder)} && {stage.command}" if folder else stage.command
        indent = "    " if stage.tier == "full" else ""
        lines[stage.tier].append(f"{indent}check {name} {shlex.quote(command)}")
    text = (sdd_config.TEMPLATES / "check.sh").read_text(encoding="utf-8")
    return text.replace("{{FAST}}", "\n".join(lines["fast"]) or ":").replace(
        "{{FULL}}", "\n".join(lines["full"]) or "    :"
    )


def insights(cfg: sdd_config.Config) -> str:
    folders = [rel(p.path, cfg.root) + "/" for p in cfg.projects.values() if p.path != cfg.root]
    routing = (
        "Findings about several projects or the contract between them, the hosts, or repo tooling. "
        f"A finding about one project ({', '.join(f'`{f}`' for f in folders)}) goes in that project's `INSIGHTS.md`."
        if folders
        else "Findings about this repo: its code, the hosts, and repo tooling."
    )
    text = (sdd_config.TEMPLATES / "INSIGHTS.md").read_text(encoding="utf-8")
    return text.replace("{{SCOPE}}", "repo-wide" if folders else "repo").replace("{{ROUTING}}", routing)


def overlay(cfg: sdd_config.Config) -> str:
    text = (sdd_config.TEMPLATES / "conventions-overlay.md").read_text(encoding="utf-8")
    return (
        text.replace("{{DOCS_ROOT}}", rel(cfg.docs_root, cfg.root))
        .replace("{{SPECS}}", rel(cfg.specs, cfg.root))
        .replace("{{LAYOUT}}", layout(cfg))
    )


def snippets(cfg: sdd_config.Config) -> str:
    checks = "; ".join(
        f"`{project.name}`: `{'' if project.path == cfg.root else f'cd {rel(project.path, cfg.root)} && '}{project.check}` (fast), `{project.check_full}` (full)"
        for project in cfg.projects.values()
    )
    text = (sdd_config.TEMPLATES / "claude-md.md").read_text(encoding="utf-8")
    claude = (
        text.replace("{{OWNER}}", cfg.owner_term)
        .replace("{{OVERLAY}}", rel(cfg.overlay, cfg.root) if cfg.overlay else "none")
        .replace("{{CHECKS}}", checks or "none yet")
    )
    deny = [f"{tool}({path})" for path in cfg.never_stage if path != SECRETS_KEEP for tool in ("Read", "Edit")]
    permissions = json.dumps({"permissions": {"deny": deny}}, indent=2)
    return (
        "## CLAUDE.md: add this section\n\n"
        f"{claude.rstrip()}\n\n"
        "## .claude/settings.json: merge (plugins can't ship permissions; keep only the paths that hold secrets)\n\n"
        f"{permissions}\n"
    )


def write(path: Path, text: str, report: list[str], root: Path, mode: int | None = None) -> None:
    if path.exists():
        report.append(f"kept {rel(path, root)} (exists)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)
    report.append(f"wrote {rel(path, root)}")


def apply(root: Path, settings: dict, local_templates: bool = False) -> list[str]:
    """Writes the repo's sdd files; returns one report line per file."""
    try:
        cfg = sdd_config.from_dict(root, settings)
    except ValueError as error:
        raise sdd_config.ConfigError(str(error)) from error
    report: list[str] = []
    write(root / sdd_config.CONFIG_FILE, json.dumps(settings, indent=2) + "\n", report, root)
    if local_templates:
        for name in ("spec.md", "plan.md"):
            write(
                cfg.specs / "_template" / name, (sdd_config.TEMPLATES / name).read_text(encoding="utf-8"), report, root
            )
    if cfg.overlay:
        write(cfg.overlay, overlay(cfg), report, root)
    write(root / "INSIGHTS.md", insights(cfg), report, root)
    write(
        root / ".claude" / "skills" / "README.md",
        (sdd_config.TEMPLATES / "skills-index.md").read_text(encoding="utf-8"),
        report,
        root,
    )
    for project in cfg.projects.values():
        if project.check.split()[:1] == ["./check.sh"]:
            write(project.path / "check.sh", check_script(cfg, project), report, root, mode=0o755)
        else:
            report.append(f"skipped {project.name} check script: its check is `{project.check}`")
    named = {doc: name for name, doc in [*(("roadmap", path) for path in cfg.roadmaps), *cfg.numbered.items()]}
    for doc, name in named.items():
        if not doc.exists():
            report.append(f"missing {rel(doc, root)} ({name}): named in sdd.json, not written yet")
    return report


def main(argv: list[str]) -> int:
    root = sdd_config.git_root() or Path.cwd()
    try:
        match argv:
            case ["detect"]:
                proposal = detect(root)
                print(json.dumps(proposal, indent=2))
                if (root / sdd_config.CONFIG_FILE).exists():
                    print(f"# {sdd_config.CONFIG_FILE} exists: apply keeps it")
                print("\n".join(f"# {line}" for line in needs(sdd_config.from_dict(root, proposal))))
            case ["apply", source, *rest] if rest in ([], ["--local-templates"]):
                text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
                try:
                    settings = json.loads(text)
                except ValueError as error:
                    raise sdd_config.ConfigError(f"{source}: {error}") from error
                report = apply(root, settings, local_templates=bool(rest))
                cfg = sdd_config.from_dict(root, settings)
                print("\n".join(report + needs(cfg)))
                print()
                print(snippets(cfg), end="")
            case _:
                print(__doc__, file=sys.stderr)
                return 2
    except sdd_config.ConfigError as error:
        print(f"sdd-init: {error}", file=sys.stderr)
        return 2
    return 0
