"""Lint the given files with their project's adapter, fixing and formatting them.

sdd-lint [--check] <file>...

Each file goes to the adapter of the deepest project or part folder in `.claude/sdd.json` that
holds it, and its commands run in that folder. `--check` changes no file (review). A file no
project holds, or whose adapter lints no such file, is listed as skipped.
Exit 0: every lint passed. Exit 1: a lint failed. Exit 2: wrong usage or a bad sdd.json.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

from sdd import config as sdd_config


def main(argv: list[str]) -> int:
    args = list(argv)
    check_only = "--check" in args
    files = [a for a in args if a != "--check"]
    if not files or any(f.startswith("-") for f in files):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        cfg = sdd_config.load()
    except sdd_config.ConfigError as error:
        print(f"sdd-lint: {error}", file=sys.stderr)
        return 2
    groups: dict[tuple[Path, int], tuple[object, list[str]]] = {}
    for name in files:
        path = Path(name).resolve()
        owner = cfg.owner_of(path)
        if owner is None or not owner[2].handles(path):
            print(f"skip {name}: no adapter lints it")
            continue
        _, folder, adapter = owner
        groups.setdefault((folder, id(adapter)), (adapter, []))[1].append(os.path.relpath(path, folder))
    failed = 0
    for (folder, _), (adapter, names) in groups.items():
        for command in adapter.lint(names, check_only):
            shown = command if isinstance(command, str) else shlex.join(command)
            result = subprocess.run(
                ["bash", "-c", command] if isinstance(command, str) else command,
                cwd=folder,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            where = os.path.relpath(folder, cfg.root)
            if result.returncode:
                failed += 1
                print(f"FAIL {where}: {shown}\n{result.stdout.rstrip()}")
            else:
                print(f"ok   {where}: {shown}")
    return 1 if failed else 0
