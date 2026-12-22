#!/usr/bin/env python3
"""Release the sdd plugin: bump the version, date the changelog, commit, tag, push.

    python3 scripts/release.py patch|minor|major|<X.Y.Z> [--dry-run] [--no-push]

It stops before changing anything unless the tree is clean, the branch is `main`
and not behind `origin/main`, the changelog has a non-empty `## Unreleased`
section, the new version is higher than the current one, its tag is free, and
the checks pass (`claude plugin validate --strict` twice, the plugin tests).
It then writes `plugin.json` and `CHANGELOG.md`, commits "Release sdd X.Y.Z",
tags `sdd--vX.Y.Z`, and asks before pushing the commit and the tag.

Stdlib only. Run it from anywhere inside the marketplace repo.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = "sdd"
BRANCH = "main"
REMOTE = "origin"
MANIFEST = Path("plugins/sdd/.claude-plugin/plugin.json")
CHANGELOG = Path("plugins/sdd/CHANGELOG.md")
UNRELEASED = "## Unreleased"

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class ReleaseError(Exception):
    """A precondition failed; nothing was changed."""


# --- pure helpers -----------------------------------------------------------


def parse_version(text: str) -> tuple[int, int, int]:
    m = SEMVER.match(text)
    if not m:
        raise ReleaseError(f"not a plain X.Y.Z version: {text!r}")
    return int(m[1]), int(m[2]), int(m[3])


def next_version(current: str, spec: str) -> str:
    """The version `spec` names: a bump part or an explicit X.Y.Z above `current`."""
    major, minor, patch = parse_version(current)
    if spec == "major":
        return f"{major + 1}.0.0"
    if spec == "minor":
        return f"{major}.{minor + 1}.0"
    if spec == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if parse_version(spec) <= (major, minor, patch):
        raise ReleaseError(f"{spec} is not higher than the current version {current}")
    return spec


def tag_name(version: str) -> str:
    return f"{PLUGIN}--v{version}"


def bump_manifest(text: str, old: str, new: str) -> str:
    """`text` with its one `"version": "<old>"` set to `new`, formatting kept."""
    pattern = re.compile(r'("version"\s*:\s*")' + re.escape(old) + '"')
    out, count = pattern.subn(lambda m: m[1] + new + '"', text)
    if count != 1:
        raise ReleaseError(f'{MANIFEST}: expected one "version": "{old}", found {count}')
    if json.loads(out).get("version") != new:
        raise ReleaseError(f"{MANIFEST}: version did not change to {new}")
    return out


def release_changelog(text: str, version: str, date: dt.date) -> str:
    """`text` with its `## Unreleased` heading renamed to `## <version> (<date>)`."""
    lines = text.splitlines(keepends=True)
    heads = [i for i, line in enumerate(lines) if line.rstrip() == UNRELEASED]
    if len(heads) != 1:
        raise ReleaseError(f"{CHANGELOG}: expected one '{UNRELEASED}' heading, found {len(heads)}")
    if any(re.match(rf"^##\s+v?{re.escape(version)}(\s|$)", line) for line in lines):
        raise ReleaseError(f"{CHANGELOG}: already has a {version} section")
    start = heads[0]
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^#{1,2}\s", lines[i])), len(lines))
    if not "".join(lines[start + 1 : end]).strip():
        raise ReleaseError(f"{CHANGELOG}: the '{UNRELEASED}' section is empty; write what changed first")
    newline = lines[start][len(lines[start].rstrip("\r\n")) :]
    lines[start] = f"## {version} ({date.isoformat()}){newline}"
    return "".join(lines)


# --- git and checks ---------------------------------------------------------


def git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if out.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)} failed:\n{out.stderr.strip()}")
    return out.stdout.strip()


def repo_root() -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if out.returncode != 0:
        raise ReleaseError("not inside a git repository")
    return Path(out.stdout.strip())


def preflight(root: Path, tag: str) -> None:
    if git(root, "status", "--porcelain"):
        raise ReleaseError("the working tree has changes; commit or stash them first")
    branch = git(root, "branch", "--show-current")
    if branch != BRANCH:
        raise ReleaseError(f"on branch {branch or '(detached)'}; releases are cut from {BRANCH}")
    git(root, "fetch", "--quiet", "--tags", REMOTE, BRANCH)
    behind = git(root, "rev-list", "--count", f"HEAD..{REMOTE}/{BRANCH}")
    if behind != "0":
        raise ReleaseError(f"{BRANCH} is {behind} commit(s) behind {REMOTE}/{BRANCH}; pull first")
    if git(root, "tag", "--list", tag):
        raise ReleaseError(f"tag {tag} already exists")
    if git(root, "ls-remote", "--tags", REMOTE, f"refs/tags/{tag}"):
        raise ReleaseError(f"tag {tag} already exists on {REMOTE}")


def check_commands() -> list[list[str]]:
    return [
        ["claude", "plugin", "validate", "--strict", "."],
        ["claude", "plugin", "validate", "--strict", "plugins/sdd"],
        [sys.executable, "-m", "pytest", "-q", "plugins/sdd/tests"],
    ]


def run_checks(root: Path) -> None:
    for cmd in check_commands():
        print(f"$ {' '.join(cmd)}", flush=True)
        try:
            out = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        except FileNotFoundError:
            raise ReleaseError(f"{cmd[0]} is not on PATH") from None
        if out.returncode != 0:
            raise ReleaseError(f"check failed: {' '.join(cmd)}\n{(out.stdout + out.stderr).strip()}")


def confirm(prompt: str) -> bool:
    try:
        return input(f"{prompt} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        print()
        return False


# --- main -------------------------------------------------------------------


def release(spec: str, *, dry_run: bool = False, push: bool = True, today: dt.date | None = None) -> int:
    root = repo_root()
    manifest_text = (root / MANIFEST).read_text(encoding="utf-8")
    changelog_text = (root / CHANGELOG).read_text(encoding="utf-8")
    current = json.loads(manifest_text)["version"]
    version = next_version(current, spec)
    tag = tag_name(version)
    date = today or dt.datetime.now(dt.timezone.utc).date()

    new_manifest = bump_manifest(manifest_text, current, version)
    new_changelog = release_changelog(changelog_text, version, date)
    preflight(root, tag)
    run_checks(root)

    print(f"\n{PLUGIN} {current} -> {version}, tag {tag}, dated {date.isoformat()} (UTC)")
    if dry_run:
        print("dry run: nothing written")
        return 0

    (root / MANIFEST).write_text(new_manifest, encoding="utf-8")
    (root / CHANGELOG).write_text(new_changelog, encoding="utf-8")
    try:
        git(root, "add", str(MANIFEST), str(CHANGELOG))
        git(root, "commit", "--quiet", "-m", f"Release {PLUGIN} {version}")
    except ReleaseError:
        git(root, "reset", "--quiet", "HEAD", "--", str(MANIFEST), str(CHANGELOG))
        (root / MANIFEST).write_text(manifest_text, encoding="utf-8")
        (root / CHANGELOG).write_text(changelog_text, encoding="utf-8")
        raise
    git(root, "tag", "-a", tag, "-m", f"{PLUGIN} {version}")
    print(f"committed and tagged {tag}")

    push_cmd = ["push", "--atomic", REMOTE, BRANCH, tag]
    print(f"\nto publish: git {' '.join(push_cmd)}")
    print(git(root, "log", "--oneline", f"{REMOTE}/{BRANCH}..HEAD"))
    if push and confirm(f"Push {BRANCH} and {tag} to {REMOTE}?"):
        git(root, *push_cmd)
        print(f"pushed; users get {version} on their next plugin update")
    else:
        print("not pushed. To undo the local release instead: "
              f"git tag -d {tag} && git reset --hard HEAD~1")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/release.py", description="Release the sdd plugin.")
    ap.add_argument("version", help="patch, minor, major, or an explicit X.Y.Z")
    ap.add_argument("--dry-run", action="store_true", help="run every check, write nothing")
    ap.add_argument("--no-push", action="store_true", help="commit and tag, but do not push")
    args = ap.parse_args(argv)
    try:
        return release(args.version, dry_run=args.dry_run, push=not args.no_push)
    except ReleaseError as e:
        print(f"release: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
