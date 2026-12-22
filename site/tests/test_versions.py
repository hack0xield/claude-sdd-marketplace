"""Version history and release state: AC-26..AC-29, 6.3..6.5."""

from __future__ import annotations

import re

from catalog import changelog
from catalog.build import render_site
from conftest import make_repo


def _history(page: str) -> str:
    return page.split('<ol class="timeline">')[1].split("</ol>")[0]


def test_ac26_versions_come_from_semver_headings_newest_first_with_their_entries(site):
    history = _history(site["alpha/index.html"])
    assert re.findall(r'<h3 class="mono">([^<]+)</h3>', history) == ["1.2.0", "1.1.0", "1.0.0"]
    assert "Added deploy." in history
    assert "First release with <strong>review-code</strong>." in history


def test_ac26_versions_are_sorted_by_semver_not_by_file_order():
    text = "## 1.0.0\n- a\n## 1.10.0\n- b\n## 1.2.0\n- c\n## 2.0.0-rc.1\n- d\n## 2.0.0\n- e\n"
    assert [v.version for v in changelog.parse(text)] == ["2.0.0", "2.0.0-rc.1", "1.10.0", "1.2.0", "1.0.0"]


def test_6_4_headings_that_are_not_semver_are_not_versions(site):
    history = _history(site["alpha/index.html"])
    assert "Unreleased notes" not in history and "hidden entry" not in history
    versions = changelog.parse("## Next\n- x\n## v1.0.0 - first\n- y\n### 1.5.0\n- z\n")
    assert [(v.version, v.note) for v in versions] == [("1.0.0", "- first")]
    assert "z" in versions[0].entries_md  # a ### heading is part of its version's entries


def test_ac27_a_tagged_version_shows_the_tag_date_and_a_link_to_the_tag(site):
    history = _history(site["alpha/index.html"])
    v110 = history.split(">1.1.0<")[1].split("</li>")[0]
    assert "Released 2026-01-02" in v110
    assert 'href="https://github.com/hack0xield/claude-sdd-marketplace/releases/tag/alpha--v1.1.0"' in v110


def test_ac28_an_untagged_version_is_labelled_unreleased(site):
    history = _history(site["alpha/index.html"])
    v100 = history.split(">1.0.0<")[1].split("</li>")[0]
    assert '<span class="pill pill-warn">unreleased</span>' in v100
    assert "releases/tag" not in v100


def test_ac29_a_tagged_current_version_is_not_labelled_unreleased(tmp_path):
    site = render_site(make_repo(tmp_path / "r", tags=("alpha--v1.2.0",)))
    page = site["alpha/index.html"]
    assert "is unreleased" not in page
    assert "Released 2026-01-02" in page
    card = re.search(r'data-id="skill:alpha:deploy".*?</article>', site["index.html"], re.S).group(0)
    assert "unreleased" not in card


def test_6_3_a_plugin_with_no_changelog_says_so_and_still_shows_its_version(tmp_path):
    site = render_site(make_repo(tmp_path / "r", {"plugins/alpha/CHANGELOG.md": None}))
    page = site["alpha/index.html"]
    assert "This plugin has no version history" in page
    assert '<dd><span class="mono">1.2.0</span></dd>' in page


def test_6_5_a_tag_for_a_version_not_in_the_changelog_is_not_shown(tmp_path):
    site = render_site(make_repo(tmp_path / "r", tags=("alpha--v1.1.0", "alpha--v0.9.0", "other--v1.2.0")))
    history = _history(site["alpha/index.html"])
    assert "0.9.0" not in history
    # A tag of another plugin does not release this one.
    assert "Version 1.2.0 is unreleased." in site["alpha/index.html"]
