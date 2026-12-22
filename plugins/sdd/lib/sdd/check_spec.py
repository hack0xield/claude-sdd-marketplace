"""Check that a feature spec maps its requirements (conventions 3.5, 7.6, 7.7, 7.9, 8.2, 8.3, 8.10, 8.11).

sdd-check-spec <spec folder>     check one spec and its plan
sdd-check-spec --coverage        requirement items no stage item cites
sdd-check-spec --stage <stage>   stage items no done spec covers

Doc layout, ID prefixes and limits come from `.claude/sdd.json` (`docs`).
Exit 0: nothing found. Exit 1: something found. Exit 2: wrong usage or a bad sdd.json.
"""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

from sdd import config as sdd_config
from sdd.config import Config
from sdd.plan_text import CHECK, LEADING_COMMAND, PROJECT, VERIFICATION

NUMBER = r"\d+a?(?:\.\d+)+"
REMOVED = re.compile(r"^\*(Dropped|Moved)\b")
CRITERION = re.compile(r"\*\*(AC-\d+)\*\*")
STATUSES = ("draft", "approved", "in progress", "done")
EARS_START = re.compile(r"^(?:(?:WHERE|WHILE|WHEN|IF)\b|The\b)")
PROVENANCE = re.compile(r"\[(?:reused|deterministic|new|external): [^\]]+\]")
FINDING = re.compile(r"^\[[ x!-]\] R\d+\.\d+ (spec|requirement|correctness|rule|test gap|scope): .+ — .+$")
BACKTICK = "holds a backtick; write it without one (conventions 8.3)"


