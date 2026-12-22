"""Markdown to HTML for untrusted repo text (spec 9.1, 6.10).

- Raw HTML is never rendered: it shows as escaped text.
- A link keeps only an `http`/`https` target or a `#fragment`. A relative link names a repo file,
  so it becomes that file's URL on GitHub `main`. Any other target (`javascript:`, `data:`,
  `mailto:`, `//host`) is not a link: the Markdown shows as text.
- An image is never loaded (7.2): it becomes a link to its URL, labelled with its alt text.
"""

from __future__ import annotations

import html
import posixpath
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from markdown_it import MarkdownIt

from . import blob_url

_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def resolve_href(href: str, source_path: str) -> str | None:
    """The safe target for `href` in the file at repo path `source_path`, or None to drop the link."""
    href = href.strip()
    if not href or any(ord(c) < 32 for c in href):
        return None
    if href.startswith("#"):
        return href
    if href.startswith("//") or href.startswith("\\"):
        return None
    if _SCHEME.match(href):
        return href if urlsplit(href).scheme.lower() in ("http", "https") else None
    parts = urlsplit(href)
    base = posixpath.dirname(source_path)
    target = posixpath.normpath(posixpath.join(base, parts.path)) if parts.path else source_path
    if target.startswith("../") or target == ".." or target.startswith("/"):
        return None
    url = blob_url(target)
    return url + (f"#{parts.fragment}" if parts.fragment else "")


def _make(source_path: str, heading_shift: int) -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    md.enable(["table", "strikethrough"])
    md.validateLink = lambda url: resolve_href(url, source_path) is not None  # type: ignore[method-assign]
    md.normalizeLink = lambda url: resolve_href(url, source_path) or ""  # type: ignore[method-assign]

    def heading_open(self, tokens, idx, options, env):  # noqa: ANN001
        level = min(6, int(tokens[idx].tag[1]) + heading_shift)
        return f"<h{level}>"

    def heading_close(self, tokens, idx, options, env):  # noqa: ANN001
        level = min(6, int(tokens[idx].tag[1]) + heading_shift)
        return f"</h{level}>\n"

    # markdown-it keeps a link whose target failed validation, with an empty href: show its text only.
    def link_open(self, tokens, idx, options, env):  # noqa: ANN001
        href = tokens[idx].attrGet("href") or ""
        env.setdefault("links", []).append(bool(href))
        if not href:
            return '<span class="link-dropped">'
        extra = ' rel="noopener noreferrer"' if href.startswith("http") else ""
        return f'<a href="{html.escape(href)}"{extra}>'

    def link_close(self, tokens, idx, options, env):  # noqa: ANN001
        stack = env.get("links") or [True]
        return "</a>" if stack.pop() else "</span>"

    def image(self, tokens, idx, options, env):  # noqa: ANN001
        token = tokens[idx]
        src = token.attrGet("src") or ""
        alt = html.escape(token.content or src or "image")
        if not src:
            return alt
        return f'<a href="{html.escape(src)}" rel="noopener noreferrer">[image: {alt}]</a>'

    def table_open(self, tokens, idx, options, env):  # noqa: ANN001
        return '<div class="table-wrap"><table>\n'

    def table_close(self, tokens, idx, options, env):  # noqa: ANN001
        return "</table></div>\n"

    if heading_shift:
        md.add_render_rule("heading_open", heading_open)
        md.add_render_rule("heading_close", heading_close)
    md.add_render_rule("link_open", link_open)
    md.add_render_rule("link_close", link_close)
    md.add_render_rule("image", image)
    md.add_render_rule("table_open", table_open)
    md.add_render_rule("table_close", table_close)
    return md


def render(text: str, source_path: str, heading_shift: int = 1) -> str:
    """Safe HTML for the Markdown `text` of the repo file `source_path`."""
    return _make(source_path, heading_shift).render(text)


class _Text(HTMLParser):
    BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "tr", "td", "th", "blockquote", "br", "div"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):  # noqa: ANN001
        self.parts.append(data)


def plain_text(text: str, source_path: str) -> str:
    """The readable text of a Markdown file, for the search index."""
    parser = _Text()
    parser.feed(render(text, source_path, 0))
    return re.sub(r"\s+", " ", "".join(parser.parts)).strip()
