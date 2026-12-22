"""Build the whole site into one folder (D-1). Nothing is written unless every source reads cleanly (AC-32)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import COMPONENT_TYPES, blob_url, gitinfo, markdown, relations, render, sources
from .sources import Card, Plugin

STATIC = Path(__file__).resolve().parent.parent / "static"
EXCLUDED_DIRS = {"lib", "tests", ".github"}  # AC-10
TYPE_ORDER = {t: i for i, t in enumerate(("plugin", *COMPONENT_TYPES))}
INDEX_VERSION = 1


def is_doc(path: str, plugin_dirs: list[str]) -> bool:
    """A Markdown file the search lists under "In the docs" (AC-9, AC-10, 6.11)."""
    parts = path.split("/")
    if not path.endswith(".md") or any(p in EXCLUDED_DIRS for p in parts[:-1]):
        return False
    if path.startswith("docs/specs/"):  # 6.11: the repo's own specs are not visitor docs.
        return False
    if parts[-1] in ("README.md", "CHANGELOG.md") or path == "CONTRIBUTING.md":
        return True
    if path.startswith("docs/"):  # the repo-root docs/ and its subfolders
        return True
    return any(path.startswith(f"{d}/docs/") or path.startswith(f"{d}/templates/") for d in plugin_dirs)


def _doc_plugin(path: str, plugins: list[Plugin]) -> str:
    for p in plugins:
        if p.local and path.startswith(p.source_dir + "/"):
            return p.name
    return ""


def ordered_components(market: sources.Marketplace) -> list[tuple[Card, Plugin]]:
    """Components ordered by type (skill, agent, command, hook, bin), then name (AC-17)."""
    items = [(c, p) for p in market.plugins for c in p.cards]
    items.sort(key=lambda cp: (TYPE_ORDER[cp[0].type], cp[0].name.lower(), cp[0].plugin))
    return items


def search_index(repo: Path, market: sources.Marketplace, commit: str, components: list[tuple[Card, Plugin]]) -> dict:
    cards = [c for c in (p.card for p in market.plugins) if c] + [c for c, _ in components]
    plugin_dirs = [p.source_dir for p in market.plugins if p.local]
    docs = []
    for path in gitinfo.tracked_files(repo):
        if not is_doc(path, plugin_dirs) or not (repo / path).is_file():
            continue
        text = markdown.plain_text((repo / path).read_text(encoding="utf-8", errors="replace"), path)
        if text:
            docs.append({"id": f"doc:{path}", "path": path, "url": blob_url(path), "plugin": _doc_plugin(path, market.plugins), "text": text})
    return {
        "v": INDEX_VERSION,
        "commit": commit,
        "marketplace": {"name": market.name, "description": market.description, "source": market.source},
        "types": ["plugin", *COMPONENT_TYPES],
        "plugins": [
            {"name": p.name, "version": p.version, "released": p.released, "description": p.description}
            for p in market.plugins
        ],
        "cards": [
            {
                "id": c.id,
                "type": c.type,
                "plugin": c.plugin,
                "name": c.name,
                "inv": c.invocation,
                "desc": c.description,
                "body": c.body_text,
                "url": c.path,
            }
            for c in cards
        ],
        "docs": docs,
    }


def render_site(repo: Path) -> dict[str, str]:
    """Every output file (site path -> text). Raises BuildError before anything is written."""
    commit = gitinfo.commit(repo)
    tags = gitinfo.release_tags(repo)
    market = sources.read(repo, tags)
    components = ordered_components(market)
    all_cards = [p.card for p in market.plugins if p.card] + [c for c, _ in components]
    uses, used_by = relations.link(all_cards)

    files: dict[str, str] = {}
    files["index.html"] = render.index_page(render.Page(market, commit, 0), market, components)
    for plugin in market.plugins:
        files[f"{plugin.name}/index.html"] = render.plugin_page(render.Page(market, commit, 1), plugin)
        for card in plugin.cards:
            files[f"{card.path}index.html"] = render.item_page(
                render.Page(market, commit, 3), card, plugin, uses[card.id], used_by[card.id]
            )
    index = search_index(repo, market, commit[0], components)
    files["search-index.json"] = json.dumps(index, ensure_ascii=False, separators=(",", ":"))
    files[".nojekyll"] = ""
    return files


def write(files: dict[str, str], out: Path) -> None:
    if out.exists():
        if any(out.iterdir()) and not (out / ".nojekyll").exists():
            raise SystemExit(f"{out}: not empty and not a site this builder wrote; refusing to replace it")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for rel, text in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    shutil.copytree(STATIC, out / render.ASSETS)


def build(repo: Path, out: Path) -> dict[str, str]:
    files = render_site(repo)
    write(files, out)
    return files