class Docs:
    """The ID patterns and numbered docs of one repo."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.stage = cfg.stage_id
        prefixes = "|".join(re.escape(p) for p in sorted(cfg.numbered, key=len, reverse=True))
        ids = ([rf"(?:{prefixes})-{NUMBER}"] if prefixes else []) + [self.stage]
        self.id = "(?:" + "|".join(ids) + ")"
        self.citation = re.compile(rf"(?<![\w.-])({self.id})(?:`?[–-]`?({self.id}|{NUMBER})(?![\w-]))?")
        self.item = re.compile(rf"^\s*- \*\*({NUMBER}|{self.stage})\*\* ?(.*)$")

    def cited(self, text: str) -> set[str]:
        """IDs in text, with ranges such as BTS-1.18–1.20 expanded."""
        found = set()
        for start, end in self.citation.findall(text):
            found.add(start)
            if not end:
                continue
            head, _, first = start.rpartition(".")
            end_head, _, last = end.rpartition(".")
            same_parent = end_head in (head, head.split("-")[-1], head.lstrip(self.cfg.stage_letters))
            if same_parent and first.isdigit() and last.isdigit() and int(last) >= int(first):
                found.update(f"{head}.{n}" for n in range(int(first), int(last) + 1))
            else:
                found.add(end)
        return found

    def items(self, path: Path, prefix: str = "", removed: bool = False) -> dict[str, str]:
        """Numbered items of a doc: ID -> text, without removed items (only them with `removed`)."""
        if not path.exists():
            return {}
        result: dict[str, str] = {}
        current = None
        for line in path.read_text(encoding="utf-8").splitlines():
            match = self.item.match(line)
            if match:
                current = prefix + match.group(1)
                result[current] = match.group(2)
            elif line and not line.startswith(" "):
                current = None
            elif current:
                result[current] += "\n" + line
        return {key: text for key, text in result.items() if bool(REMOVED.match(text)) == removed}

    def removed_ids(self) -> set[str]:
        """Dropped or moved items of the numbered docs and roadmaps (conventions 2.3)."""
        found = {key for prefix, path in self.cfg.numbered.items() for key in self.items(path, f"{prefix}-", removed=True)}
        return found | {key for roadmap in self.cfg.roadmaps for key in self.items(roadmap, removed=True)}

    def requirements(self) -> dict[str, str]:
        return {
            key: text
            for prefix in self.cfg.requirements
            for key, text in self.items(self.cfg.numbered[prefix], f"{prefix}-").items()
        }

    def stage_items(self) -> dict[str, str]:
        return {
            key: text
            for roadmap in self.cfg.roadmaps
            for key, text in self.items(roadmap).items()
            if re.fullmatch(self.stage, key)
        }

    def criteria_ids(self, parts: dict[str, str]) -> set[str]:
        found = set()
        for entry in entries(parts.get("Acceptance criteria", "")):
            for group in re.findall(r"\(covers ([^)]*)\)", entry):
                found |= self.cited(group)
        return found

    def stage_ids(self, text: str) -> set[str]:
        match = re.search(r"^- Stage:(.*)$", text, re.MULTILINE)
        return self.cited(match.group(1).split("Done when")[0]) if match else set()


def enters_project(command: str, project: str | None) -> bool:
    """True when command starts by entering the project dir sdd-verify-plan already runs it in."""
    if not project:
        return False
    first = command.split("&&", 1)[0].split()
    return len(first) == 2 and first[0] == "cd" and first[1].removeprefix("./").split("/")[0] == project


def entering(project: str) -> str:
    return f"starts with 'cd {project}'; it runs from the project dir, so drop it (plan template)"


def cut_off(text: str, match: re.Match | None) -> bool:
    """True when the command sdd-verify-plan reads from text held a backtick and is cut off there.

    text starts where the command does; match is CHECK on its line or LEADING_COMMAND on text.
    A double-backtick span reads as no command. A single span stops at the first backtick: an
    escaped one leaves a trailing backslash, a quoted one an open quote; either fails shlex.
    """
    if not match:
        return text.startswith("``")
    try:
        shlex.split(match.group(1))
    except ValueError:
        return True
    return False


def is_self_or_child(item: str, parent: str) -> bool:
    return item == parent or item.startswith(parent + ".")


def covered(item: str, cites: set[str], known: dict[str, str]) -> bool:
    """Cited itself, through a parent, or through all of its sub-items."""
    if any(is_self_or_child(item, cite) for cite in cites):
        return True
    depth = item.count(".") + 1
    children = [key for key in known if key.startswith(item + ".") and key.count(".") == depth]
    return bool(children) and all(covered(child, cites, known) for child in children)


def key_order(item: str) -> list:
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", item)]


def sections(text: str) -> dict[str, str]:
    """Text per '## n. Name' heading."""
    parts = re.split(r"^## \d+\. (.+)$", text, flags=re.MULTILINE)
    return {name.strip(): body for name, body in zip(parts[1::2], parts[2::2])}


def entries(body: str) -> list[str]:
    """Top-level list entries, with their continuation lines joined."""
    result: list[str] = []
    for line in body.splitlines():
        if line.startswith("- "):
            result.append(line[2:])
        elif line.startswith(" ") and result:
            result[-1] += " " + line.strip()
    return result


def check_spec(folder: Path, cfg: Config | None = None) -> list[str]:
    cfg = cfg or sdd_config.load(folder)
    docs = Docs(cfg)
    spec_path, plan_path = folder / "spec.md", folder / "plan.md"
    text = spec_path.read_text(encoding="utf-8")
    plan = plan_path.read_text(encoding="utf-8") if plan_path.exists() else ""
    parts, plan_parts = sections(text), sections(plan)
    requirements = docs.requirements()
    stages = docs.stage_items()
    known = {**requirements, **stages}
    for prefix, path in cfg.numbered.items():
        if prefix not in cfg.requirements:
            known |= docs.items(path, f"{prefix}-")

    # A done spec keeps its text when a later change moves or drops an item it cites (conventions 5.4).
    done = re.search(r"^- Status: *done *$", text, re.MULTILINE)
    allowed = known.keys() | (docs.removed_ids() if done else set())
    found = [
        f"cited ID {item} does not exist or was removed"
        for item in sorted(docs.cited(text + plan), key=key_order)
        if item not in allowed
    ]

    for name in sections(cfg.template("spec.md").read_text(encoding="utf-8")):
        if name not in parts:
            found.append(f"spec.md: section '{name}' is missing")

    status = re.search(r"^- Status: *(.*)$", text, re.MULTILINE)
    status = status.group(1).strip() if status else ""
    if status not in STATUSES:
        found.append(f"spec.md: status '{status}' is not {', '.join(STATUSES)}")
    if status == "draft" and plan:
        found.append("plan.md exists but the spec is draft; implementation-planner sets it to approved (conventions 4.2)")
    if status == "done" and plan:
        found.append("plan.md must be deleted once the spec is done (conventions 8.1)")
    if status in ("approved", "in progress") and not plan:
        found.append("plan.md is missing")
    if status == "done":
        found += check_readme(folder, cfg)

    for entry in entries(parts.get("Acceptance criteria", "")):
        match = CRITERION.match(entry)
        if not match:
            continue
        statement = entry[match.end() :].strip()
        if not EARS_START.match(statement) or not re.search(r"\bshall\b", statement):
            found.append(f"{match.group(1)} is not in EARS form (conventions 7.10)")
        elif statement.startswith("IF ") and not re.search(r"\bTHEN\b", statement):
            found.append(f"{match.group(1)}: IF needs THEN (conventions 7.10)")

    for entry in entries(parts.get("Inputs (provenance)", "")):
        if not PROVENANCE.search(entry):
            found.append(f"input has no provenance tag (conventions 7.11): {entry.strip()}")

    for line in text.splitlines():
        if "[NEEDS CLARIFICATION]" in line and "[P]" not in line:
            found.append(f"unanswered question with no [P] answer: {line.strip()}")

    criteria = CRITERION.findall(parts.get("Acceptance criteria", ""))
    for duplicate in sorted({c for c in criteria if criteria.count(c) > 1}):
        found.append(f"{duplicate} is defined twice")

    if plan:
        found += check_plan(plan, plan_parts, criteria, cfg)

    on_stage_line = {item for item in docs.stage_ids(text) if item in stages}
    # Repo tooling has no stage item: its spec sits in the tooling folder and says `Stage: —`.
    # sdd.json `docs.stageless` adds Stage-line patterns of other specs a repo keeps off its
    # roadmaps, such as bug-fix lists (conventions 6.4).
    stage_line = re.search(r"^- Stage:(.*)$", text, re.MULTILINE)
    stage_text = stage_line.group(1) if stage_line else ""
    stageless = any(re.search(pattern, stage_text) for pattern in cfg.stageless)
    tooling = (cfg.specs / cfg.tooling_folder).resolve() in folder.resolve().parents or stageless
    if not on_stage_line and not tooling:
        found.append("the 'Stage:' line names no stage item")
    required = set(on_stage_line)
    for stage in on_stage_line:
        for item, body in stages.items():
            if is_self_or_child(item, stage):
                required |= docs.cited(body) & requirements.keys()

    out_ids = set()
    for entry in entries(parts.get("Non-goals", "")):
        before, _, reason = entry.partition("—")
        ids = docs.cited(before)
        out_ids |= ids
        in_scope = [i for i in required if any(is_self_or_child(i, o) or is_self_or_child(o, i) for o in ids)]
        if in_scope and not reason.strip():
            found.append(f"Non-goals entry for {', '.join(sorted(ids, key=key_order))} gives no reason")

    mapped = docs.criteria_ids(parts) | out_ids
    for item in sorted(required, key=key_order):
        if not covered(item, mapped, known):
            found.append(f"{item} has neither an acceptance criterion nor a Non-goals entry")
    return found


def check_plan(plan: str, plan_parts: dict[str, str], criteria: list[str], cfg: Config) -> list[str]:
    found = []
    for name in sections(cfg.template("plan.md").read_text(encoding="utf-8")):
        if name not in plan_parts:
            found.append(f"plan.md: section '{name}' is missing")
    project_match = PROJECT.search(plan.split("\n## ", 1)[0])
    project = project_match.group(1) if project_match else None
    steps = len(re.findall(r"^### ", plan_parts.get("Steps", ""), re.MULTILINE))
    if steps > cfg.max_steps:
        found.append(f"plan.md: {steps} steps; the limit is {cfg.max_steps}")
    checks = check_commands(cfg, project)
    for block in re.split(r"^### ", plan_parts.get("Steps", ""), flags=re.MULTILINE)[1:]:
        number = block.split()[0]
        step_checks = re.findall(r"^- Check:(.*)$", block, re.MULTILINE)
        for name in sorted(c for c in checks if any(c in check for check in step_checks))[:1]:
            found.append(f"plan.md: step {number}: Check runs {name}; a step Check runs only its own tests (conventions 8.3)")
        for line in re.findall(r"^- Check:.*$", block, re.MULTILINE):
            if cut_off(line.removeprefix("- Check:").strip(), CHECK.match(line)):
                found.append(f"plan.md: step {number}: Check command {BACKTICK}")
            elif (check := CHECK.match(line)) and enters_project(check.group(1), project):
                found.append(f"plan.md: step {number}: Check command {entering(project)}")
    for line in plan_parts.get("Verification", "").splitlines():
        if not (match := VERIFICATION.match(line)):
            continue
        label, command = match.groups()
        leading = LEADING_COMMAND.match(command)
        if cut_off(command, leading):
            found.append(f"plan.md: {label} Verification command {BACKTICK}")
        elif leading and enters_project(leading.group(1), project):
            found.append(f"plan.md: {label} Verification command {entering(project)}")
    verified = set(re.findall(r"\bAC-\d+\b", plan_parts.get("Verification", "")))
    covers = set()
    for line in re.findall(r"^- Covers:(.*)$", plan_parts.get("Steps", ""), re.MULTILINE):
        covers |= set(re.findall(r"\bAC-\d+\b", line))
    for criterion in criteria:
        if criterion not in verified:
            found.append(f"plan.md: {criterion} has no Verification line")
        if criterion not in covers:
            found.append(f"plan.md: no step's Covers line names {criterion}")
    header = plan.split("\n## ", 1)[0]
    workflow = re.search(r"Workflow: (single-agent|multi-agent)\s*(?:·|$)", header, re.MULTILINE)
    found += check_parallel_steps(plan_parts.get("Steps", ""), workflow.group(1) if workflow else "")
    chunks = re.search(r"Chunks:(.*?)(?:·|$)", header, re.MULTILINE)
    if chunks:
        found += check_chunks(chunks.group(1), plan_parts.get("Steps", ""))
    for entry in entries(plan_parts.get("Open findings", "")):
        line = entry.strip()
        if not FINDING.match(line):
            found.append(f"plan.md: open finding not in the format of conventions 8.7: {line}")
        elif line.startswith("[-]") and "— rejected:" not in line:
            found.append(f"plan.md: rejected finding gives no '— rejected: <reason>': {line}")
    if not workflow:
        found.append("plan.md: the header has no 'Workflow: single-agent' or 'Workflow: multi-agent'")
    return found


def check_commands(cfg: Config, project: str | None) -> set[str]:
    """How a step Check would name the project's check: its script's file name (`./check.sh`
    gives `check.sh`), or the whole command when it runs no script (`make check`). All
    projects' when the plan names none."""
    projects = [cfg.project(project)] if project else list(cfg.projects.values())
    names = {"check.sh"}
    for entry in projects:
        for command in (entry.check, entry.check_full) if entry else ():
            first = command.split()[0] if command.split() else ""
            names.add(Path(first).name if "/" in first else command.strip())
    return names - {""}


