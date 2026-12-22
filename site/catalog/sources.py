"""Read the marketplace, its plugins and their components from the repo (AC-1, AC-3, AC-32, 6.1, 6.2)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import SOURCE_URL, BuildError, bins, changelog, frontmatter, markdown

MARKETPLACE = ".claude-plugin/marketplace.json"
PLUGIN_MANIFEST = ".claude-plugin/plugin.json"


@dataclass
class Card:
    type: str
    plugin: str
    name: str
    slug: str
    invocation: str
    description: str
    source_path: str  # repo-relative file the card is read from
    body_md: str = ""  # Markdown body (skill, agent, command)
    body_pre: str = ""  # preformatted body (bin usage text, hook entry)
    body_text: str = ""  # plain text for the search index
    fields: list[tuple[str, str]] = field(default_factory=list)  # other header fields, shown on the item page
    text_for_relations: str = ""

    @property
    def id(self) -> str:
        return f"{self.type}:{self.plugin}:{self.slug}"

    @property
    def path(self) -> str:
        """Site path of the card's page, relative to the site root."""
        if self.type == "plugin":
            return f"{self.plugin}/"
        return f"{self.plugin}/{self.type}/{self.slug}/"


@dataclass
class Plugin:
    name: str
    description: str
    version: str
    local: bool
    source_dir: str = ""  # repo-relative folder, when local
    source_link: str = ""  # where the plugin's source lives
    author: str = ""
    license: str = ""
    keywords: list[str] = field(default_factory=list)
    versions: list[changelog.Version] = field(default_factory=list)
    has_changelog: bool = False
    changelog_path: str = ""
    cards: list[Card] = field(default_factory=list)  # components, not the plugin card
    card: Card | None = None
    tag: object = None  # gitinfo.Tag of the current version, or None
    version_tags: dict = field(default_factory=dict)

    @property
    def released(self) -> bool | None:
        """True or False for a local plugin; None when releases are unknown (a plugin from another repo)."""
        return (self.tag is not None) if self.local else None

    @property
    def release_tag_name(self) -> str:
        return f"{self.name}--v{self.version}"


@dataclass
class Marketplace:
    name: str
    description: str
    owner: str
    license: str
    plugins: list[Plugin]
    source: str = SOURCE_URL


def _load_json(repo: Path, rel: str) -> object:
    path = repo / rel
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise BuildError(rel, "file not found") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise BuildError(rel, f"cannot read: {exc}") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise BuildError(rel, f"not valid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}") from None


def _str(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("-.")
    return slug or "item"


def _license(repo: Path) -> str:
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        try:
            head = (repo / name).read_text(encoding="utf-8")[:200]
        except OSError:
            continue
        if "MIT License" in head or head.startswith("MIT"):
            return "MIT"
    return ""


def _local_dir(repo: Path, source: object, plugin_root: str) -> Path | None:
    """The plugin's folder in this repo, or None when the entry's source is elsewhere (6.2)."""
    if not isinstance(source, str) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", source) or "@" in source.split("/")[0]:
        return None
    rel = source if source.startswith(("./", "../")) or not plugin_root else f"{plugin_root.rstrip('/')}/{source}"
    path = (repo / rel).resolve()
    try:
        path.relative_to(repo.resolve())
    except ValueError:
        return None
    return path


def _remote_link(source: object) -> str:
    if isinstance(source, str):
        return source if source.startswith(("http://", "https://")) else ""
    if isinstance(source, dict):
        kind = source.get("source")
        if kind == "github" and isinstance(source.get("repo"), str):
            return f"https://github.com/{source['repo']}"
        url = source.get("url")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            return url
    return ""


def read(repo: Path, tags: dict) -> Marketplace:
    """Read the whole catalog. Raises BuildError on the first problem of AC-32."""
    data = _load_json(repo, MARKETPLACE)
    if not isinstance(data, dict):
        raise BuildError(MARKETPLACE, "must be a JSON object")
    name = _str(data.get("name"))
    if not name:
        raise BuildError(MARKETPLACE, "lacks `name`")
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    description = _str(data.get("description")) or _str(meta.get("description"))
    owner = data.get("owner") if isinstance(data.get("owner"), dict) else {}
    plugin_root = _str(meta.get("pluginRoot"))
    entries = data.get("plugins")
    if not isinstance(entries, list):
        raise BuildError(MARKETPLACE, "lacks a `plugins` list")

    plugins: list[Plugin] = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict) or not _str(entry.get("name")):
            raise BuildError(MARKETPLACE, f"plugins[{i}] lacks `name`")
        # The name is a folder of the site: no path tricks, and no clash with the site's own files.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", _str(entry["name"])) or _str(entry["name"]).endswith(".json"):
            raise BuildError(MARKETPLACE, f"plugins[{i}] `name` `{entry['name']}` is not a plain plugin name")
        plugins.append(_plugin(repo, entry, plugin_root, tags))
    market = Marketplace(
        name=name,
        description=description,
        owner=_str(owner.get("name")),
        license=_license(repo),
        plugins=plugins,
    )
    for plugin in plugins:
        plugin.card = Card(
            type="plugin",
            plugin=plugin.name,
            name=plugin.name,
            slug=plugin.name,
            invocation=f"{plugin.name}@{market.name}",
            description=plugin.description,
            source_path=f"{plugin.source_dir}/{PLUGIN_MANIFEST}" if plugin.local else MARKETPLACE,
            body_text=plugin.description,
            text_for_relations=plugin.description,
        )
    return market


