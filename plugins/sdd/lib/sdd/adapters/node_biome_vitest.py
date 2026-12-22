"""Node with npm, Biome, Vitest and Playwright.

Covered rerun: when the full check printed `ok e2e` (the whole Playwright suite, after a
build), a command whose `&&` parts include `npm run e2e` with only `-- e2e/<file>` paths runs
without its `npm run build` part and with that part as `npx playwright test --list <paths>`,
to prove the paths still select tests; its other parts run as written.

Trap: `npm run test -- <file> -t <name>` exits 0 when no test title matches, so a passing run
whose Vitest summary shows no passed test counts as failed.
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

from sdd.adapters import Adapter, Covered, Stage, split

E2E_STAGE = "e2e"
E2E_PATH = re.compile(r"e2e/[\w./-]+\.spec\.ts(?::\d+)?")
SHELL_SYNTAX = re.compile(r"[;|&<>$`()\\*?{}\[\]~'\"]")
TESTS_LINE = re.compile(r"^\s*Tests\s+(.+)$", re.MULTILINE)


class NodeBiomeVitest(Adapter):
    name = "node-biome-vitest"
    extensions = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".jsonc", ".css")

    needs = (
        "Biome and Vitest as dev dependencies, and a `test` script that runs `vitest run`; "
        "with Playwright, `build` and `e2e` scripts for the full check"
    )

    def detect(self, folder: Path) -> bool:
        if (folder / "biome.json").is_file() or (folder / "biome.jsonc").is_file():
            return (folder / "package.json").is_file()
        deps = dependencies(folder)
        return "@biomejs/biome" in deps or "vitest" in deps

    def check_stages(self, folder: Path) -> list[Stage]:
        stages = [Stage("fast", "biome", "npx biome check ."), Stage("fast", "vitest", "npm run --silent test")]
        if "@playwright/test" in dependencies(folder):
            stages.append(Stage("full", self.settings.get("e2e_stage", E2E_STAGE), "npm run --silent build && npm run --silent e2e"))
        return stages

    def lint(self, files: list[str], check_only: bool = False) -> list[list[str] | str]:
        return [["npx", "biome", "check", *([] if check_only else ["--write"]), *files]]

    def test(self, selection: list[str]) -> list[str]:
        return ["npm", "run", "test", "--", *selection]

    def covered(self, command: str, check_output: str) -> Covered | None:
        stage = self.settings.get("e2e_stage", E2E_STAGE)
        if not re.search(rf"^ok\s+{re.escape(stage)}\s", check_output, re.MULTILINE):
            return None
        listed = e2e_listed(command)
        return Covered(listed, "e2e ") if listed else None

    def no_tests_ran(self, command: str, output: str) -> str | None:
        argv = split(command) or []
        if "-t" not in argv and not any(a.startswith(("-t=", "--testNamePattern")) for a in argv):
            return None
        summaries = TESTS_LINE.findall(output)
        if summaries and not any(re.search(r"\d+ (passed|failed)", s) for s in summaries):
            return "no test title matched -t (Vitest exits 0 then)"
        return None


def dependencies(folder: Path) -> dict:
    """The dependencies and dev dependencies in the folder's package.json; empty without one."""
    try:
        data = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {**data.get("dependencies", {}), **data.get("devDependencies", {})}


def e2e_listed(command: str) -> str | None:
    """The command with the e2e run the full check covered only listed, else None.

    Splits on `&&` only. `npm run build` is dropped, `npm run e2e` or `npm run e2e -- <e2e/ paths>`
    becomes `npx playwright test --list [paths]`, every other part stays. None when no part is
    such an e2e run, when an e2e run has any other argument (it may select beyond the whole-suite
    run), or when a token holds other shell syntax.
    """
    tokens = split(command)
    if tokens is None:
        return None
    if any(t != "&&" and SHELL_SYNTAX.search(t) for t in tokens):
        return None
    parts: list[list[str]] = [[]]
    for token in tokens:
        if token == "&&":
            parts.append([])
        else:
            parts[-1].append(token)
    if not all(parts):
        return None
    out, listed = [], False
    for part in parts:
        if part == ["npm", "run", "build"]:
            continue
        if part[:3] == ["npm", "run", "e2e"]:
            paths = part[3:]
            if paths[:1] == ["--"]:
                paths = paths[1:]
            elif paths:
                return None
            if not all(E2E_PATH.fullmatch(p) and ".." not in p for p in paths):
                return None
            out.append(["npx", "playwright", "test", "--list", *paths])
            listed = True
        else:
            out.append(part)
    return " && ".join(shlex.join(part) for part in out) if listed else None
