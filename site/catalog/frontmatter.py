"""A small reader for the YAML header of skill, agent and command files (stdlib only).

It covers what these headers use: `key: value` scalars (plain, quoted, folded over indented
lines), `|` and `>` block scalars, and lists written as `- item` lines or `[a, b]`.
"""

from __future__ import annotations

import json
import re

_KEY = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(?:\s+(.*))?$")


def split(text: str) -> tuple[dict[str, object], str]:
    """Return the header fields and the body. A file with no closed header has no fields."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end in range(1, len(lines)):
        if lines[end].strip() in ("---", "..."):
            return _parse(lines[1:end]), "\n".join(lines[end + 1 :]).lstrip("\n")
    return {}, text


def _scalar(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        try:
            return str(json.loads(raw))
        except ValueError:
            return raw[1:-1]
    if len(raw) >= 2 and raw[0] == raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    # A plain scalar ends at " #" (a comment).
    return re.split(r"\s+#", raw, maxsplit=1)[0].strip()


def _parse(lines: list[str]) -> dict[str, object]:
    fields: dict[str, object] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _KEY.match(line)
        if not m or line[:1].isspace():
            i += 1
            continue
        key, value = m.group(1), (m.group(2) or "").strip()
        i += 1
        cont: list[str] = []
        while i < len(lines) and (not lines[i].strip() or lines[i][:1].isspace() or lines[i].lstrip().startswith("- ")):
            if _KEY.match(lines[i]) and not lines[i][:1].isspace():
                break
            cont.append(lines[i])
            i += 1
        while cont and not cont[-1].strip():
            cont.pop()
        if value[:1] in ("|", ">"):
            body = _dedent(cont)
            fields[key] = "\n".join(body) if value[0] == "|" else _fold(body)
        elif value.startswith("[") and value.endswith("]"):
            fields[key] = [_scalar(v) for v in value[1:-1].split(",") if v.strip()]
        elif not value and cont and all(c.lstrip().startswith("- ") or not c.strip() for c in cont):
            fields[key] = [_scalar(c.lstrip()[2:]) for c in cont if c.strip()]
        else:
            parts = [value] + [c.strip() for c in cont if c.strip()]
            fields[key] = _scalar(" ".join(p for p in parts if p))
    return fields


def _dedent(lines: list[str]) -> list[str]:
    indents = [len(x) - len(x.lstrip()) for x in lines if x.strip()]
    cut = min(indents) if indents else 0
    return [x[cut:] for x in lines]


def _fold(lines: list[str]) -> str:
    paragraphs, current = [], []
    for x in lines:
        if x.strip():
            current.append(x.strip())
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return "\n".join(paragraphs)
