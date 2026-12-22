"""Generated pages: AC-9, AC-10, AC-12, AC-17..AC-21, AC-25, AC-29, AC-33, 6.10, 7.2, 7.3, 7.6, 9.1."""

from __future__ import annotations

import json
import re
from pathlib import Path

from catalog.build import render_site
from catalog.render import install_lines, settings_fragment
from conftest import REPO_ROOT, make_repo

SOURCE = "https://github.com/hack0xield/claude-sdd-marketplace.git"


def test_ac9_docs_are_indexed_with_path_text_and_a_link_to_main(index):
    docs = {d["path"]: d for d in index["docs"]}
    assert set(docs) == {
        "README.md",
        "plugins/alpha/README.md",
        "plugins/alpha/CHANGELOG.md",
        "plugins/alpha/docs/guide.md",
        "plugins/alpha/templates/plan.md",
        "docs/getting-started.md",
        "docs/guides/deep.md",
        "CONTRIBUTING.md",
    }
    guide = docs["plugins/alpha/docs/guide.md"]
    assert guide["url"] == "https://github.com/hack0xield/claude-sdd-marketplace/blob/main/plugins/alpha/docs/guide.md"
    assert "review code with alpha" in guide["text"]


def test_ac9_root_docs_folder_and_root_contributing_guide_are_indexed(index):
    docs = {d["path"]: d for d in index["docs"]}
    assert "onboardword" in docs["docs/getting-started.md"]["text"]
    assert "deepguideword" in docs["docs/guides/deep.md"]["text"]  # subfolders of docs/ too
    assert "contributeword" in docs["CONTRIBUTING.md"]["text"]
    assert docs["CONTRIBUTING.md"]["url"] == "https://github.com/hack0xield/claude-sdd-marketplace/blob/main/CONTRIBUTING.md"
    assert docs["docs/getting-started.md"]["plugin"] == ""  # a root doc belongs to no plugin
    # Only the root CONTRIBUTING.md: a plugin's own is not one of AC-9's files.
    assert "plugins/alpha/CONTRIBUTING.md" not in docs


def test_6_11_nothing_under_docs_specs_is_indexed(site):
    text = site["search-index.json"]
    for word in ("specsecretword", "specreadmeword", "specchangelogword"):
        assert word not in text
    assert not [d["path"] for d in json.loads(text)["docs"] if d["path"].startswith("docs/specs/")]


def test_3_4_root_docs_get_no_site_page(site):
    assert not [p for p in site if p.startswith(("docs/", "CONTRIBUTING"))]


def test_ac10_no_file_under_lib_tests_or_github_is_indexed(site):
    text = site["search-index.json"]
    for word in ("libsecretword", "testsecretword", "githubsecretword"):
        assert word not in text
    paths = [d["path"] for d in json.loads(text)["docs"]]
    assert not [p for p in paths if re.search(r"(^|/)(lib|tests|\.github)/", p)]


def _section_order(page: str) -> list[str]:
    return re.findall(r'<h2 id="g-(\w+)">', page)


def test_ac17_start_page_shows_marketplace_install_then_plugins_then_types_in_order(site):
    page = site["index.html"]
    assert '<h1 id="mk">mkt</h1>' in page and "A test marketplace." in page
    hero = page.index('id="market-cmd"')
    plugins = page.index('id="g-plugin"')
    assert hero < plugins
    assert _section_order(page) == ["plugin", "skill", "agent", "command", "hook", "bin"]
    skills = re.findall(r'data-id="skill:alpha:([^"]+)"', page)
    assert skills == ["deploy", "review-code"]  # by name within a type
    bins = re.findall(r'data-id="bin:alpha:([^"]+)"', page.split('id="g-bin"')[1].split("</section>")[0])
    assert bins == sorted(bins)


def test_ac12_plugin_filter_is_hidden_with_one_plugin_and_shown_with_two(site, tmp_path):
    assert 'aria-label="Filter by plugin"' not in site["index.html"]
    market = {
        "name": "mkt",
        "plugins": [
            {"name": "alpha", "source": "./plugins/alpha"},
            {"name": "beta", "source": "https://example.com/beta.git"},
        ],
    }
    two = render_site(make_repo(tmp_path / "two", {".claude-plugin/marketplace.json": json.dumps(market)}))
    assert 'aria-label="Filter by plugin"' in two["index.html"]
    assert 'data-filter-plugin="beta"' in two["index.html"]


