"""Run a plan's checks once, with compact output (conventions 8.3).

sdd-verify-plan [--fresh | --changed] <spec folder>

Runs the full check of the plan's `Project:` (`check_full` in `.claude/sdd.json`, default
`./check.sh --full`), then each step's `Check` and each Verification command, each once, in
the project's folder. The check's output contract (conventions): one `ok <stage>` or
`FAIL <stage>` line per stage, and `WARN ...` lines, which show indented under its line.

A command the full check already ran is not run again: each of the project's adapters (its
own, then its parts') may swap it for a cheaper command that proves it still selects tests,
and the line then ends `(ran in <check>)`. A command an adapter knows exits 0 without running
a test counts as failed. A step Check that ends in `&& <check>` keeps only the part before
it; one that is only the check folds into the check's line. A Verification line that does not
start with a backticked command is listed as manual.

Reuse: a run that exits 0 is stored in `$(git rev-parse --git-path verify-plan-last.json)`,
the only file it writes. Its fingerprint hashes HEAD, the path and content of every file
`git ls-files -c -o --exclude-standard` lists except the plan file (its markers change between
runs), and what the plan makes it run and print: `Project:`, commands, manual lines. When the
next run has the same fingerprint it runs nothing and prints the stored output under an
`output reused` line. Not seen: ignored files such as dependencies, caches and services.
`--fresh` runs and stores anyway. `--changed` runs nothing and prints the paths whose content
differs from the stored run, one per line. A failed run drops the store.

Exit 0: nothing failed. Exit 1: something failed. Exit 2: wrong usage, no plan, no project or
check, or `--changed` with no stored run or one the plan no longer matches.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

from sdd import config as sdd_config
from sdd.adapters import Adapter, Covered
from sdd.config import Config, Project
from sdd.plan_text import CHECK, LEADING_COMMAND, PROJECT, SECTION, STEP, VERIFICATION

TIMEOUT = 600
TAIL = 30
STORE = "verify-plan-last.json"
ABSENT = "absent"


def warnings(output: str) -> list[str]:
    """The `WARN ` lines of the check's output."""
    return [line for line in output.splitlines() if line.startswith("WARN ")]


def check_label(project: Project) -> str:
    """`check.sh` for `./check.sh --full`; the command itself when it runs no script."""
    first = project.check_full.split()[0] if project.check_full.split() else "check"
    return Path(first).name if "/" in first else project.check_full


def check_suffix(project: Project) -> re.Pattern:
    """A command that is the project's check, or ends in `&& <check>`."""
    checks = "|".join(re.escape(c.strip()).replace(r"\ ", r"\s+") for c in (project.check_full, project.check))
    return re.compile(rf"^(?:(.*?)\s*&&\s*)?(?:{checks})\s*$")


def collect(plan: str, project: Project) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Commands to run as (label, command), and manual Verification lines as (label, text)."""
    commands, manual = [], []
    section = step = ""
    suffix_of = check_suffix(project)
    for line in plan.splitlines():
        if match := SECTION.match(line):
            section = match.group(1).strip()
        elif match := STEP.match(line):
            step = match.group(1)
        elif section == "Steps" and (match := CHECK.match(line)):
            command = match.group(1).strip()
            if suffix := suffix_of.match(command):
                command = suffix.group(1) or project.check_full
            commands.append((f"step {step}", command))
        elif section == "Verification" and (match := VERIFICATION.match(line)):
            label, text = match.groups()
            if command := LEADING_COMMAND.match(text):
                commands.append((label, command.group(1)))
            else:
                manual.append((label, text))
    return commands, manual


def run(command: str | list[str], cwd: Path) -> tuple[bool, str]:
    """Run a shell command string, or an argv list without a shell."""
    try:
        result = subprocess.run(
            ["bash", "-c", command] if isinstance(command, str) else command,
            check=False,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, f"timed out after {TIMEOUT} s"
    except OSError as error:
        return False, str(error)
    return result.returncode == 0, result.stdout


def git(root: Path, *args: str) -> str | None:
    """A git command's stdout in root, or None when it fails."""
    try:
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.decode("utf-8", "surrogateescape") if result.returncode == 0 else None


def tree_hashes(root: Path, plan_path: Path) -> dict[str, str] | None:
    """Path to content hash of every file git lists (tracked, untracked not ignored), the
    plan excepted; a listed file that is gone hashes as `absent`. None outside a git repo."""
    listing = git(root, "ls-files", "-z", "-c", "-o", "--exclude-standard")
    if listing is None:
        return None
    try:
        plan_rel = plan_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        plan_rel = None
    hashes = {}
    for rel in sorted(set(filter(None, listing.split("\0")))):
        if rel == plan_rel:
            continue
        path = root / rel
        if path.is_symlink():
            hashes[rel] = hashlib.sha256(str(path.readlink()).encode()).hexdigest()
        elif path.is_file():
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        elif not path.exists():
            hashes[rel] = ABSENT
    return hashes


def fingerprint(root: Path, plan_path: Path, checked: list, files: dict[str, str] | None = None) -> str | None:
    """SHA-256 over HEAD, the tree (`tree_hashes`) and `checked` (the plan's Project, commands
    and manual lines); None outside git."""
    head = git(root, "rev-parse", "HEAD")
    files = tree_hashes(root, plan_path) if files is None else files
    if head is None or files is None:
        return None
    digest = hashlib.sha256(head.strip().encode())
    for rel, value in files.items():
        digest.update(f"\0{rel}\0{value}".encode("utf-8", "surrogateescape"))
    digest.update(json.dumps(checked).encode())
    return digest.hexdigest()


