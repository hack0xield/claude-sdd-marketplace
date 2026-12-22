#!/usr/bin/env python3
"""Release one plugin: bump its version, date its changelog, commit, tag, push.

    python3 scripts/release.py <plugin> patch|minor|major|<X.Y.Z> [--dry-run] [--no-push]

It stops before changing anything unless the plugin is listed in
`marketplace.json`, the tree is clean, the branch is `main` and not behind
`origin/main`, the plugin's changelog has a non-empty `## Unreleased` section,
the new version is higher than the current one, its tag is free, and the checks
pass (`claude plugin validate --strict` on the marketplace and the plugin, the
plugin's tests if it has any). It then writes the plugin's `plugin.json` and
`CHANGELOG.md`, commits "Release <plugin> X.Y.Z", tags `<plugin>--vX.Y.Z`, and
asks before pushing the commit and the tag.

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

BRANCH = "main"
REMOTE = "origin"
MARKETPLACE = Path(".claude-plugin/marketplace.json")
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


def plugin_dir(plugin: str) -> Path:
    return Path("plugins") / plugin


def manifest_path(plugin: str) -> Path:
    return plugin_dir(plugin) / ".claude-plugin" / "plugin.json"


def changelog_path(plugin: str) -> Path:
    return plugin_dir(plugin) / "CHANGELOG.md"


def tag_name(plugin: str, version: str) -> str:
    return f"{plugin}--v{version}"


def listed_plugins(marketplace_text: str) -> list[str]:
    """The plugin names `marketplace.json` lists, in order."""
    return [entry.get("name") for entry in json.loads(marketplace_text).get("plugins", [])]


def bump_manifest(text: str, old: str, new: str, where: Path | str = "plugin.json") -> str:
    """`text` with its one `"version": "<old>"` set to `new`, formatting kept."""
    pattern = re.compile(r'("version"\s*:\s*")' + re.escape(old) + '"')
    out, count = pattern.subn(lambda m: m[1] + new + '"', text)
    if count != 1:
        raise ReleaseError(f'{where}: expected one "version": "{old}", found {count}')
    if json.loads(out).get("version") != new:
        raise ReleaseError(f"{where}: version did not change to {new}")
    return out


def release_changelog(text: str, version: str, date: dt.date, where: Path | str = "CHANGELOG.md") -> str:
    """`text` with its `## Unreleased` heading renamed to `## <version> (<date>)`."""
    lines = text.splitlines(keepends=True)
    heads = [i for i, line in enumerate(lines) if line.rstrip() == UNRELEASED]
    if len(heads) != 1:
        raise ReleaseError(f"{where}: expected one '{UNRELEASED}' heading, found {len(heads)}")
    if any(re.match(rf"^##\s+v?{re.escape(version)}(\s|$)", line) for line in lines):
        raise ReleaseError(f"{where}: already has a {version} section")
    start = heads[0]
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^#{1,2}\s", lines[i])), len(lines))
    if not "".join(lines[start + 1 : end]).strip():
        raise ReleaseError(f"{where}: the '{UNRELEASED}' section is empty; write what changed first")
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


def check_commands(root: Path, plugin: str) -> list[list[str]]:
    cmds = [
        ["claude", "plugin", "validate", "--strict", "."],
        ["claude", "plugin", "validate", "--strict", str(plugin_dir(plugin))],
    ]
    tests = plugin_dir(plugin) / "tests"
    if (root / tests).is_dir():
        cmds.append([sys.executable, "-m", "pytest", "-q", str(tests)])
    return cmds


def run_checks(root: Path, plugin: str) -> None:
    for cmd in check_commands(root, plugin):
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


def release(
    plugin: str, spec: str, *, dry_run: bool = False, push: bool = True, today: dt.date | None = None
) -> int:
    root = repo_root()
    listed = listed_plugins((root / MARKETPLACE).read_text(encoding="utf-8"))
    if plugin not in listed:
        raise ReleaseError(f"{plugin!r} is not in {MARKETPLACE}; it lists: {', '.join(map(str, listed))}")
    manifest, changelog = manifest_path(plugin), changelog_path(plugin)
    manifest_text = (root / manifest).read_text(encoding="utf-8")
    changelog_text = (root / changelog).read_text(encoding="utf-8")
    if json.loads(manifest_text).get("name") != plugin:
        raise ReleaseError(f"{manifest}: `name` is not {plugin!r}")
    current = json.loads(manifest_text)["version"]
    version = next_version(current, spec)
    tag = tag_name(plugin, version)
    date = today or dt.datetime.now(dt.timezone.utc).date()

    new_manifest = bump_manifest(manifest_text, current, version, manifest)
    new_changelog = release_changelog(changelog_text, version, date, changelog)
    preflight(root, tag)
    run_checks(root, plugin)

    print(f"\n{plugin} {current} -> {version}, tag {tag}, dated {date.isoformat()} (UTC)")
    if dry_run:
        print("dry run: nothing written")
        return 0

    (root / manifest).write_text(new_manifest, encoding="utf-8")
    (root / changelog).write_text(new_changelog, encoding="utf-8")
    try:
        git(root, "add", str(manifest), str(changelog))
        git(root, "commit", "--quiet", "-m", f"Release {plugin} {version}")
    except ReleaseError:
        git(root, "reset", "--quiet", "HEAD", "--", str(manifest), str(changelog))
        (root / manifest).write_text(manifest_text, encoding="utf-8")
        (root / changelog).write_text(changelog_text, encoding="utf-8")
        raise
    git(root, "tag", "-a", tag, "-m", f"{plugin} {version}")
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
    ap = argparse.ArgumentParser(prog="scripts/release.py", description="Release one plugin of the marketplace.")
    ap.add_argument("plugin", help="the plugin's name, as marketplace.json lists it")
    ap.add_argument("version", help="patch, minor, major, or an explicit X.Y.Z")
    ap.add_argument("--dry-run", action="store_true", help="run every check, write nothing")
    ap.add_argument("--no-push", action="store_true", help="commit and tag, but do not push")
    args = ap.parse_args(argv)
    try:
        return release(args.plugin, args.version, dry_run=args.dry_run, push=not args.no_push)
    except ReleaseError as e:
        print(f"release: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