def _plugin(repo: Path, entry: dict, plugin_root: str, tags: dict) -> Plugin:
    entry_name = _str(entry["name"])
    folder = _local_dir(repo, entry.get("source"), plugin_root)
    if folder is None:
        return Plugin(
            name=entry_name,
            description=_str(entry.get("description")),
            version=_str(entry.get("version")),
            local=False,
            source_link=_remote_link(entry.get("source")),
            author=_str((entry.get("author") or {}).get("name")) if isinstance(entry.get("author"), dict) else "",
            license=_str(entry.get("license")),
            keywords=[k for k in entry.get("keywords") or [] if isinstance(k, str)],
        )
    rel_dir = folder.relative_to(repo.resolve()).as_posix()
    if not folder.is_dir():
        raise BuildError(MARKETPLACE, f"plugin `{entry_name}` source `{entry.get('source')}` is not a folder in this repo")
    manifest_rel = f"{rel_dir}/{PLUGIN_MANIFEST}"
    manifest = _load_json(repo, manifest_rel)
    if not isinstance(manifest, dict):
        raise BuildError(manifest_rel, "must be a JSON object")
    for key in ("name", "version"):
        if not _str(manifest.get(key)):
            raise BuildError(manifest_rel, f"lacks `{key}`")
    if _str(manifest["name"]) != entry_name:
        raise BuildError(
            manifest_rel, f"`name` is `{manifest['name']}` but the marketplace entry's `name` is `{entry_name}`"
        )
    author = manifest.get("author")
    plugin = Plugin(
        name=entry_name,
        description=_str(manifest.get("description")) or _str(entry.get("description")),
        version=_str(manifest["version"]),
        local=True,
        source_dir=rel_dir,
        source_link=f"{rel_dir}",
        author=_str(author.get("name")) if isinstance(author, dict) else _str(author),
        license=_str(manifest.get("license")),
        keywords=[k for k in manifest.get("keywords") or [] if isinstance(k, str)],
    )
    changelog_file = folder / "CHANGELOG.md"
    if changelog_file.is_file():
        plugin.has_changelog = True
        plugin.changelog_path = f"{rel_dir}/CHANGELOG.md"
        plugin.versions = changelog.parse(changelog_file.read_text(encoding="utf-8"))
    plugin.version_tags = {v: t for (p, v), t in tags.items() if p == plugin.name}
    plugin.tag = plugin.version_tags.get(plugin.version)
    plugin.cards = _components(repo, folder, rel_dir, plugin.name)
    return plugin


def _markdown_card(repo: Path, path: Path, rel: str, plugin: str, kind: str) -> Card:
    text = path.read_text(encoding="utf-8")
    fields, body = frontmatter.split(text)
    header_name = fields.get("name") if isinstance(fields.get("name"), str) else ""
    name = path.stem if kind == "command" else (header_name or "").strip()
    description = fields.get("description") if isinstance(fields.get("description"), str) else ""
    description = (description or "").strip()
    if kind != "command" and not name:
        raise BuildError(rel, "lacks the `name` header field")
    if not description:
        raise BuildError(rel, "lacks the `description` header field")
    if kind == "agent":
        invocation = f"{plugin}:{name}"
    else:
        invocation = f"/{plugin}:{name}"
    extra = []
    for key, value in fields.items():
        if key in ("name", "description"):
            continue
        shown = ", ".join(value) if isinstance(value, list) else str(value)
        extra.append((key, shown))
    return Card(
        type=kind,
        plugin=plugin,
        name=name,
        slug=slugify(name),
        invocation=invocation,
        description=description,
        source_path=rel,
        body_md=body,
        body_text=markdown.plain_text(body, rel),
        fields=extra,
        text_for_relations=text,
    )


