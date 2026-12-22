"""Catalog contents: AC-1..AC-4, 5.1, 6.1, 6.2, 6.6, 6.9."""

from __future__ import annotations

import json
import re

from catalog.build import render_site
from catalog.render import cut
from conftest import LONG_DESC, make_repo


def cards_by_id(index: dict) -> dict[str, dict]:
    return {c["id"]: c for c in index["cards"]}


def test_ac1_one_card_per_plugin_and_per_component(index):
    ids = set(cards_by_id(index))
    assert ids == {
        "plugin:alpha:alpha",
        "skill:alpha:review-code",
        "skill:alpha:deploy",
        "agent:alpha:checker",
        "command:alpha:ship",
        "hook:alpha:guarding-shell",
        "bin:alpha:alpha-run",
        "bin:alpha:alpha-sh",
        "bin:alpha:alpha-bare",
    }


def test_ac1_and_6_2_entry_from_another_repo_gets_a_plugin_card_only(tmp_path):
    market = {
        "name": "mkt",
        "description": "A test marketplace.",
        "owner": {"name": "hack0xield"},
        "plugins": [
            {"name": "alpha", "source": "./plugins/alpha"},
            {
                "name": "remote",
                "source": {"source": "github", "repo": "example/remote-plugin"},
                "description": "Lives elsewhere.",
                "version": "2.0.0",
            },
        ],
    }
    repo = make_repo(tmp_path / "r", {".claude-plugin/marketplace.json": json.dumps(market)})
    site = render_site(repo)
    index = json.loads(site["search-index.json"])
    remote = [c for c in index["cards"] if c["plugin"] == "remote"]
    assert [c["type"] for c in remote] == ["plugin"]
    page = site["remote/index.html"]
    assert 'href="https://github.com/example/remote-plugin"' in page
    assert "Its components live in another repository" in page


def test_6_1_plugin_with_no_components_has_its_plugin_card_only(tmp_path):
    overrides = {f"plugins/alpha/{d}": None for d in ("skills", "agents", "commands", "hooks", "bin")}
    index = json.loads(render_site(make_repo(tmp_path / "r", overrides))["search-index.json"])
    assert [c["id"] for c in index["cards"]] == ["plugin:alpha:alpha"]


def test_ac3_names_and_descriptions_come_from_the_source_files(index):
    cards = cards_by_id(index)
    assert cards["skill:alpha:review-code"]["desc"] == LONG_DESC
    assert cards["skill:alpha:deploy"]["desc"] == "Ships a build to the cluster after the checks pass."
    assert cards["agent:alpha:checker"]["desc"] == "Checks a diff for problems."
    # A command's name is its file name.
    assert cards["command:alpha:ship"]["name"] == "ship"
    assert cards["command:alpha:ship"]["desc"] == "Ship the current branch"
    plugin = cards["plugin:alpha:alpha"]
    assert (plugin["name"], plugin["desc"]) == ("alpha", "Alpha plugin for testing.")
    assert index["plugins"][0]["version"] == "1.2.0"


def test_ac3_bin_description_is_the_first_line_of_its_usage_text(index):
    cards = cards_by_id(index)
    # A launcher: the docstring of the lib module its run("<name>") maps to, read without running it.
    assert cards["bin:alpha:alpha-run"]["desc"] == "Run the alpha checks once."
    assert "alpha-run <folder>" in cards["bin:alpha:alpha-run"]["body"]
    # A shell script: its leading comment block.
    assert cards["bin:alpha:alpha-sh"]["desc"] == "Print the alpha status."


def test_ac3_hook_card_shows_event_matcher_command_and_status_message(index, site):
    hook = cards_by_id(index)["hook:alpha:guarding-shell"]
    assert hook["name"] == "Guarding shell"
    assert hook["inv"] == "PreToolUse (Bash)"
    assert 'python3 "${CLAUDE_PLUGIN_ROOT}/bin/alpha-run"' in hook["desc"]
    page = site["alpha/hook/guarding-shell/index.html"]
    for text in ("PreToolUse", "Bash", "${CLAUDE_PLUGIN_ROOT}/bin/alpha-run", "Guarding shell"):
        assert text in page


def test_6_9_bin_with_no_usage_text_has_no_description(index, site):
    assert cards_by_id(index)["bin:alpha:alpha-bare"]["desc"] == ""
    assert "No usage text." in site["index.html"]


def test_5_1_invocation_per_type(index):
    inv = {c["id"]: c["inv"] for c in index["cards"]}
    assert inv["plugin:alpha:alpha"] == "alpha@mkt"
    assert inv["skill:alpha:review-code"] == "/alpha:review-code"
    assert inv["agent:alpha:checker"] == "alpha:checker"
    assert inv["command:alpha:ship"] == "/alpha:ship"
    assert inv["hook:alpha:guarding-shell"] == "PreToolUse (Bash)"
    assert inv["bin:alpha:alpha-run"] == "alpha-run"


def _card(page: str, card_id: str) -> str:
    m = re.search(r'<article class="card" data-id="' + re.escape(card_id) + r'".*?</article>', page, re.S)
    assert m, card_id
    return m.group(0)


def test_ac2_card_shows_type_name_plugin_version_description_invocation_copy_and_link(site):
    card = _card(site["index.html"], "skill:alpha:review-code")
    assert '<span class="tag tag-skill">Skill</span>' in card
    assert ">/alpha:review-code</code>" in card
    assert '<a href="alpha/skill/review-code/">review-code</a>' in card
    assert "alpha 1.2.0" in card
    assert 'data-copy="plugin" data-plugin="alpha"' in card
    assert 'aria-label="Copy install commands for alpha"' in card
    desc = re.search(r'<p class="card-desc">(.*?)</p>', card).group(1)
    assert len(desc) <= 200 and desc.endswith("…")
    assert LONG_DESC.startswith(desc[:-1].rstrip())


def test_ac2_description_is_cut_to_at_most_200_characters():
    assert cut("x" * 200) == "x" * 200
    long = "word " * 80
    assert len(cut(long)) <= 200 and cut(long).endswith("…")
    assert len(cut("y" * 500)) == 200


def test_ac4_every_page_shows_the_short_commit_it_was_built_from(repo, site):
    from conftest import git

    short = git(repo, "rev-parse", "--short", "HEAD").strip()
    full = git(repo, "rev-parse", "HEAD").strip()
    pages = [k for k in site if k.endswith(".html")]
    assert len(pages) == 1 + 1 + 8
    for path in pages:
        assert f'href="https://github.com/hack0xield/claude-sdd-marketplace/commit/{full}" data-commit="{short}">{short}</a>' in site[path], path
    assert json.loads(site["search-index.json"])["commit"] == short


def test_6_6_same_name_in_two_types_gives_two_cards_and_pages(tmp_path):
    repo = make_repo(
        tmp_path / "r",
        {"plugins/alpha/commands/deploy.md": "---\ndescription: Deploy command\n---\nBody\n"},
    )
    site = render_site(repo)
    assert "alpha/skill/deploy/index.html" in site
    assert "alpha/command/deploy/index.html" in site
    ids = {c["id"] for c in json.loads(site["search-index.json"])["cards"]}
    assert {"skill:alpha:deploy", "command:alpha:deploy"} <= ids
