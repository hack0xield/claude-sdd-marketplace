"""Any stack: commands from `sdd.json` only, run as written, with no covered-rerun skip.

Settings (the project's or part's object in `sdd.json`), each a bash command run in its folder:
- `lint`: lints and fixes; `{files}` becomes the shell-quoted file list;
- `lint_check`: lints without changing files; falls back to `lint`;
- `test`: `{selection}` becomes the shell-quoted selection;
- `extensions`: the file suffixes `lint` takes, such as `[".go"]`; every file when absent.
"""

from __future__ import annotations

import shlex
from pathlib import Path

from sdd.adapters import Adapter, Stage


class Generic(Adapter):
    name = "generic"
    needs = "its `lint`, `lint_check` and `test` commands in sdd.json, and its checks in check.sh"

    def detect(self, folder: Path) -> bool:
        return True

    def check_stages(self, folder: Path) -> list[Stage]:
        lint = self.settings.get("lint_check") or self.settings.get("lint")
        test = self.settings.get("test")
        stages = []
        if lint:
            stages.append(Stage("fast", "lint", lint.replace("{files}", ".")))
        if test:
            stages.append(Stage("fast", "test", test.replace("{selection}", "").strip()))
        return stages or [Stage("fast", "todo", 'echo "add this project\'s checks to check.sh" >&2; false')]

    def handles(self, path: Path) -> bool:
        extensions = self.settings.get("extensions")
        return path.suffix in extensions if extensions else bool(self.settings.get("lint"))

    def lint(self, files: list[str], check_only: bool = False) -> list[list[str] | str]:
        template = (self.settings.get("lint_check") if check_only else None) or self.settings.get("lint")
        if not template:
            return []
        return [template.replace("{files}", shlex.join(files))]

    def test(self, selection: list[str]) -> str | None:
        template = self.settings.get("test")
        return template.replace("{selection}", shlex.join(selection)) if template else None
