"""The consuming repo's settings: `.claude/sdd.json` at the git top level, with defaults.

Every path in `sdd.json` is relative to the repo root, except `docs.numbered` and
`docs.roadmaps`, which are relative to `docs.root`.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from sdd.adapters import Adapter, load_adapter

CONFIG_FILE = Path(".claude") / "sdd.json"
PLUGIN = Path(__file__).resolve().parents[2]
TEMPLATES = PLUGIN / "templates"
NEVER = r"(?!x)x"


class ConfigError(Exception):
    """sdd.json is unreadable or names something that doesn't exist."""


@dataclass
class Part:
    """A subfolder of a project with its own stack, such as a web UI inside a Python project."""

    name: str
    path: Path
    adapter: Adapter


@dataclass
class Project:
    name: str
    path: Path
    adapter: Adapter
    check: str = "./check.sh"
    check_full: str = "./check.sh --full"
    parts: list[Part] = field(default_factory=list)

    def adapters(self) -> list[Adapter]:
        """The project's adapter first, then its parts', each once."""
        found: list[Adapter] = []
        for adapter in [self.adapter, *(part.adapter for part in self.parts)]:
            if all(adapter is not seen for seen in found):
                found.append(adapter)
        return found


@dataclass
class Config:
    root: Path
    owner_term: str = "owner"
    timezone: str = "UTC"
    docs_root: Path | None = None
    overlay: Path | None = None
    specs: Path | None = None
    numbered: dict[str, Path] = field(default_factory=dict)
    requirements: tuple[str, ...] = ()
    roadmaps: tuple[Path, ...] = ()
    stage_letters: str = ""
    stageless: tuple[str, ...] = ()
    tooling_folder: str = "tooling"
    max_steps: int = 8
    readme_limit_kb: int = 25
    branch_prefix: str = "feature/"
    projects: dict[str, Project] = field(default_factory=dict)
    git_guard: bool = True
    exempt_agents: tuple[str, ...] = ("sdd:spec-editor",)
    never_stage: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.docs_root = self.docs_root or self.root / "docs"
        self.specs = self.specs or self.docs_root / "specs"

    @property
    def stage_id(self) -> str:
        """Regex of a stage item ID such as `B1.3`, or one that never matches."""
        return rf"[{re.escape(self.stage_letters)}]\d(?:\.\d+)+" if self.stage_letters else NEVER

    def template(self, name: str) -> Path:
        """The repo's own `<specs>/_template/<name>` if it has one, else the plugin's."""
        local = self.specs / "_template" / name
        return local if local.is_file() else TEMPLATES / name

    def project(self, name: str) -> Project | None:
        """A project from sdd.json, or a folder at the root with a check.sh (generic adapter)."""
        if name in self.projects:
            return self.projects[name]
        folder = self.root / name
        if (folder / "check.sh").is_file():
            return Project(name, folder, load_adapter("generic", self.root, {}))
        return None

    def owner_of(self, path: Path) -> tuple[Project, Path, Adapter] | None:
        """The project holding a path, and the folder and adapter of its deepest part that does
        (the project's own when no part does)."""
        path = path.resolve()
        best: tuple[Project, Path, Adapter] | None = None
        depth = -1
        for project in self.projects.values():
            for folder, adapter in [(project.path, project.adapter)] + [(p.path, p.adapter) for p in project.parts]:
                folder = folder.resolve()
                if (path == folder or folder in path.parents) and len(folder.parts) > depth:
                    best, depth = (project, folder, adapter), len(folder.parts)
        return best


def git_root(cwd: Path | None = None) -> Path | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def load(cwd: Path | None = None, root: Path | None = None) -> Config:
    """The config of the repo holding cwd (or of `root`); defaults when it has no sdd.json."""
    root = root or git_root(cwd) or Path(cwd or ".").resolve()
    path = root / CONFIG_FILE
    data: dict = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise ConfigError(f"{path}: {error}") from error
    return from_dict(root, data)


def from_dict(root: Path, data: dict) -> Config:
    docs = data.get("docs", {})
    docs_root = root / docs.get("root", "docs")
    git = data.get("git", {})
    config = Config(
        root=root,
        owner_term=data.get("owner_term", "owner"),
        timezone=data.get("timezone", "UTC"),
        docs_root=docs_root,
        overlay=root / docs["overlay"] if docs.get("overlay") else None,
        specs=root / docs["specs"] if docs.get("specs") else None,
        numbered={prefix: docs_root / file for prefix, file in docs.get("numbered", {}).items()},
        requirements=tuple(docs.get("requirements", ())),
        roadmaps=tuple(docs_root / file for file in docs.get("roadmaps", ())),
        stage_letters=docs.get("stage_letters", ""),
        stageless=tuple(docs.get("stageless", ())),
        tooling_folder=docs.get("tooling_folder", "tooling"),
        max_steps=int(docs.get("max_steps", 8)),
        readme_limit_kb=int(docs.get("readme_limit_kb", 25)),
        branch_prefix=git.get("branch_prefix", "feature/"),
        git_guard=bool(git.get("guard", True)),
        exempt_agents=tuple(git.get("exempt_agents", ("sdd:spec-editor",))),
        never_stage=tuple(git.get("never_stage", ())),
    )
    for prefix in config.requirements:
        if prefix not in config.numbered:
            raise ConfigError(f"docs.requirements names {prefix}, which docs.numbered lacks")
    for name, spec in data.get("projects", {}).items():
        folder = root / spec.get("path", name)
        parts = [
            Part(part, folder / part_spec.get("path", part), load_adapter(part_spec.get("adapter", "generic"), root, part_spec))
            for part, part_spec in spec.get("parts", {}).items()
        ]
        config.projects[name] = Project(
            name=name,
            path=folder,
            adapter=load_adapter(spec.get("adapter", "generic"), root, spec),
            check=spec.get("check", "./check.sh"),
            check_full=spec.get("check_full", "./check.sh --full"),
            parts=parts,
        )
    return config
