"""PreToolUse hook for Bash: ask the owner before any git write (conventions 9.5).

Reads the hook's JSON on stdin. Prints the `ask` decision for a git write, or nothing.
One exception (the `spec-editor` agent): an agent `git.exempt_agents` in `.claude/sdd.json`
names (default `sdd:spec-editor`) may run `git add <paths>` with every path under the docs
root, and `git commit -m '…'` when only paths under it are staged; the command must be that
one git call, with no shell operators or expansions but one leading `cd <dir> &&`. The hook
answers `allow` for it, since no permission rule allows `git commit` and the owner already
approved the change in the calling session. `git.guard: false` turns the hook off.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from sdd import config as sdd_config

WRITE = re.compile(
    r"\bgit( +-[Cc] +[^ ]+)* +(add|commit|push|pull|switch|checkout|merge|rebase|reset|restore"
    r"|tag|cherry-pick|revert|rm|mv|clean)( |$)|\bgit( +-[Cc] +[^ ]+)* +branch +(-[dDmMcCf]|[^- ])",
    re.MULTILINE,
)


def ask(owner: str = "owner") -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": (
                f"Project rule (CLAUDE.md): git writes belong to the {owner} and need explicit approval."
            ),
        }
    }



ALLOW = {
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "allow",
        "permissionDecisionReason": "spec-editor commits an approved spec change (docs only).",
    }
}
COMMIT_FLAGS = {"-q", "--quiet"}


def plain(command: str) -> bool:
    """True when the command has no shell operator or expansion outside single quotes."""
    quote = ""
    i = 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = ""
        elif c == "\\":
            i += 1
        elif c in "$`":
            return False
        elif quote == '"':
            if c == '"':
                quote = ""
        elif c in "'\"":
            quote = c
        elif c in ";&|<>()\n*?[{~":
            return False
        i += 1
    return not quote


def top_level(cwd: Path) -> Path | None:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True, check=False
    )
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def under(path: Path, folder: Path) -> bool:
    return path.resolve().is_relative_to(folder.resolve())


def add_allowed(args: list[str], cwd: Path, docs: Path) -> bool:
    paths = [a for a in args if a != "--"]
    if not paths or any(p.startswith("-") for p in paths):
        return False
    return all(under(cwd / p, docs) for p in paths)


def commit_allowed(args: list[str], root: Path, docs: Path) -> bool:
    has_message = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-m" and i + 1 < len(args):
            has_message = True
            i += 1
        elif a.startswith("--message="):
            has_message = True
        elif a not in COMMIT_FLAGS:
            return False
        i += 1
    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only"], cwd=root, capture_output=True, text=True, check=False
    )
    names = staged.stdout.split()
    return (
        has_message
        and staged.returncode == 0
        and bool(names)
        and all(under(root / n, docs) for n in names)
    )


CD = re.compile(r"cd +([^ ;&|<>()$`'\"\\*?\[{~\n]+) *&& *(.*)", re.DOTALL)


def exempt(command: str, cwd: Path, docs_root: Path | None = None) -> bool:
    """True for the one `git add` or `git commit` call spec-editor may run, optionally after
    one `cd <dir> &&` (an agent's shell may start in a subfolder)."""
    command = command.strip()
    cd = CD.fullmatch(command)
    if cd:
        cwd = cwd / cd.group(1)
        command = cd.group(2)
        if not cwd.is_dir():
            return False
    if not plain(command):
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    if len(tokens) < 2 or tokens[0] != "git":
        return False
    root = top_level(cwd)
    if root is None:
        return False
    docs = docs_root or root / "docs"
    if tokens[1] == "add":
        return add_allowed(tokens[2:], cwd, docs)
    if tokens[1] == "commit":
        return commit_allowed(tokens[2:], root, docs)
    return False


def decide(event: dict, cfg: sdd_config.Config | None = None) -> dict | None:
    command = (event.get("tool_input") or {}).get("command") or ""
    if not WRITE.search(command):
        return None
    cwd = Path(event.get("cwd") or ".")
    cfg = cfg or sdd_config.load(cwd)
    if not cfg.git_guard:
        return None
    if event.get("agent_type") in cfg.exempt_agents and exempt(command, cwd, cfg.docs_root):
        return ALLOW
    return ask(cfg.owner_term)


def main(argv: list[str] | None = None) -> int:
    try:
        decision = decide(json.load(sys.stdin))
    except Exception:  # noqa: BLE001 (a broken hook or sdd.json must ask, not let the write through)
        decision = ask()
    if decision:
        print(json.dumps(decision))
    return 0
