"""Runs the browser scripts' tests (site/tests/js) with `node --test`. Node is required in CI."""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from conftest import SITE


def test_search_and_install_scripts_pass_their_node_tests(site, tmp_path):
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("node is required in CI to test the search page")
        pytest.skip("node is not installed")
    index = tmp_path / "search-index.json"
    index.write_text(site["search-index.json"], encoding="utf-8")
    result = subprocess.run(
        [node, "--test", str(SITE / "tests" / "js" / "search.test.cjs")],
        capture_output=True,
        text=True,
        env={**os.environ, "CATALOG_INDEX": str(index)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