def test_ac18_item_page_has_fields_rendered_body_source_link_uses_and_used_by(site):
    page = site["alpha/skill/review-code/index.html"]
    assert '<h1 id="t" class="page-title">review-code</h1>' in page
    assert "/alpha:review-code &lt;diff&gt;" in page  # invocation with its argument hint
    assert "alpha</a> <span class=\"mono\">1.2.0</span>" in page
    assert "<h2>Review code</h2>" in page  # Markdown rendered, headings below the page's h1
    assert (
        'href="https://github.com/hack0xield/claude-sdd-marketplace/blob/main/plugins/alpha/skills/review-code/SKILL.md"'
        in page
    )
    uses = page.split(">Uses <")[1].split("</section>")[0]
    assert "alpha:checker" in uses and "alpha-run" in uses
    used_by = page.split(">Used by <")[1].split("</section>")[0]
    assert "/alpha:deploy" in used_by  # deploy's text names /alpha:review-code
    # The hook's command names bin/alpha-run, so alpha-run is used by the hook.
    run_page = site["alpha/bin/alpha-run/index.html"]
    assert "PreToolUse (Bash)" in run_page.split(">Used by <")[1]


def test_ac18_plugin_page_lives_at_plugin_folder(site):
    assert "alpha/index.html" in site
    assert "alpha/skill/deploy/index.html" in site


def test_ac19_item_pages_hold_their_full_content_without_javascript(site):
    page = site["alpha/skill/deploy/index.html"]
    assert "Deploys to kubernetes." in page
    assert "Ships a build to the cluster after the checks pass." in page
    # Nothing an item page shows is filled in by script: only the controls are marked needs-js.
    for block in re.findall(r'<[^>]+class="[^"]*needs-js[^"]*"[^>]*>', page):
        assert block.startswith(("<button", "<div class=\"seg"))
    # The install lines are there with JS off.
    assert "<noscript><pre class=\"cmd\">claude plugin marketplace add" in page


def test_ac20_search_page_says_search_needs_javascript_when_it_is_off(site):
    page = site["index.html"]
    noscript = re.search(r"<noscript><div class=\"note\".*?</noscript>", page, re.S).group(0)
    assert "Search needs JavaScript." in noscript
    assert '<noscript><link rel="stylesheet" href="_assets/nojs.css"></noscript>' in page
    nojs = (REPO_ROOT / "site" / "static" / "nojs.css").read_text(encoding="utf-8")
    assert ".needs-js{display:none!important}" in nojs
    assert "<style" not in page  # an inline style would be blocked by the page's CSP
    assert re.search(r'<section id="search" class="search needs-js"', page)


def test_ac21_and_5_2_install_lines_are_exact():
    assert install_lines(SOURCE, "claude-sdd", []) == f"claude plugin marketplace add {SOURCE} --scope project"
    assert install_lines(SOURCE, "claude-sdd", ["sdd"]) == (
        f"claude plugin marketplace add {SOURCE} --scope project\nclaude plugin install sdd@claude-sdd --scope project"
    )
    assert install_lines(SOURCE, "claude-sdd", ["sdd", "x"], "user") == (
        f"claude plugin marketplace add {SOURCE}\nclaude plugin install sdd@claude-sdd\nclaude plugin install x@claude-sdd"
    )


def test_ac21_and_ac22_pages_open_with_project_scope_commands(site):
    index = site["index.html"]
    assert f'data-cmd="market" aria-labelledby="addlbl">claude plugin marketplace add {SOURCE} --scope project</pre>' in index
    plugin = site["alpha/index.html"]
    assert (
        f'data-cmd="plugin" data-plugin="alpha">claude plugin marketplace add {SOURCE} --scope project\n'
        "claude plugin install alpha@mkt --scope project</pre>" in plugin
    )
    for path in ("index.html", "alpha/index.html", "alpha/skill/deploy/index.html"):
        assert 'data-scope="project" aria-pressed="true"' in site[path]


