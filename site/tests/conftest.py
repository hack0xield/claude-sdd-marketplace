"""A fixture marketplace in a real git repo, built with the site builder."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent
REPO_ROOT = SITE.parent
sys.path.insert(0, str(SITE))

from catalog.build import render_site  # noqa: E402

GIT_ENV = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-02T03:04:05Z",
    "GIT_COMMITTER_DATE": "2026-01-02T03:04:05Z",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}

LONG_DESC = (
    "Reviews code changes for correctness and breakage. " * 6
).strip()

BASE: dict[str, str] = {
    ".claude-plugin/marketplace.json": json.dumps(
        {
            "name": "mkt",
            "description": "A test marketplace.",
            "owner": {"name": "hack0xield"},
            "plugins": [{"name": "alpha", "source": "./plugins/alpha", "description": "Alpha entry."}],
        }
    ),
    "LICENSE": "MIT License\n\nCopyright (c) 2026 hack0xield\n",
    "README.md": "# Marketplace\n\nInstall the alpha plugin for kubernetes deployments.\n",
    "plugins/alpha/.claude-plugin/plugin.json": json.dumps(
        {
            "name": "alpha",
            "version": "1.2.0",
            "description": "Alpha plugin for testing.",
            "author": {"name": "hack0xield", "email": "someone@example.invalid"},
            "license": "MIT",
            "keywords": ["testing", "alpha"],
        }
    ),
    "plugins/alpha/skills/review-code/SKILL.md": (
        "---\nname: review-code\n"
        f"description: {LONG_DESC}\n"
        "argument-hint: <diff>\n---\n\n# Review code\n\nUse `alpha:checker` and run `alpha-run`. "
        "See [the guide](../../docs/guide.md).\n\n<script>alert(1)</script>\n\n[x](javascript:alert(1))\n"
    ),
    "plugins/alpha/skills/deploy/SKILL.md": (
        "---\nname: deploy\ndescription: >\n  Ships a build to the cluster\n  after the checks pass.\n---\n\n"
        "Deploys to kubernetes. Run /alpha:review-code first.\n"
    ),
    "plugins/alpha/agents/checker.md": (
        "---\nname: checker\ndescription: \"Checks a diff for problems.\"\ntools: Read, Grep\nmodel: sonnet\n---\n\n"
        "The checker agent reads code.\n"
    ),
    "plugins/alpha/commands/ship.md": "---\ndescription: Ship the current branch\n---\n\nShips it with alpha-run.\n",
    "plugins/alpha/hooks/hooks.json": json.dumps(
        {
            "hooks": {
                "PreToolUse": [
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {
                                "type": "command",
                                "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/bin/alpha-run"',
                                "statusMessage": "Guarding shell",
                            }
                        ],
                    }
                ]
            }
        }
    ),
    "plugins/alpha/bin/alpha-run": (
        "#!/usr/bin/env python3\nimport sys\nfrom alpha.cli import run\n\nsys.exit(run(\"run\", sys.argv[1:]))\n"
    ),
    "plugins/alpha/bin/alpha-sh": "#!/bin/sh\n# Print the alpha status.\n# alpha-sh [--all]\necho ok\n",
    "plugins/alpha/bin/alpha-bare": "#!/usr/bin/env python3\nprint('hi')\n",
    "plugins/alpha/lib/alpha/__init__.py": "",
    "plugins/alpha/lib/alpha/cli.py": 'COMMANDS = {"run": "alpha.runner"}\n',
    "plugins/alpha/lib/alpha/runner.py": '"""Run the alpha checks once.\n\nalpha-run <folder>\n"""\n',
    "plugins/alpha/lib/alpha/NOTES.md": "# Notes\n\nlibsecretword lives here.\n",
    "plugins/alpha/tests/README.md": "# Tests\n\ntestsecretword lives here.\n",
    ".github/README.md": "# CI\n\ngithubsecretword lives here.\n",
    "plugins/alpha/docs/guide.md": "# Guide\n\nHow to review code with alpha: run the checker on each diff.\n",
    "plugins/alpha/templates/plan.md": "# Plan template\n\nSteps for kubernetes rollout.\n",
    "plugins/alpha/README.md": "# alpha\n\nThe alpha plugin.\n",
    "docs/getting-started.md": "# Getting started\n\nInstall the marketplace, then onboardword your first repo.\n",
    "docs/guides/deep.md": "# Deep dive\n\nNested guide with deepguideword.\n",
    "docs/specs/site/x/spec.md": "# A spec\n\nspecsecretword lives here.\n",
    "docs/specs/README.md": "# Specs\n\nspecreadmeword lives here.\n",
    "docs/specs/CHANGELOG.md": "# Spec log\n\nspecchangelogword lives here.\n",
    "CONTRIBUTING.md": "# Contributing\n\nOpen a pull request; contributeword.\n",
    "plugins/alpha/CONTRIBUTING.md": "# Plugin contributing\n\nplugincontributeword lives here.\n",
    "plugins/alpha/CHANGELOG.md": (
        "# Changelog\n\n## 1.2.0 (2026-02-01)\n\n- Added deploy.\n\n## Unreleased notes\n\n- hidden entry\n\n"
        "## 1.1.0\n\n- First release with **review-code**.\n\n## 1.0.0\n\n- Initial.\n"
    ),
}


def git(repo: Path, *args: str) -> str:
    env = {**os.environ, **GIT_ENV}
    return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout


def make_repo(root: Path, overrides: dict[str, str | None] | None = None, tags: tuple[str, ...] = ("alpha--v1.1.0",)) -> Path:
    files = dict(BASE)
    for path, text in (overrides or {}).items():
        if text is None:
            files = {k: v for k, v in files.items() if k != path and not k.startswith(path.rstrip("/") + "/")}
        else:
            files[path] = text
    root.mkdir(parents=True, exist_ok=True)
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        if "/bin/" in path:
            target.chmod(0o755)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture")
    for tag in tags:
        git(root, "tag", tag)
    return root


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "repo")


@pytest.fixture
def site(repo: Path) -> dict[str, str]:
    return render_site(repo)


@pytest.fixture
def index(site: dict[str, str]) -> dict:
    return json.loads(site["search-index.json"])
