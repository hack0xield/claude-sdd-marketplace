"""Tests for scripts/release.py."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import release as rel  # noqa: E402

DAY = dt.date(2026, 12, 22)

CHANGELOG = """# Changelog

## Unreleased

- Fixed a thing.

## 0.1.0 (2026-12-01)

- First release.
"""

MANIFEST = '{\n  "name": "sdd",\n  "version": "0.1.0",\n  "license": "MIT"\n}\n'
NEW_MANIFEST = '{\n  "name": "ops",\n  "version": "0.0.0",\n  "license": "MIT"\n}\n'
NEW_CHANGELOG = "# Changelog\n\n## Unreleased\n\n- First skill.\n"
MARKETPLACE = json.dumps({"name": "m", "plugins": [{"name": "sdd"}, {"name": "ops"}]})


# --- pure helpers -----------------------------------------------------------


@pytest.mark.parametrize(
    ("spec", "want"),
    [("patch", "0.1.1"), ("minor", "0.2.0"), ("major", "1.0.0"), ("0.3.0", "0.3.0")],
)
def test_next_version(spec, want):
    assert rel.next_version("0.1.0", spec) == want


@pytest.mark.parametrize("spec", ["0.1.0", "0.0.9", "1.0", "v0.2.0", "0.2.0-rc.1", "bump"])
def test_next_version_rejects(spec):
    with pytest.raises(rel.ReleaseError):
        rel.next_version("0.1.0", spec)


def test_bump_manifest_keeps_formatting():
    out = rel.bump_manifest(MANIFEST, "0.1.0", "0.2.0")
    assert out == MANIFEST.replace('"0.1.0"', '"0.2.0"')


def test_bump_manifest_needs_the_current_version():
    with pytest.raises(rel.ReleaseError, match="found 0"):
        rel.bump_manifest(MANIFEST, "0.0.9", "0.2.0")


def test_release_changelog_dates_the_unreleased_section():
    out = rel.release_changelog(CHANGELOG, "0.2.0", DAY)
    assert "## Unreleased" not in out
    assert out == CHANGELOG.replace("## Unreleased", "## 0.2.0 (2026-12-22)")


def test_tag_name_carries_the_plugin():
    assert rel.tag_name("ops", "0.1.0") == "ops--v0.1.0"


def test_listed_plugins():
    assert rel.listed_plugins(MARKETPLACE) == ["sdd", "ops"]


def test_errors_name_the_file():
    with pytest.raises(rel.ReleaseError, match="plugins/ops/CHANGELOG.md"):
        rel.release_changelog("# Changelog\n", "0.2.0", DAY, rel.changelog_path("ops"))


def test_check_commands_run_tests_only_when_the_plugin_has_them(tmp_path):
    (tmp_path / "plugins/sdd/tests").mkdir(parents=True)
    assert [c[-1] for c in rel.check_commands(tmp_path, "sdd")] == [".", "plugins/sdd", "plugins/sdd/tests"]
    assert [c[-1] for c in rel.check_commands(tmp_path, "ops")] == [".", "plugins/ops"]


def test_release_changelog_keeps_crlf():
    text = CHANGELOG.replace("\n", "\r\n")
    assert "## 0.2.0 (2026-12-22)\r\n" in rel.release_changelog(text, "0.2.0", DAY)


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("# Changelog\n\n## 0.1.0\n\n- x\n", "found 0"),
        ("# Changelog\n\n## Unreleased\n\n## 0.1.0\n\n- x\n", "empty"),
        ("# Changelog\n\n## Unreleased\n\n   \n", "empty"),
        ("# Changelog\n\n## Unreleased\n\n- y\n\n## 0.2.0\n\n- x\n", "already has"),
    ],
)
def test_release_changelog_rejects(text, match):
    with pytest.raises(rel.ReleaseError, match=match):
        rel.release_changelog(text, "0.2.0", DAY)


# --- end to end against a throwaway repo and remote -------------------------


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    _git(tmp_path, "init", "--quiet", "--bare", "--initial-branch=main", str(remote))
    _git(tmp_path, "init", "--quiet", "--initial-branch=main", str(work))
    _git(work, "config", "user.name", "test")
    _git(work, "config", "user.email", "test@example.invalid")
    _git(work, "config", "commit.gpgsign", "false")
    _git(work, "config", "tag.gpgsign", "false")
    for plugin, manifest, changelog in (("sdd", MANIFEST, CHANGELOG), ("ops", NEW_MANIFEST, NEW_CHANGELOG)):
        (work / rel.manifest_path(plugin)).parent.mkdir(parents=True)
        (work / rel.manifest_path(plugin)).write_text(manifest)
        (work / rel.changelog_path(plugin)).write_text(changelog)
    (work / rel.MARKETPLACE).parent.mkdir(parents=True)
    (work / rel.MARKETPLACE).write_text(MARKETPLACE)
    _git(work, "add", ".")
    _git(work, "commit", "--quiet", "-m", "init")
    _git(work, "remote", "add", "origin", str(remote))
    _git(work, "push", "--quiet", "origin", "main")
    monkeypatch.chdir(work)
    monkeypatch.setattr(rel, "check_commands", lambda root, plugin: [])
    return work, remote


def test_release_commits_tags_and_pushes(repo, monkeypatch):
    work, remote = repo
    monkeypatch.setattr(rel, "confirm", lambda prompt: True)
    assert rel.release("sdd", "minor", today=DAY) == 0
    assert json.loads((work / rel.manifest_path("sdd")).read_text())["version"] == "0.2.0"
    assert "## 0.2.0 (2026-12-22)" in (work / rel.changelog_path("sdd")).read_text()
    assert _git(work, "log", "-1", "--format=%s") == "Release sdd 0.2.0"
    assert _git(work, "status", "--porcelain") == ""
    assert _git(remote, "rev-parse", "main") == _git(work, "rev-parse", "HEAD")
    assert _git(remote, "cat-file", "-t", "sdd--v0.2.0") == "tag"


def test_release_touches_only_its_plugin(repo):
    work, _ = repo
    assert rel.release("ops", "minor", push=False, today=DAY) == 0
    assert _git(work, "tag", "--list") == "ops--v0.1.0"
    assert _git(work, "log", "-1", "--format=%s") == "Release ops 0.1.0"
    changed = _git(work, "show", "--name-only", "--format=", "HEAD").split()
    assert sorted(changed) == ["plugins/ops/.claude-plugin/plugin.json", "plugins/ops/CHANGELOG.md"]
    assert json.loads((work / rel.manifest_path("sdd")).read_text())["version"] == "0.1.0"


def test_refuses_a_plugin_the_marketplace_does_not_list(repo):
    with pytest.raises(rel.ReleaseError, match="not in .*marketplace.json"):
        rel.release("nope", "patch", today=DAY)


def test_refuses_a_manifest_named_otherwise(repo):
    work, _ = repo
    path = work / rel.manifest_path("ops")
    path.write_text(NEW_MANIFEST.replace('"ops"', '"other"'))
    _git(work, "commit", "--quiet", "-am", "rename")
    with pytest.raises(rel.ReleaseError, match="`name` is not 'ops'"):
        rel.release("ops", "patch", today=DAY)


def test_release_without_push_stays_local(repo):
    work, remote = repo
    assert rel.release("sdd", "patch", push=False, today=DAY) == 0
    assert _git(work, "tag", "--list") == "sdd--v0.1.1"
    assert _git(remote, "tag", "--list") == ""
    assert _git(remote, "rev-parse", "main") != _git(work, "rev-parse", "HEAD")


def test_declined_push_stays_local(repo, monkeypatch):
    work, remote = repo
    monkeypatch.setattr(rel, "confirm", lambda prompt: False)
    assert rel.release("sdd", "patch", today=DAY) == 0
    assert _git(remote, "tag", "--list") == ""


def test_dry_run_writes_nothing(repo):
    work, _ = repo
    head = _git(work, "rev-parse", "HEAD")
    assert rel.release("sdd", "minor", dry_run=True, today=DAY) == 0
    assert _git(work, "rev-parse", "HEAD") == head
    assert _git(work, "status", "--porcelain") == ""
    assert _git(work, "tag", "--list") == ""


def test_refuses_a_dirty_tree(repo):
    work, _ = repo
    (work / "stray.txt").write_text("x")
    with pytest.raises(rel.ReleaseError, match="working tree"):
        rel.release("sdd", "patch", today=DAY)


def test_refuses_another_branch(repo):
    work, _ = repo
    _git(work, "switch", "--quiet", "-c", "feature")
    with pytest.raises(rel.ReleaseError, match="on branch feature"):
        rel.release("sdd", "patch", today=DAY)


def test_refuses_when_behind_the_remote(repo, tmp_path):
    work, remote = repo
    other = tmp_path / "other"
    _git(tmp_path, "clone", "--quiet", str(remote), str(other))
    _git(other, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet", "--allow-empty", "-m", "x")
    _git(other, "push", "--quiet", "origin", "main")
    with pytest.raises(rel.ReleaseError, match="behind"):
        rel.release("sdd", "patch", today=DAY)


def test_refuses_a_taken_tag(repo):
    work, _ = repo
    _git(work, "tag", "sdd--v0.1.1")
    with pytest.raises(rel.ReleaseError, match="already exists"):
        rel.release("sdd", "patch", today=DAY)


def test_failed_check_changes_nothing(repo, monkeypatch):
    work, _ = repo
    monkeypatch.setattr(rel, "check_commands", lambda root, plugin: [[sys.executable, "-c", "raise SystemExit(3)"]])
    with pytest.raises(rel.ReleaseError, match="check failed"):
        rel.release("sdd", "patch", today=DAY)
    assert _git(work, "status", "--porcelain") == ""
    assert _git(work, "tag", "--list") == ""


def test_main_reports_errors(repo, capsys):
    assert rel.main(["sdd", "0.0.1"]) == 1
    assert "not higher" in capsys.readouterr().err
