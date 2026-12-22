"""Python with uv, ruff and pytest.

Covered rerun: when the full check printed `ok pytest` and `ok pytest-slow` (setting `stages`
names them), a `uv run [--frozen|--locked] pytest` command with only `-q`, `-x`,
`--tb=<style>`, `-k <expr>` and paths under `tests/` selects tests that run already ran, so it
runs with `--collect-only` instead, to prove it still selects tests.
"""

from __future__ import annotations

import re
from pathlib import Path

from sdd.adapters import Adapter, Covered, Stage, split

COVERED_FLAGS = {"-q", "-x"}
STAGES = ("pytest", "pytest-slow")


def stage_ok(output: str, stage: str) -> bool:
    return bool(re.search(rf"^ok\s+{re.escape(stage)}\s", output, re.MULTILINE))


class PythonUv(Adapter):
    name = "python-uv"
    extensions = (".py", ".pyi")
    needs = "uv with a uv.lock, and ruff and pytest as dev dependencies (`uv add --dev ruff pytest`); tests marked `slow` run in the full check only"

    def detect(self, folder: Path) -> bool:
        return (folder / "pyproject.toml").is_file()

    def check_stages(self, folder: Path) -> list[Stage]:
        return [
            Stage("fast", "ruff-check", "uv run --locked ruff check ."),
            Stage("fast", "ruff-format", "uv run --locked ruff format --check ."),
            Stage("fast", "pytest", 'uv run --locked pytest -q -m "not slow"'),
            # Exit 5: no test is marked slow.
            Stage("full", "pytest-slow", "uv run --locked pytest -q -m slow || [ $? -eq 5 ]"),
        ]

    def lint(self, files: list[str], check_only: bool = False) -> list[list[str] | str]:
        if check_only:
            return [
                ["uv", "run", "--frozen", "ruff", "check", *files],
                ["uv", "run", "--frozen", "ruff", "format", "--check", *files],
            ]
        return [["uv", "run", "ruff", "check", "--fix", *files], ["uv", "run", "ruff", "format", *files]]

    def test(self, selection: list[str]) -> list[str]:
        defaults = [flag for flag in ("-q", "--tb=short") if flag not in selection]
        if any(arg.startswith("--tb=") for arg in selection):
            defaults = [flag for flag in defaults if flag != "--tb=short"]
        return ["uv", "run", "pytest", *defaults, *selection]

    def full_passed(self, output: str) -> bool:
        """True when the full check's output shows every pytest stage passed."""
        return all(stage_ok(output, stage) for stage in self.settings.get("stages", STAGES))

    def covered(self, command: str, check_output: str) -> Covered | None:
        if not self.full_passed(check_output):
            return None
        argv = collect_only(command)
        return Covered(argv) if argv else None


def collect_only(command: str) -> list[str] | None:
    """The collect-only argv of a pytest command the full run covers, else None.

    An allowlist: any flag or token not known to keep the selection inside the full run
    (`-m`, `-o`, `-p`, `&&`, `cd`, ...) makes the command not covered.
    """
    argv = split(command)
    if argv is None:
        return None
    start = 3 if argv[2:3] in (["--frozen"], ["--locked"]) else 2
    if argv[:2] != ["uv", "run"] or argv[start : start + 1] != ["pytest"]:
        return None
    args = argv[start + 1 :]
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in COVERED_FLAGS or re.fullmatch(r"--tb=\w+", arg):
            index += 1
        elif arg == "-k" and index + 1 < len(args):
            index += 2
        elif re.fullmatch(r"tests/[\w./-]+(::[\w\[\].-]+)*", arg) and ".." not in arg:
            index += 1
        else:
            return None
    return argv[: start + 1] + ["--collect-only"] + args
