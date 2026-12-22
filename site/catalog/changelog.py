"""Version history from a plugin's CHANGELOG.md (AC-26, 6.3, 6.4)."""

from __future__ import annotations

import re
from dataclasses import dataclass

# `## <semver>` with optional text after it (6.4). A leading `v` is accepted.
HEADING = re.compile(
    r"^##\s+v?(?P<version>\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)(?:\s+(?P<rest>.*?))?\s*$"
)


@dataclass
class Version:
    version: str
    note: str  # text after the version on the heading line, e.g. "(2026-12-22)"
    entries_md: str


def parse(text: str) -> list[Version]:
    """The `## <semver>` sections, newest first. Other headings are not versions; their entries are dropped."""
    versions: list[Version] = []
    current: Version | None = None
    lines: list[str] = []
    in_fence = False

    def close() -> None:
        if current is not None:
            current.entries_md = "\n".join(lines).strip()
            versions.append(current)

    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        if not in_fence and re.match(r"^#{1,2}\s", line):
            close()
            lines = []
            m = HEADING.match(line)
            current = Version(m.group("version"), (m.group("rest") or "").strip(), "") if m else None
            continue
        if current is not None:
            lines.append(line)
    close()
    versions.sort(key=lambda v: _key(v.version), reverse=True)
    return versions


def _key(version: str) -> tuple:
    core, _, pre = version.split("+")[0].partition("-")
    nums = tuple(int(x) for x in core.split("."))
    # A release ranks above its pre-releases.
    pre_key = (1,) if not pre else (0, *[(0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")])
    return nums + (pre_key,)