def check_readme(folder: Path, cfg: Config | None = None) -> list[str]:
    """A project README that restates its specs grows with every spec (conventions 3.5)."""
    cfg = cfg or sdd_config.load(folder)
    project = folder.resolve().parent.name
    entry = cfg.projects.get(project)
    readme = (entry.path if entry else cfg.root / project) / "README.md"
    if not readme.is_file():
        return []
    size = readme.stat().st_size
    limit = cfg.readme_limit_kb
    if size <= limit * 1000:
        return []
    return [f"{project}/README.md is {size // 1000} KB, over {limit} KB: link to the spec instead of restating it (conventions 3.5)"]


def plan_steps(body: str) -> list[tuple[str, list[str] | None, set[str]]]:
    """Steps of a plan: (number, its After: list or None, its Files paths)."""
    result = []
    for block in re.split(r"^### ", body, flags=re.MULTILINE)[1:]:
        number = block.split()[0]
        after = re.search(r"^- After:(.*)$", block, re.MULTILINE)
        files = re.search(r"^- Files:(.*)$", block, re.MULTILINE)
        after_ids = re.findall(r"\b\d+\.\d+\b", after.group(1)) if after else None
        paths = set(re.findall(r"`([^`]+)`", files.group(1))) if files else set()
        result.append((number, after_ids, paths))
    return result


