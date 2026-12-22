"""AC-32: a broken source stops the build with the file and the problem, and nothing is written."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from conftest import SITE, make_repo

SKILL = "plugins/alpha/skills/deploy/SKILL.md"
AGENT = "plugins/alpha/agents/checker.md"
COMMAND = "plugins/alpha/commands/ship.md"
MANIFEST = "plugins/alpha/.claude-plugin/plugin.json"
MARKET = ".claude-plugin/marketplace.json"
HOOKS = "plugins/alpha/hooks/hooks.json"

CASES = [
    ("skill-no-name", {SKILL: "---\ndescription: d\n---\nbody\n"}, SKILL, "`name`"),
    ("skill-no-description", {SKILL: "---\nname: deploy\n---\nbody\n"}, SKILL, "`description`"),
    ("skill-no-header", {SKILL: "just text\n"}, SKILL, "`name`"),
    ("agent-no-description", {AGENT: "---\nname: checker\n---\n"}, AGENT, "`description`"),
    ("command-no-description", {COMMAND: "---\nargument-hint: x\n---\n"}, COMMAND, "`description`"),
    ("plugin-no-version", {MANIFEST: json.dumps({"name": "alpha"})}, MANIFEST, "`version`"),
    ("plugin-no-name", {MANIFEST: json.dumps({"version": "1.0.0"})}, MANIFEST, "`name`"),
    ("plugin-bad-json", {MANIFEST: "{not json"}, MANIFEST, "not valid JSON"),
    ("market-bad-json", {MARKET: "[1, 2"}, MARKET, "not valid JSON"),
    ("hooks-bad-json", {HOOKS: "{'hooks': 1}"}, HOOKS, "not valid JSON"),
    (
        "name-mismatch",
        {MANIFEST: json.dumps({"name": "alfa", "version": "1.0.0"})},
        MANIFEST,
        "marketplace entry's `name` is `alpha`",
    ),
]


@pytest.mark.parametrize("name,overrides,path,problem", CASES, ids=[c[0] for c in CASES])
def test_ac32_build_fails_naming_the_file_and_the_problem_and_writes_nothing(tmp_path, name, overrides, path, problem):
    repo = make_repo(tmp_path / "repo", overrides)
    out = tmp_path / "out"
    out.mkdir()
    (out / ".nojekyll").write_text("")
    (out / "index.html").write_text("the live site")
    result = subprocess.run(
        [sys.executable, str(SITE / "build.py"), "--repo", str(repo), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert path in result.stderr and problem in result.stderr, result.stderr
    assert (out / "index.html").read_text() == "the live site"


def test_ac32_a_clean_build_exits_zero(tmp_path):
    repo = make_repo(tmp_path / "repo")
    out = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(SITE / "build.py"), "--repo", str(repo), "--out", str(out)], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert (out / "index.html").is_file() and (out / "_assets" / "vendor" / "minisearch.js").is_file()
