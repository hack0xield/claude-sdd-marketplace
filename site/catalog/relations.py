""""Uses" and "Used by" (AC-18): a card uses another when the other's invocation appears in its text.

An invocation counts only as a whole token: `sdd:reviewer` is not found in `sdd:code-reviewer`,
and `/sdd:implement` is not found in `/sdd:implementation-planner`.
"""

from __future__ import annotations

import re

from .sources import Card


def _pattern(invocation: str) -> re.Pattern[str]:
    # An agent's `sdd:x` must not match the skill form `/sdd:x`; a bin name may follow a `/` (`bin/sdd-x`).
    before = r"[\w:@./-]" if ":" in invocation and not invocation.startswith("/") else r"[\w:@.-]"
    return re.compile(r"(?<!" + before + ")" + re.escape(invocation) + r"(?![\w-]|\.\w)")


def link(cards: list[Card]) -> tuple[dict[str, list[Card]], dict[str, list[Card]]]:
    """Return (uses, used_by), each keyed by card id, in catalog order."""
    patterns = {c.id: _pattern(c.invocation) for c in cards}
    uses: dict[str, list[Card]] = {c.id: [] for c in cards}
    used_by: dict[str, list[Card]] = {c.id: [] for c in cards}
    for card in cards:
        for other in cards:
            if other.id == card.id or other.id not in patterns:
                continue
            if patterns[other.id].search(card.text_for_relations):
                uses[card.id].append(other)
                used_by[other.id].append(card)
    return uses, used_by