def overlaps(first: str, second: str) -> bool:
    first, second = first.rstrip("/"), second.rstrip("/")
    return first == second or first.startswith(second + "/") or second.startswith(first + "/")


def step_needs(steps: list[tuple[str, list[str] | None, set[str]]]) -> tuple[dict[str, set[str]], list[str]]:
    """Each step's direct and indirect needs through After: (or the step before), and the After: errors."""
    order = [number for number, _, _ in steps]
    found = []
    needs: dict[str, set[str]] = {}
    for index, (number, after, _) in enumerate(steps):
        direct = set(after) if after is not None else ({order[index - 1]} if index else set())
        for dep in sorted(direct):
            if dep not in order[:index]:
                found.append(f"plan.md: step {number} has After: {dep}, which is not an earlier step")
        needs[number] = set()
        for dep in direct & set(order[:index]):
            needs[number] |= {dep} | needs[dep]
    return needs, found


def parallel_pairs(steps: list[tuple[str, list[str] | None, set[str]]], needs: dict[str, set[str]]) -> list[tuple[str, str]]:
    """Pairs of steps that may run at the same time: neither needs the other."""
    numbers = [number for number, _, _ in steps]
    return [(a, b) for i, a in enumerate(numbers) for b in numbers[i + 1 :] if a not in needs[b] and b not in needs[a]]


