"""Stack adapters: how a project of one stack lints, tests and proves a rerun is covered.

A project in `sdd.json` names one adapter, built in (`python-uv`, `node-biome-vitest`,
`generic`) or the project's own: `"adapter": "file:<path from the repo root>.py"`, a module
with `create(settings: dict) -> Adapter`. `settings` is the project's or part's object in
`sdd.json`, so an adapter may read keys of its own there.

Every command an adapter returns runs in the project's or part's folder.
"""

from __future__ import annotations

import importlib.util
import shlex
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Covered:
    """A cheaper command that proves a covered one still selects tests, and the note to print:
    `(<prefix>ran in <check label>)`."""

    run: list[str] | str
    prefix: str = ""


@dataclass
class Stage:
    """One stage of a new project's check script (`sdd-init`): its tier (`fast`, or `full`
    only), the name it prints as `ok <name>`, and the bash command, run in its folder."""

    tier: str
    name: str
    command: str


class Adapter:
    name = "base"
    extensions: tuple[str, ...] = ()
    needs = ""
    """What the project must have for the adapter's commands to work, told by `sdd-init`."""

    def __init__(self, settings: dict | None = None) -> None:
        self.settings = settings or {}

    def detect(self, folder: Path) -> bool:
        """True when the folder's files show this stack (`/sdd:init`)."""
        return False

    def check_stages(self, folder: Path) -> list[Stage]:
        """The stages `sdd-init` writes into a new check script, keeping the names `covered`
        looks for."""
        return []

    def handles(self, path: Path) -> bool:
        """True when `lint` lints this file."""
        return path.suffix in self.extensions

    def lint(self, files: list[str], check_only: bool = False) -> list[list[str] | str]:
        """Commands that lint (and with `check_only` False, fix and format) the files."""
        return []

    def test(self, selection: list[str]) -> list[str] | str | None:
        """The command that runs the selected tests (paths, node IDs, filters)."""
        return None

    def covered(self, command: str, check_output: str) -> Covered | None:
        """When the project's full check already ran what `command` selects, the cheaper
        command that proves the selection still holds tests; else None. Allowlist only: when
        in doubt, None, and the command runs as written."""
        return None

    def no_tests_ran(self, command: str, output: str) -> str | None:
        """Why a command that exited 0 ran no test, when its stack exits 0 for that; else None."""
        return None


def load_adapter(name: str, root: Path, settings: dict) -> Adapter:
    from sdd.adapters import generic, node_biome_vitest, python_uv

    builtin = {
        "python-uv": python_uv.PythonUv,
        "node-biome-vitest": node_biome_vitest.NodeBiomeVitest,
        "generic": generic.Generic,
    }
    if name in builtin:
        return builtin[name](settings)
    if name.startswith("file:"):
        path = root / name.removeprefix("file:")
        spec = importlib.util.spec_from_file_location(f"sdd_adapter_{path.stem}", path)
        if not spec or not spec.loader or not path.is_file():
            raise ValueError(f"adapter file {path} not found")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.create(settings)
    raise ValueError(f"unknown adapter {name!r}; built in: {', '.join(builtin)}, or file:<path>")


def builtin_adapters() -> list[Adapter]:
    """The built-in adapters in detection order, generic last."""
    from sdd.adapters import generic, node_biome_vitest, python_uv

    return [python_uv.PythonUv(), node_biome_vitest.NodeBiomeVitest(), generic.Generic()]


def split(command: str) -> list[str] | None:
    try:
        return shlex.split(command)
    except ValueError:
        return None
