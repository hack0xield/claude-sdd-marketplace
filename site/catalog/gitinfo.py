"""Facts read from git at build time: the built commit (AC-4) and release tags (AC-27, 8.4)."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import BuildError

TAG = re.compile(r"^(?P<plugin>[A-Za-z0-9._-]+?)--v(?P<version>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]*)?)$")


@dataclass(frozen=True)
class Tag:
    name: str
    date: str  # YYYY-MM-DD in UTC


def _git(repo: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        raise BuildError(str(repo), f"git {' '.join(args)} failed: {detail.strip()}") from None
    return out.stdout


def commit(repo: Path) -> tuple[str, str]:
    """The short and full ID of HEAD."""
    full = _git(repo, "rev-parse", "HEAD").strip()
    short = _git(repo, "rev-parse", "--short", "HEAD").strip()
    return short, full


def release_tags(repo: Path) -> dict[tuple[str, str], Tag]:
    """Map (plugin, version) to its `<plugin>--v<version>` tag. Dates are the tag's (or its commit's) date in UTC."""
    out = _git(repo, "for-each-ref", "--format=%(refname:short)%09%(creatordate:unix)", "refs/tags")
    tags: dict[tuple[str, str], Tag] = {}
    for line in out.splitlines():
        name, _, stamp = line.partition("\t")
        m = TAG.match(name.strip())
        if not m or not stamp.strip().isdigit():
            continue
        date = datetime.fromtimestamp(int(stamp), tz=timezone.utc).strftime("%Y-%m-%d")
        tags[(m.group("plugin"), m.group("version"))] = Tag(name=name.strip(), date=date)
    return tags


def tracked_files(repo: Path) -> list[str]:
    return [p for p in _git(repo, "ls-files", "-z").split("\0") if p]