def check_parallel_steps(body: str, workflow: str) -> list[str]:
    """Steps that may run at the same time (neither needs the other through After:) share no file (conventions 8.10).

    A multi-agent plan has such steps; a single-agent plan has no After: lines (conventions 8.9).
    """
    steps = plan_steps(body)
    needs, found = step_needs(steps)
    files = {number: paths for number, _, paths in steps}
    parallel = False
    for first, second in parallel_pairs(steps, needs):
        parallel = True
        shared = sorted(a for a in files[first] for b in files[second] if overlaps(a, b))
        if shared:
            found.append(f"plan.md: steps {first} and {second} can run at the same time but share {', '.join(shared)}")
    if workflow == "multi-agent" and not parallel:
        found.append("plan.md: Workflow: multi-agent, but no two steps can run at the same time; use single-agent (conventions 8.9)")
    if workflow == "single-agent" and any(after is not None for _, after, _ in steps):
        found.append(
            "plan.md: Workflow: single-agent, but a step has an After: line; After: is for multi-agent only (conventions 8.9)"
        )
    return found


def check_chunks(value: str, body: str) -> list[str]:
    """The Chunks: line is `main`, or ranges of steps in plan order (conventions 8.11).

    A range may end with `opus`, or with `sonnet` (older plans), which is ignored; any other model fails.

    The ranges cover every step that runs alone and no step in a parallel wave.
    """
    value = value.strip()
    if value == "main":
        return []
    steps = plan_steps(body)
    order = [number for number, _, _ in steps]
    needs, _ = step_needs(steps)
    in_wave = {number for pair in parallel_pairs(steps, needs) for number in pair}
    found = []
    seen: list[str] = []
    for chunk in value.split("|"):
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)+)(?:\s*[–-]\s*(\d+(?:\.\d+)+))?(?:\s+(\S+))?\s*", chunk)
        if not match:
            found.append(f"plan.md: Chunks: '{chunk.strip()}' is not '<step>[–<step>]' (conventions 8.11)")
            continue
        first, last, model = match.groups()
        last = last or first
        if model is not None and model not in ("opus", "sonnet"):
            found.append(f"plan.md: Chunks: '{chunk.strip()}' names model '{model}'; a chunk names only `opus` (conventions 8.11)")
        unknown = [n for n in (first, last) if n not in order]
        if unknown:
            found.append(f"plan.md: Chunks: '{chunk.strip()}' names no step {', '.join(unknown)}")
            continue
        start, end = order.index(first), order.index(last)
        if end < start:
            found.append(f"plan.md: Chunks: '{chunk.strip()}' runs backwards")
            continue
        if seen and start <= order.index(seen[-1]):
            found.append(f"plan.md: Chunks: '{chunk.strip()}' overlaps or comes before an earlier chunk")
        for number in order[start : end + 1]:
            if number in in_wave:
                found.append(f"plan.md: Chunks: step {number} runs in a parallel wave, so no chunk may hold it")
        seen += [n for n in order[start : end + 1] if n not in seen]
    for number in order:
        if number not in seen and number not in in_wave:
            found.append(f"plan.md: Chunks: step {number} is in no chunk")
    return found


