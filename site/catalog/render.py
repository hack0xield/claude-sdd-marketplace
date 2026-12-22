"""HTML for every page. Every repo value goes through `esc` or the safe Markdown renderer (9.1).

Pages carry no inline script or style, so the Content-Security-Policy allows only the site's own files (7.2).
"""

from __future__ import annotations

import html
import json

from . import COMPONENT_TYPES, GITHUB, TYPE_LABEL, TYPE_PLURAL, TYPES, blob_url, markdown, tree_url
from .sources import Card, Marketplace, Plugin

ASSETS = "_assets"
DESC_LIMIT = 200  # AC-2

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'"
)

ICON_LOGO = (
    '<svg class="logo" width="26" height="26" viewBox="0 0 26 26" aria-hidden="true"><rect x="1" y="1" width="24" '
    'height="24" rx="6"/><path d="M8 9h10M8 13h6M8 17h8" stroke-width="2" stroke-linecap="round"/></svg>'
)
ICON_SUN = (
    '<svg class="icon-sun" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" '
    'stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="9" cy="9" r="3.5"/><path d="M9 '
    '1.5v1.5M9 15v1.5M1.5 9H3M15 9h1.5M3.7 3.7l1 1M13.3 13.3l1 1M3.7 14.3l1-1M13.3 4.7l1-1"/></svg>'
)
ICON_MOON = (
    '<svg class="icon-moon" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" '
    'stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M15 10.5A6.5 6.5 0 0 1 7.5 3a6.5 6.5 '
    '0 1 0 7.5 7.5z"/></svg>'
)
ICON_COPY = (
    '<svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.5" '
    'aria-hidden="true"><rect x="4.5" y="4.5" width="8" height="8" rx="1.5"/><path d="M9.5 2.5V2a1 1 0 0 0-1-1H2a1 '
    '1 0 0 0-1 1v6.5a1 1 0 0 0 1 1h.5"/></svg>'
)
ICON_FILE = (
    '<svg width="14" height="16" viewBox="0 0 14 16" fill="none" stroke="currentColor" stroke-width="1.4" '
    'aria-hidden="true"><path d="M2 1h7l3 3v11H2z"/><path d="M9 1v3h3"/></svg>'
)
ICON_SEARCH = (
    '<svg class="search-icon" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke-width="1.8" '
    'aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5"/><path d="M13 13l4.5 4.5" stroke-linecap="round"/></svg>'
)
ICON_INFO = (
    '<svg class="note-icon" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke-width="1.6" '
    'aria-hidden="true"><circle cx="9" cy="9" r="7.5"/><path d="M9 5v5M9 12.5v.5" stroke-linecap="round"/></svg>'
)
ICON_EMPTY = (
    '<svg class="empty-icon" width="40" height="40" viewBox="0 0 40 40" fill="none" stroke-width="2" '
    'aria-hidden="true"><circle cx="17" cy="17" r="11"/><path d="M25 25l9 9M13 17h8" stroke-linecap="round"/></svg>'
)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def cut(text: str, limit: int = DESC_LIMIT) -> str:
    """At most `limit` characters, cut at a word boundary, with an ellipsis when cut (AC-2)."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    if " " in head[limit // 2 :]:
        head = head[: head.rindex(" ")]
    return head.rstrip(" ,;:.—-") + "…"


# Install commands (5.2) ---------------------------------------------------------------------------


def install_lines(source: str, market: str, plugins: list[str], scope: str = "project") -> str:
    suffix = " --scope project" if scope == "project" else ""
    lines = [f"claude plugin marketplace add {source}{suffix}"]
    lines += [f"claude plugin install {p}@{market}{suffix}" for p in plugins]
    return "\n".join(lines)


def settings_fragment(source: str, market: str, plugins: list[str]) -> str:
    """The `.claude/settings.json` entries the project-scope lines write (AC-25)."""
    data = {
        "extraKnownMarketplaces": {market: {"source": {"source": "git", "url": source}}},
        "enabledPlugins": {f"{p}@{market}": True for p in plugins},
    }
    return json.dumps(data, indent=2)


# Shared parts ---------------------------------------------------------------------------------------


class Page:
    def __init__(self, market: Marketplace, commit: tuple[str, str], depth: int) -> None:
        self.market = market
        self.short, self.full = commit
        self.depth = depth

    def root(self) -> str:
        return "../" * self.depth or "./"

    def href(self, site_path: str) -> str:
        return ("../" * self.depth) + site_path if site_path else self.root()

    def asset(self, name: str) -> str:
        return ("../" * self.depth) + f"{ASSETS}/{name}"

    def doc(self, title: str, body: str, scripts: tuple[str, ...] = (), description: str = "") -> str:
        script_tags = "".join(f'<script src="{esc(self.asset(s))}" defer></script>' for s in scripts)
        return (
            "<!DOCTYPE html>\n"
            '<html lang="en" class="t-dark">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
            '<meta name="referrer" content="no-referrer">\n'
            '<meta name="color-scheme" content="dark light">\n'
            f"<title>{esc(title)}</title>\n"
            + (f'<meta name="description" content="{esc(cut(description, 160))}">\n' if description else "")
            + f'<link rel="stylesheet" href="{esc(self.asset("site.css"))}">\n'
            # Not an inline <style>: the CSP allows only the site's own stylesheets.
            + f'<noscript><link rel="stylesheet" href="{esc(self.asset("nojs.css"))}"></noscript>\n'
            + f'<script src="{esc(self.asset("common.js"))}"></script>\n'
            f"{script_tags}\n</head>\n"
            f'<body data-marketplace="{esc(self.market.name)}" data-source="{esc(self.market.source)}">\n'
            '<a class="skip" href="#main">Skip to content</a>\n'
            f"{self.header()}\n{body}\n{self.footer()}\n</body>\n</html>\n"
        )

    def header(self) -> str:
        return (
            '<header class="site-header"><div class="wrap header-row">'
            f'<a class="brand" href="{esc(self.root())}">{ICON_LOGO}<span class="brand-name">{esc(self.market.name)}</span>'
            '<span class="brand-sub">catalog</span></a>'
            '<nav class="site-nav" aria-label="Site">'
            f'<a class="nav-text" href="{esc(self.root())}#search">Search</a>'
            f'<a class="nav-text" href="{esc(self.root())}#builder">Install builder</a>'
            f'<a href="{esc(GITHUB)}" rel="noopener noreferrer">GitHub ↗</a>'
            '<button type="button" class="theme-btn needs-js" data-theme-toggle aria-label="Switch to light theme" '
            f'title="Switch to light theme">{ICON_SUN}{ICON_MOON}</button>'
            "</nav></div></header>"
        )

    def footer(self) -> str:
        right = " · ".join(x for x in (self.market.owner, self.market.license, "no cookies, no tracking") if x)
        return (
            '<footer class="site-footer"><div class="wrap footer-row">'
            f'<span>Built from <code>main</code> at <a class="mono" href="{esc(GITHUB)}/commit/{esc(self.full)}" '
            f'data-commit="{esc(self.short)}">{esc(self.short)}</a></span>'
            f"<span>{esc(right)}</span></div></footer>"
        )

    def scope_switch(self) -> str:
        return (
            '<div class="seg needs-js" role="group" aria-label="Install scope">'
            '<button type="button" data-scope="project" aria-pressed="true">Project</button>'
            '<button type="button" data-scope="user" aria-pressed="false">User</button></div>'
        )

    def lines(self, plugins: list[str]) -> str:
        return install_lines(self.market.source, self.market.name, plugins)


def tag(card_type: str, small: bool = False) -> str:
    return f'<span class="tag tag-{esc(card_type)}{" tag-sm" if small else ""}">{esc(TYPE_LABEL[card_type])}</span>'


def copy_button(plugin: str, label: str = "Copy install", primary: bool = False, target: str = "") -> str:
    attrs = f' data-copy-target="{esc(target)}"' if target else f' data-copy="plugin" data-plugin="{esc(plugin)}"'
    cls = "btn btn-primary" if primary else "btn btn-copy"
    icon = "" if primary else ICON_COPY
    return (
        f'<button type="button" class="{cls} needs-js"{attrs} '
        f'aria-label="Copy install commands for {esc(plugin)}">{icon}<span class="btn-label">{esc(label)}</span></button>'
    )


def version_note(plugin: Plugin) -> str:
    """The short version label of a card footer (AC-2, AC-29)."""
    base = f"{esc(plugin.name)} {esc(plugin.version)}".strip()
    if plugin.released is False:
        return (
            f'{base} · <span class="warn-text">unreleased</span>'
            ' <span class="card-main">· installs the current <code>main</code></span>'
        )
    return base


def card_html(page: Page, card: Card, plugin: Plugin) -> str:
    """The card of AC-2: type, invocation, name, description (≤200), plugin and version, copy button, page link."""
    desc = cut(card.description)
    if desc:
        desc_html = f'<p class="card-desc">{esc(desc)}</p>'
    else:
        none = "No usage text." if card.type == "bin" else "No description."
        desc_html = f'<p class="card-desc card-none">{none}</p>'
    return (
        f'<article class="card" data-id="{esc(card.id)}" data-type="{esc(card.type)}" data-plugin="{esc(card.plugin)}">'
        f'<div class="card-top">{tag(card.type)}<code class="inv" title="{esc(card.invocation)}">{esc(card.invocation)}</code></div>'
        f'<h3 class="card-name"><a href="{esc(page.href(card.path))}">{esc(card.name)}</a></h3>'
        f"{desc_html}"
        f'<div class="card-foot"><span class="card-ver">{version_note(plugin)}</span>{copy_button(plugin.name)}</div>'
        "</article>"
    )


def _counts(plugin: Plugin) -> list[str]:
    out = []
    for t in COMPONENT_TYPES:
        n = sum(1 for c in plugin.cards if c.type == t)
        if n:
            word = {"bin": "bin command"}.get(t, t)
            out.append(f"{n} {word}{'' if n == 1 else 's'}")
    return out


def release_state(plugin: Plugin) -> str:
    if plugin.released is None:
        link = f' <a href="{esc(plugin.source_link)}" rel="noopener noreferrer">its source ↗</a>' if plugin.source_link else ""
        return f'<p class="muted small">From another repository; see{link or " its marketplace entry"}.</p>'
    if plugin.released:
        return (
            f'<p class="muted small"><span class="ok-dot" aria-hidden="true"></span>Released {esc(plugin.tag.date)}, tag '
            f'<a class="mono" href="{esc(GITHUB)}/releases/tag/{esc(plugin.tag.name)}" rel="noopener noreferrer">'
            f"{esc(plugin.tag.name)} ↗</a>.</p>"
        )
    return (
        f'<p class="muted small">No tag <code>{esc(plugin.release_tag_name)}</code> yet. '
        "Installing gets the current <code>main</code>.</p>"
    )


def plugin_hero(page: Page, plugin: Plugin) -> str:
    card = plugin.card
    assert card is not None
    counts = "".join(f"<span>{esc(c)}</span>" for c in _counts(plugin))
    pill = '<span class="pill pill-warn">unreleased</span>' if plugin.released is False else ""
    version = f'<span class="mono strong">v{esc(plugin.version)}</span>' if plugin.version else ""
    return (
        f'<article class="card plugin-hero" data-id="{esc(card.id)}" data-type="plugin" data-plugin="{esc(plugin.name)}">'
        '<div class="hero-main">'
        f'<div class="card-top-left">{tag("plugin")}<code class="inv">{esc(card.invocation)}</code></div>'
        f'<h3 class="hero-name"><a href="{esc(page.href(card.path))}">{esc(plugin.name)}</a></h3>'
        f'<p class="hero-desc">{esc(plugin.description)}</p>'
        f'<div class="hero-counts">{counts}</div></div>'
        '<div class="hero-side">'
        f'<div class="hero-version">{version}{pill}</div>{release_state(plugin)}'
        f'{copy_button(plugin.name, "Copy install commands", primary=True)}'
        f'<noscript><pre class="cmd">{esc(page.lines([plugin.name]))}</pre></noscript>'
        f'<a class="hero-link" href="{esc(page.href(card.path))}">Plugin page, components and versions →</a>'
        "</div></article>"
    )


# The search page (index.html) -------------------------------------------------------------------------


def index_page(page: Page, market: Marketplace, components: list[tuple[Card, Plugin]]) -> str:
    plugins = market.plugins
    names = [p.name for p in plugins]
    type_counts = {"plugin": len(plugins)}
    for t in COMPONENT_TYPES:
        type_counts[t] = sum(1 for c, _ in components if c.type == t)

    chips = "".join(
        f'<button type="button" class="chip" data-filter-type="{t}" aria-pressed="false">'
        f'<span class="dot dot-{t}" aria-hidden="true"></span>{esc(TYPE_LABEL[t])} '
        f'<span class="chip-count">{type_counts[t]}</span></button>'
        for t in TYPES
    )
    plugin_filter = ""
    if len(plugins) > 1:  # AC-12
        plugin_filter = (
            '<div class="chips" role="group" aria-label="Filter by plugin"><span class="chips-label">Plugin</span>'
            + "".join(
                f'<button type="button" class="chip" data-filter-plugin="{esc(p.name)}" aria-pressed="false">'
                f"{esc(p.name)}</button>"
                for p in plugins
            )
            + "</div>"
        )

    groups = []
    for t in COMPONENT_TYPES:
        cards = [(c, p) for c, p in components if c.type == t]
        if not cards:
            continue
        groups.append(
            f'<section class="group" aria-labelledby="g-{t}"><h2 id="g-{t}">{esc(TYPE_PLURAL[t])} '
            f'<span class="count">{len(cards)}</span></h2><div class="grid">'
            + "".join(card_html(page, c, p) for c, p in cards)
            + "</div></section>"
        )

    builder_boxes = "".join(
        '<label class="tick">'
        f'<input type="checkbox" checked data-builder-plugin="{esc(p.name)}">'
        f'<span><span class="strong">{esc(p.name)}</span> <span class="mono muted small">{esc(p.version)}'
        f'{" · unreleased" if p.released is False else ""}</span><br>'
        f'<span class="muted small">{esc(cut(p.description, 90))}</span></span></label>'
        for p in plugins
    )
    pool = "".join(card_html(page, p.card, p) for p in plugins if p.card)

    body = (
        '<main id="main" class="wrap main-index">'
        # Marketplace header with its install block (AC-17, AC-21, AC-22).
        '<section class="hero" data-start aria-labelledby="mk"><div class="hero-text">'
        '<p class="eyebrow">Claude Code marketplace</p>'
        f'<h1 id="mk">{esc(market.name)}</h1><p class="lede">{esc(market.description)}</p></div>'
        '<div class="panel install-panel"><div class="panel-head"><span id="addlbl" class="strong">Add the marketplace</span>'
        f"{page.scope_switch()}</div>"
        f'<div class="cmd-row"><pre class="cmd" id="market-cmd" data-cmd="market" aria-labelledby="addlbl">'
        f"{esc(page.lines([]))}</pre>"
        '<button type="button" class="btn btn-code needs-js" data-copy-target="market-cmd" '
        'aria-label="Copy the marketplace command"><span class="btn-label">Copy</span></button></div>'
        '<p class="scope-note muted small" data-scope-note>Project scope: written to .claude/settings.json, '
        "shared with the repo.</p></div></section>"
        # AC-20
        f'<noscript><div class="note" role="note">{ICON_INFO}<p><strong>Search needs JavaScript.</strong> '
        "Turn it on to search, or browse every item below; each item page works without it.</p></div></noscript>"
        # Search field, chips (AC-11, AC-12, AC-15)
        '<section id="search" class="search needs-js" aria-label="Search">'
        '<label class="search-label" for="q">Search skills, agents, commands, hooks and bin commands</label>'
        f'<div class="search-box">{ICON_SEARCH}'
        '<input id="q" type="search" maxlength="200" autocomplete="off" spellcheck="false" '
        'placeholder="Describe what you need, e.g. I need a skill for reviewing code" aria-describedby="search-hint">'
        '<button type="button" class="btn-ghost" id="clear" hidden>Clear</button>'
        '<kbd title="Press / to search" id="search-hint" aria-label="Press slash to search">/</kbd></div>'
        '<div class="chips" role="group" aria-label="Filter by type"><span class="chips-label">Type</span>'
        f"{chips}</div>{plugin_filter}</section>"
        # Start state (AC-17)
        '<div id="start" data-start>'
        f'<section class="group" aria-labelledby="g-plugin"><h2 id="g-plugin">Plugins <span class="count">{len(plugins)}</span></h2>'
        '<div class="hero-list">' + "".join(plugin_hero(page, p) for p in plugins) + "</div></section>"
        + "".join(groups)
        + "</div>"
        # Results (AC-5..9)
        '<section id="results" class="results" hidden aria-labelledby="rh">'
        '<div class="results-head"><h2 id="rh"></h2><p id="results-note" class="muted small"></p></div>'
        '<div class="grid" id="results-grid"></div>'
        '<section id="docs" class="docs" hidden aria-labelledby="fh"><h2 id="fh">In the docs <span class="count" id="docs-count"></span></h2>'
        '<p class="muted small">Text matches in docs, templates, READMEs, changelogs and the contributing guide. Each opens the file on '
        '<code>main</code> on GitHub.</p><ol class="docs-list" id="docs-list"></ol></section></section>'
        # Nothing matched (AC-16)
        f'<section id="empty" class="empty" hidden aria-labelledby="eh">{ICON_EMPTY}'
        '<h2 id="eh">Nothing matched</h2><p class="muted" id="empty-note">No card or file matches this query and these filters.</p>'
        '<button type="button" class="btn btn-outline" id="empty-clear">Clear search and filters</button></section>'
        '<div id="live" class="sr-only" aria-live="polite"></div>'
        # Install builder (AC-25)
        '<section id="builder" class="panel builder" aria-labelledby="bh">'
        '<div class="builder-title"><div><h2 id="bh">Install builder</h2>'
        '<p class="muted">Tick plugins, pick a scope, and copy the commands, or the settings that running them writes.</p></div>'
        f"{page.scope_switch()}</div>"
        '<div class="builder-row"><fieldset class="builder-plugins"><legend>Plugins</legend>'
        f"{builder_boxes}</fieldset>"
        '<div class="builder-out"><div><div class="block-head"><span class="strong" id="bc-l">Commands</span>'
        '<button type="button" class="btn btn-outline btn-sm needs-js" data-copy-target="builder-cmds" '
        'aria-label="Copy the install commands"><span class="btn-label">Copy commands</span></button></div>'
        f'<pre class="cmd" id="builder-cmds" data-cmd="builder" aria-labelledby="bc-l">{esc(page.lines(names))}</pre></div>'
        '<div data-project-only><div class="block-head"><span class="strong" id="bs-l">Or add to <code>.claude/settings.json</code></span>'
        '<button type="button" class="btn btn-outline btn-sm needs-js" data-copy-target="builder-settings" '
        'aria-label="Copy the settings JSON"><span class="btn-label">Copy JSON</span></button></div>'
        f'<pre class="json" id="builder-settings" data-cmd="settings" aria-labelledby="bs-l">'
        f"{esc(settings_fragment(market.source, market.name, names))}</pre></div></div></div></section>"
        f'<template id="card-pool">{pool}</template>'
        "</main>"
    )
    return page.doc(
        f"{market.name} catalog",
        body,
        scripts=("vendor/minisearch.js", "search-core.js", "search.js"),
        description=market.description,
    )


# Plugin page ---------------------------------------------------------------------------------------


def _rows(page: Page, plugin: Plugin) -> str:
    out = []
    for t in COMPONENT_TYPES:
        cards = [c for c in plugin.cards if c.type == t]
        if not cards:
            continue
        rows = "".join(
            '<li class="row">'
            f'<a class="row-name" href="{esc(page.href(c.path))}">{esc(c.name)}</a>'
            f'<code class="row-inv">{esc(c.invocation)}</code>'
            f'<span class="row-desc">{esc(cut(c.description, 140)) or ("No usage text." if t == "bin" else "")}</span></li>'
            for c in cards
        )
        out.append(f'<h3 class="eyebrow">{esc(TYPE_PLURAL[t])}</h3><ul class="rows">{rows}</ul>')
    return "".join(out)


def _history(plugin: Plugin) -> str:
    if not plugin.has_changelog:
        return '<p class="muted">This plugin has no version history: it has no <code>CHANGELOG.md</code>.</p>'
    if not plugin.versions:
        return '<p class="muted">Its <code>CHANGELOG.md</code> has no <code>## &lt;version&gt;</code> heading yet.</p>'
    items = []
    for v in plugin.versions:
        tag_ = plugin.version_tags.get(v.version)
        if tag_:
            state = (
                f'<span class="muted small">Released {esc(tag_.date)}</span> '
                f'<a class="mono small" href="{esc(GITHUB)}/releases/tag/{esc(tag_.name)}" rel="noopener noreferrer">'
                f"{esc(tag_.name)} ↗</a>"
            )
            dot = "ver-dot ver-released"
        else:
            state = '<span class="pill pill-warn">unreleased</span>'
            dot = "ver-dot ver-unreleased"
        current = '<span class="muted small">current</span>' if v.version == plugin.version else ""
        note = f'<span class="muted small">{esc(v.note)}</span>' if v.note else ""
        entries = markdown.render(v.entries_md, plugin.changelog_path, 2) if v.entries_md else ""
        items.append(
            f'<li class="ver"><span class="{dot}" aria-hidden="true"></span>'
            f'<div class="ver-head"><h3 class="mono">{esc(v.version)}</h3>{state}{current}{note}</div>'
            f'<div class="md ver-body">{entries}</div></li>'
        )
    return '<ol class="timeline">' + "".join(items) + "</ol>"


def plugin_page(page: Page, plugin: Plugin) -> str:
    market = page.market
    card = plugin.card
    assert card is not None
    banner = ""
    if plugin.released is False:  # AC-29
        banner = (
            f'<div class="banner" role="note">{ICON_INFO}<p><strong>Version {esc(plugin.version)} is unreleased.</strong> '
            f"There is no tag <code>{esc(plugin.release_tag_name)}</code> yet, so installing gets the current "
            "<code>main</code>.</p></div>"
        )
    elif plugin.released:
        banner = f'<div class="released-line">{release_state(plugin)}</div>'
    else:
        banner = release_state(plugin)

    if plugin.local:
        components = (
            f'<section aria-labelledby="ch"><h2 id="ch">Components <span class="count">{len(plugin.cards)}</span></h2>'
            + (_rows(page, plugin) or '<p class="muted">This plugin has no components.</p>')
            + "</section>"
        )
        cl_link = (
            f'From <a href="{esc(blob_url(plugin.changelog_path))}" rel="noopener noreferrer">CHANGELOG.md</a>, newest first. '
            if plugin.has_changelog
            else ""
        )
        history = (
            '<section class="history" aria-labelledby="vh"><h2 id="vh">Version history</h2>'
            f'<p class="muted small">{cl_link}A version is released once its tag exists.</p>{_history(plugin)}</section>'
        )
        source = f'<a href="{esc(tree_url(plugin.source_dir))}" rel="noopener noreferrer">{esc(plugin.source_dir)} ↗</a>'
    else:
        components = '<p class="muted">Its components live in another repository, so this catalog lists none.</p>'
        history = (
            '<section class="history" aria-labelledby="vh"><h2 id="vh">Version history</h2>'
            '<p class="muted">This plugin has no version history here: its <code>CHANGELOG.md</code> is not in this repo.</p></section>'
        )
        source = (
            f'<a href="{esc(plugin.source_link)}" rel="noopener noreferrer">{esc(plugin.source_link)} ↗</a>'
            if plugin.source_link
            else "another repository"
        )

    details = [("Version", f'<span class="mono">{esc(plugin.version or "—")}</span>')]
    if plugin.author:
        details.append(("Author", esc(plugin.author)))
    if plugin.license:
        details.append(("Licence", esc(plugin.license)))
    details.append(("Source", source))
    dl = "".join(f'<div class="dl-row"><dt>{k}</dt><dd>{v}</dd></div>' for k, v in details)
    if plugin.keywords:
        kws = "".join(f'<span class="kw">{esc(k)}</span>' for k in plugin.keywords)
        dl += f'<div class="dl-row dl-col"><dt>Keywords</dt><dd class="kws">{kws}</dd></div>'

    body = (
        '<main id="main" class="wrap main-page">'
        f'<nav class="crumbs" aria-label="Breadcrumb"><a href="{esc(page.root())}">{esc(market.name)}</a> '
        f'<span aria-hidden="true">/</span> <span aria-current="page">{esc(plugin.name)}</span></nav>'
        '<div class="two-col"><div class="col-main">'
        f'<div class="card-top-left">{tag("plugin")}<code class="inv">{esc(card.invocation)}</code></div>'
        f'<h1 class="page-title">{esc(plugin.name)}</h1><p class="lede">{esc(plugin.description)}</p>'
        f"{banner}{components}{history}</div>"
        '<aside class="col-side" aria-label="Install and details">'
        '<div class="panel side-panel"><div class="panel-head"><h2 class="h-small">Install</h2>'
        f"{page.scope_switch()}</div>"
        f'<pre class="cmd" id="plugin-cmd" data-cmd="plugin" data-plugin="{esc(plugin.name)}">{esc(page.lines([plugin.name]))}</pre>'
        f'{copy_button(plugin.name, "Copy install commands", primary=True, target="plugin-cmd")}</div>'
        f'<dl class="panel details">{dl}</dl></aside></div></main>'
    )
    return page.doc(f"{plugin.name} · {market.name} catalog", body, description=plugin.description)


# Item page -------------------------------------------------------------------------------------------


def _related(page: Page, title: str, hint: str, cards: list[Card]) -> str:
    if cards:
        items = "".join(
            f'<li><a href="{esc(page.href(c.path))}"><span class="mono rel-inv">{esc(c.invocation)}</span>{tag(c.type, True)}</a></li>'
            for c in cards
        )
        listing = f'<ul class="rel-list">{items}</ul>'
    else:
        listing = '<p class="muted small">None.</p>'
    return (
        f'<section class="panel rel"><h2 class="h-small">{esc(title)} <span class="count">{len(cards)}</span></h2>'
        f'<p class="muted small">{hint}</p>{listing}</section>'
    )


def item_page(page: Page, card: Card, plugin: Plugin, uses: list[Card], used_by: list[Card]) -> str:
    market = page.market
    arg_hint = next((v for k, v in card.fields if k == "argument-hint"), "")
    inv = card.invocation + (f" {arg_hint}" if arg_hint and card.type in ("skill", "command") else "")
    shown_fields = [(k, v) for k, v in card.fields if k != "argument-hint"]
    fields = ""
    if shown_fields:
        fields = '<dl class="fields">' + "".join(
            f'<div class="dl-row"><dt>{esc(k)}</dt><dd class="mono">{esc(v)}</dd></div>' for k, v in shown_fields
        ) + "</dl>"
    state = ' · <span class="warn-text">unreleased</span>' if plugin.released is False else ""
    note_state = (
        " Not yet tagged: you get the current <code>main</code>."
        if plugin.released is False
        else ""
    )
    file_name = card.source_path.rsplit("/", 1)[-1]
    short_src = card.source_path[len(plugin.source_dir) + 1 :] if plugin.source_dir else card.source_path

    if card.body_md:
        body_html = markdown.render(card.body_md, card.source_path, 1)
        footnote = (
            f'<p class="md-foot muted small">Rendered from <code>{esc(file_name)}</code> at <code>{esc(page.short)}</code>. '
            "Raw HTML in the source shows as text.</p>"
        )
    elif card.body_pre:
        label = "Usage text" if card.type == "bin" else "Hook entry"
        body_html = f'<h2>{label}</h2><pre class="pre-block">{esc(card.body_pre)}</pre>'
        footnote = f'<p class="md-foot muted small">Read from <code>{esc(short_src)}</code> at <code>{esc(page.short)}</code>.</p>'
    else:
        body_html = '<p class="muted">This command has no usage text.</p>'
        footnote = ""

    body = (
        '<main id="main" class="wrap main-page">'
        f'<nav class="crumbs" aria-label="Breadcrumb"><a href="{esc(page.root())}">{esc(market.name)}</a> '
        f'<span aria-hidden="true">/</span> <a href="{esc(page.href(plugin.card.path))}">{esc(plugin.name)}</a> '
        f'<span aria-hidden="true">/</span> {esc(card.type)} <span aria-hidden="true">/</span> '
        f'<span aria-current="page">{esc(card.name)}</span></nav>'
        '<section class="panel item-head" aria-labelledby="t"><div class="item-main">'
        f'<div class="card-top-left">{tag(card.type)}<span class="muted small">in <a href="{esc(page.href(plugin.card.path))}">'
        f'{esc(plugin.name)}</a> <span class="mono">{esc(plugin.version)}</span>{state}</span></div>'
        f'<h1 id="t" class="page-title">{esc(card.name)}</h1>'
        f'<code class="inv-big">{esc(inv)}</code>'
        f'<p class="item-desc">{esc(card.description) if card.description else "No description."}</p>{fields}</div>'
        '<div class="item-side">'
        f'<div class="item-scope"><span class="muted small">Install scope</span>{page.scope_switch()}</div>'
        f'{copy_button(plugin.name, "Copy install commands", primary=True)}'
        f'<noscript><pre class="cmd">{esc(page.lines([plugin.name]))}</pre></noscript>'
        f'<p class="muted small">Installs the <strong>{esc(plugin.name)}</strong> plugin, '
        f'<span data-scope-name>project</span> scope.{note_state}</p>'
        f'<a class="src-link" href="{esc(blob_url(card.source_path))}" rel="noopener noreferrer">{ICON_FILE}'
        f"{esc(short_src)} on GitHub ↗</a></div></section>"
        '<div class="two-col"><article class="md col-main" aria-label="'
        f'{esc(file_name)}">{body_html}{footnote}</article>'
        '<aside class="col-side" aria-label="Related">'
        + _related(page, "Uses", "Cards whose invocation appears in this file.", uses)
        + _related(page, "Used by", f"Cards whose text names <code>{esc(card.invocation)}</code>.", used_by)
        + "</aside></div></main>"
    )
    return page.doc(f"{card.name} ({TYPE_LABEL[card.type].lower()}) · {plugin.name} · {market.name} catalog", body, description=card.description)