def store_path(root: Path) -> Path | None:
    """The store file in this worktree's git dir, or None outside git."""
    path = git(root, "rev-parse", "--git-path", STORE)
    return root / path.strip() if path else None


def load(root: Path) -> dict | None:
    path = store_path(root)
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path else None
    except (OSError, ValueError):
        return None


def save(root: Path, key: str, files: dict[str, str], checked: list, output: str) -> None:
    path = store_path(root)
    if path is None:
        return
    finished = time.strftime("%Y-%m-%d %H:%M:%S %z")
    record = {"fingerprint": key, "finished": finished, "files": files, "checked": checked}
    path.write_text(json.dumps({**record, "output": output}), encoding="utf-8")


def forget(root: Path) -> None:
    """Drop the stored pass, so a run that failed on a tree it can't see change (caches,
    dependencies, services) is never reused."""
    if path := store_path(root):
        path.unlink(missing_ok=True)


def changed(stored: dict, files: dict[str, str]) -> list[str]:
    """Paths added, edited or deleted since the stored run."""
    before = stored.get("files", {})
    return sorted(p for p in before.keys() | files.keys() if before.get(p) != files.get(p))


def cheaper(command: str, adapters: list[Adapter], check_output: str) -> Covered | None:
    """The first adapter's cheaper proof for a command the full check covered."""
    for adapter in adapters:
        if found := adapter.covered(command, check_output):
            return found
    return None


def silent_pass(command: str, adapters: list[Adapter], output: str) -> str | None:
    for adapter in adapters:
        if reason := adapter.no_tests_ran(command, output):
            return reason
    return None


def resolve(cfg: Config, folder: str) -> tuple[Path, str] | None:
    plan_path = Path(folder) / "plan.md"
    if not plan_path.is_file():
        plan_path = cfg.root / folder / "plan.md"
    return (plan_path, plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else None


def main(argv: list[str], cfg: Config | None = None) -> int:
    args = list(argv)
    mode = args.pop(0) if args and args[0] in ("--fresh", "--changed") else ""
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        cfg = cfg or sdd_config.load()
    except sdd_config.ConfigError as error:
        print(f"verify-plan: {error}")
        return 2
    root = cfg.root
    found = resolve(cfg, args[0])
    if found is None:
        print(f"verify-plan: no {Path(args[0]) / 'plan.md'}")
        return 2
    plan_path, plan = found
    match = PROJECT.search(plan)
    project = cfg.project(match.group(1)) if match else None
    script = project.check_full.split()[0] if project and project.check_full.split() else ""
    if project is None or not project.path.is_dir() or (script.startswith("./") and not (project.path / script).is_file()):
        print(f"verify-plan: no `Project:` with a check in {plan_path}")
        return 2

    commands, manual = collect(plan, project)
    checked = json.loads(json.dumps([match.group(1), commands, manual]))
    files = tree_hashes(root, plan_path)
    stored = load(root)
    if mode == "--changed":
        if files is None or stored is None:
            print("verify-plan: no stored passing run")
            return 2
        if stored.get("checked") != checked:
            print("verify-plan: the stored passing run ran another plan or other commands")
            return 2
        for path in changed(stored, files):
            print(path)
        return 0
    before = fingerprint(root, plan_path, checked, files) if files is not None else None
    if mode != "--fresh" and before and stored and stored.get("fingerprint") == before:
        print(f"verify-plan: same tree as the passing run of {stored.get('finished')}, output reused (fingerprint {before[:12]})")
        print(stored.get("output", ""), end="")
        return 0

    lines: list[str] = []

    def say(line: str) -> None:
        print(line, flush=True)
        lines.append(line)

    label_of_check = check_label(project)
    labels = {project.check_full: [label_of_check]}
    for label, command in commands:
        labels.setdefault(command, []).append(label)

    adapters = project.adapters()
    failed = skipped = 0
    check_output = ""
    for command, names in labels.items():
        label = ",".join(names)
        is_check = command == project.check_full
        proof = None if is_check else cheaper(command, adapters, check_output)
        ok, output = run(proof.run if proof else command, project.path)
        if is_check:
            check_output = output
        reason = silent_pass(command, adapters, output) if ok and not is_check else None
        if reason:
            ok, output = False, output + f"\n{reason}"
        suffix = f" ({proof.prefix}ran in {label_of_check})" if proof and ok else ""
        skipped += bool(suffix)
        say(f"{'ok' if ok else 'FAIL':<6} {label:<9} {command}{suffix}")
        if is_check:
            for line in warnings(output):
                say("    " + line)
        if not ok:
            failed += 1
            for line in output.rstrip().splitlines()[-TAIL:]:
                say("    " + line)
    for label, text in manual:
        say(f"{'manual':<6} {label:<9} {text}")
    say(f"verify-plan: {len(labels) - failed} ok ({skipped} ran in {label_of_check}), {failed} failed, {len(manual)} manual")
    if failed:
        forget(root)
        return 1
    after = tree_hashes(root, plan_path)
    if before and after is not None and fingerprint(root, plan_path, checked, after) == before:
        save(root, before, after, checked, "\n".join(lines) + "\n")
    elif before:
        print("verify-plan: the tree changed during the run, result not stored")
    return 0
