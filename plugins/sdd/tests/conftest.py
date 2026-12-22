"""Puts `lib/` on sys.path and builds throwaway consumer repos."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[1]
BIN = PLUGIN / "bin"
sys.path.insert(0, str(PLUGIN / "lib"))

from sdd import config as sdd_config


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def make_repo(path: Path, settings: dict | None = None) -> Path:
    """A git repo with one commit and, when given, `.claude/sdd.json`."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")
    if settings is not None:
        (path / ".claude").mkdir(exist_ok=True)
        (path / ".claude" / "sdd.json").write_text(json.dumps(settings), encoding="utf-8")
    (path / "README.md").write_text("x\n", encoding="utf-8")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "init")
    return path


def config(root: Path, settings: dict | None = None) -> sdd_config.Config:
    return sdd_config.from_dict(root, settings or {})


@pytest.fixture
def repo(tmp_path: Path):
    """A factory: repo(settings) makes a repo under tmp_path."""
    count = iter(range(100))

    def make(settings: dict | None = None, name: str | None = None) -> Path:
        return make_repo(tmp_path / (name or f"repo{next(count)}"), settings)

    return make