_HOOK_WHEN = {"PreToolUse": "before each {m} call", "PostToolUse": "after each {m} call"}


def _hook_cards(repo: Path, rel: str, plugin: str) -> list[Card]:
    data = _load_json(repo, rel)
    events = data.get("hooks") if isinstance(data, dict) else None
    if not isinstance(events, dict):
        return []
    cards: list[Card] = []
    for event, groups in events.items():
        for group in groups if isinstance(groups, list) else []:
            if not isinstance(group, dict):
                continue
            matcher = _str(group.get("matcher"))
            for hook in group.get("hooks") or []:
                if not isinstance(hook, dict):
                    continue
                command = _str(hook.get("command")) or _str(hook.get("prompt"))
                status = _str(hook.get("statusMessage"))
                when = _HOOK_WHEN.get(event, "on {e}").format(m=matcher or "tool", e=event)
                if event not in _HOOK_WHEN and matcher:
                    when += f" ({matcher})"
                kind = _str(hook.get("type")) or "command"
                action = f"Runs {command}" if kind == "command" and command else f"A {kind} hook"
                fields = [("event", event)]
                if matcher:
                    fields.append(("matcher", matcher))
                fields.append(("type", kind))
                if command:
                    fields.append(("command" if kind == "command" else kind, command))
                if status:
                    fields.append(("statusMessage", status))
                entry = json.dumps({"matcher": matcher, "hooks": [hook]} if matcher else {"hooks": [hook]}, indent=2)
                name = status or (f"{event} {matcher}".strip())
                cards.append(
                    Card(
                        type="hook",
                        plugin=plugin,
                        name=name,
                        slug=slugify(name),
                        invocation=f"{event} ({matcher})" if matcher else event,
                        description=f"{action} {when}.",
                        source_path=rel,
                        body_pre=f'"{event}": [\n{entry}\n]',
                        body_text=" ".join(x for x in (event, matcher, command, status) if x),
                        fields=fields,
                        text_for_relations=" ".join(x for x in (command, status) if x),
                    )
                )
    return cards


def _components(repo: Path, folder: Path, rel_dir: str, plugin: str) -> list[Card]:
    cards: list[Card] = []
    skills = folder / "skills"
    for skill in sorted(skills.glob("*/SKILL.md")) if skills.is_dir() else []:
        cards.append(_markdown_card(repo, skill, f"{rel_dir}/skills/{skill.parent.name}/SKILL.md", plugin, "skill"))
    for kind, sub in (("agent", "agents"), ("command", "commands")):
        d = folder / sub
        for f in sorted(d.glob("*.md")) if d.is_dir() else []:
            cards.append(_markdown_card(repo, f, f"{rel_dir}/{sub}/{f.name}", plugin, kind))
    if (folder / "hooks" / "hooks.json").is_file():
        cards.extend(_hook_cards(repo, f"{rel_dir}/hooks/hooks.json", plugin))
    bindir = folder / "bin"
    for f in sorted(bindir.iterdir()) if bindir.is_dir() else []:
        if not f.is_file() or f.name.startswith("."):
            continue
        usage = bins.usage_text(f, folder)
        cards.append(
            Card(
                type="bin",
                plugin=plugin,
                name=f.name,
                slug=slugify(f.name),
                invocation=f.name,
                description=bins.first_line(usage),
                source_path=f"{rel_dir}/bin/{f.name}",
                body_pre=usage,
                body_text=usage,
                text_for_relations=usage,
            )
        )
    # 6.6 and hooks: two cards of one type and plugin never share a page.
    seen: dict[tuple[str, str], int] = {}
    for card in cards:
        key = (card.type, card.slug)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            card.slug = f"{card.slug}-{seen[key]}"
    return cards