def test_ac25_settings_fragment_matches_what_the_project_scope_lines_write(site):
    expected = {
        "extraKnownMarketplaces": {"mkt": {"source": {"source": "git", "url": SOURCE}}},
        "enabledPlugins": {"alpha@mkt": True},
    }
    assert json.loads(settings_fragment(SOURCE, "mkt", ["alpha"])) == expected
    block = re.search(r'id="builder-settings" data-cmd="settings"[^>]*>(.*?)</pre>', site["index.html"], re.S).group(1)
    assert json.loads(block.replace("&quot;", '"')) == expected
    assert 'data-copy-target="builder-cmds"' in site["index.html"]
    assert 'data-copy-target="builder-settings"' in site["index.html"]


def test_ac29_unreleased_current_version_is_labelled_on_cards_and_plugin_page(site):
    card = re.search(r'data-id="skill:alpha:deploy".*?</article>', site["index.html"], re.S).group(0)
    assert "unreleased" in card and "installs the current <code>main</code>" in card
    page = site["alpha/index.html"]
    assert "<strong>Version 1.2.0 is unreleased.</strong>" in page
    assert "installing gets the current <code>main</code>" in page


def test_ac33_every_page_opens_dark_and_has_the_theme_switch(site):
    for path, page in site.items():
        if path.endswith(".html"):
            assert '<html lang="en" class="t-dark">' in page
            assert 'data-theme-toggle aria-label="Switch to light theme"' in page


def test_6_10_and_9_1_raw_html_and_javascript_links_show_as_text(site):
    page = site["alpha/skill/review-code/index.html"]
    body = page.split('<article class="md')[1].split("</article>")[0]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
    assert "<script" not in body
    assert "javascript:" not in re.sub(r">[^<]*<", "><", body)  # never inside a tag
    assert "[x](javascript:alert(1))" in body
    # A relative link goes to the file on main.
    assert 'href="https://github.com/hack0xield/claude-sdd-marketplace/blob/main/plugins/alpha/docs/guide.md"' in body


def test_7_2_pages_load_only_files_from_the_site(site):
    for path, page in site.items():
        if not path.endswith(".html"):
            continue
        for tag in re.findall(r"<(?:script|link|img|iframe)\b[^>]*>", page):
            src = re.search(r'(?:src|href)="([^"]*)"', tag)
            if src:
                assert not re.match(r"^(https?:)?//", src.group(1)), (path, tag)
        assert "Content-Security-Policy" in page and "default-src 'none'" in page


def test_7_3_no_email_address_or_commit_author_on_the_site(site):
    for path, text in site.items():
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text.replace("@mkt", "")), path
        assert "someone@example.invalid" not in text
        assert "test@example.invalid" not in text


def test_7_3_and_7_2_scripts_use_no_storage_cookies_or_outside_requests():
    static = REPO_ROOT / "site" / "static"
    for name in ("common.js", "search-core.js", "search.js"):
        text = (static / name).read_text(encoding="utf-8")
        for banned in ("localStorage", "sessionStorage", "document.cookie", "indexedDB", "http://", "https://"):
            assert banned not in text, (name, banned)


def test_7_6_site_code_is_outside_the_plugins_folder():
    assert (REPO_ROOT / "site" / "build.py").is_file()
    for plugin in (REPO_ROOT / "plugins").iterdir():
        assert not (plugin / "site").exists()
    assert not list((REPO_ROOT / "plugins").rglob("search-core.js"))


def test_8_6_minisearch_is_vendored_with_its_licence():
    vendor = REPO_ROOT / "site" / "static" / "vendor"
    assert "MiniSearch" in (vendor / "minisearch.js").read_text(encoding="utf-8")[:2000]
    assert "Permission is hereby granted" in (vendor / "minisearch.LICENSE.txt").read_text(encoding="utf-8")


def test_the_real_marketplace_builds(tmp_path):
    files = render_site(Path(REPO_ROOT))
    index = json.loads(files["search-index.json"])
    assert index["marketplace"]["name"] == "claude-sdd"
    assert any(c["id"] == "skill:sdd:implement" for c in index["cards"])