def coverage(cfg: Config) -> list[str]:
    docs = Docs(cfg)
    requirements = docs.requirements()
    cites: set[str] = set()
    not_planned: set[str] = set()
    for body in docs.stage_items().values():
        cites |= docs.cited(body)
    for roadmap in cfg.roadmaps:
        if roadmap.is_file():
            for entry in entries(sections(roadmap.read_text(encoding="utf-8")).get("Not planned", "")):
                not_planned |= docs.cited(entry.partition("—")[0])
    found = []
    for item in sorted(requirements, key=key_order):
        if covered(item, cites, requirements):
            continue
        if any(key.startswith(item + ".") for key in requirements):
            continue
        label = "not planned" if covered(item, not_planned, requirements) else "NO STAGE"
        found.append(f"{item} [{label}] {requirements[item].splitlines()[0]}")
    return found


def stage(cfg: Config, name: str) -> list[str] | None:
    """Top-level items of a stage that no done spec covers; None when the stage has no items."""
    docs = Docs(cfg)
    stages = {key: text for key, text in docs.stage_items().items() if key.startswith(name + ".")}
    if not stages:
        return None
    done: set[str] = set()
    for path in cfg.specs.glob("*/*/spec.md"):
        letters = cfg.stage_letters
        if not letters or not re.match(rf"[{re.escape(letters)}]\d.*-", path.parent.name):
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"^- Status: done\b", text, re.MULTILINE):
            done |= docs.criteria_ids(sections(text))
    top = [key for key in stages if key.count(".") == 1]
    return [f"{key} {stages[key].splitlines()[0]}" for key in sorted(top, key=key_order) if not covered(key, done, stages)]


def main(argv: list[str]) -> int:
    try:
        match argv:
            case ["--coverage"]:
                found = coverage(sdd_config.load())
            case ["--stage", name]:
                found = stage(sdd_config.load(), name)
                if found is None:
                    print(f"no stage items for {name}", file=sys.stderr)
                    return 2
            case [path] if (Path(path) / "spec.md").is_file() or Path(path).name == "spec.md":
                folder = Path(path) if Path(path).is_dir() else Path(path).parent
                found = check_spec(folder)
            case _:
                print(__doc__, file=sys.stderr)
                return 2
    except sdd_config.ConfigError as error:
        print(f"sdd-check-spec: {error}", file=sys.stderr)
        return 2
    print("\n".join(found) if found else "OK")
    return 1 if found else 0
