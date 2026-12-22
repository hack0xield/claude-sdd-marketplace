"""Run the selected tests with their project's adapter.

sdd-test [--project <name>] <selection>...

The selection is test paths or IDs (`tests/test_a.py::test_x`) and the runner's own filters
(`-k ...`, `-t ...`). Paths are relative to the current folder; the first one that exists picks
the project or part (`.claude/sdd.json`), and every path is rewritten relative to its folder,
where the command runs. With no path, `--project` names it, else the current folder does.
A run the adapter knows exits 0 without running a test fails.
Exit: the runner's, 1 for a run that ran no test, 2 for wrong usage or no project.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

from sdd import config as sdd_config


def split_id(arg: str) -> tuple[str, str]:
    """`tests/a.py::test_x` -> (`tests/a.py`, `::test_x`)."""
    head, sep, tail = arg.partition("::")
    return head, sep + tail


def main(argv: list[str]) -> int:
    args = list(argv)
    project_name = None
    if args[:1] == ["--project"]:
        if len(args) < 2:
            print(__doc__, file=sys.stderr)
            return 2
        project_name, args = args[1], args[2:]
    try:
        cfg = sdd_config.load()
    except sdd_config.ConfigError as error:
        print(f"sdd-test: {error}", file=sys.stderr)
        return 2
    paths = [a for a in args if not a.startswith("-") and Path(split_id(a)[0]).exists()]
    if paths:
        owner = cfg.owner_of(Path(split_id(paths[0])[0]))
    elif project_name and (project := cfg.project(project_name)):
        owner = (project, project.path, project.adapter)
    else:
        owner = cfg.owner_of(Path.cwd())
    if owner is None:
        print("sdd-test: no project in .claude/sdd.json holds the selection", file=sys.stderr)
        return 2
    _, folder, adapter = owner
    selection = []
    for arg in args:
        head, tail = split_id(arg)
        selection.append(os.path.relpath(Path(head).resolve(), folder) + tail if arg in paths else arg)
    command = adapter.test(selection)
    if command is None:
        print(f"sdd-test: adapter {adapter.name} has no test command; set `test` in .claude/sdd.json", file=sys.stderr)
        return 2
    shown = command if isinstance(command, str) else shlex.join(command)
    print(f"$ ({os.path.relpath(folder, cfg.root)}) {shown}", flush=True)
    result = subprocess.run(
        ["bash", "-c", command] if isinstance(command, str) else command,
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    print(result.stdout, end="")
    if result.returncode == 0 and (reason := adapter.no_tests_ran(shown, result.stdout)):
        print(f"sdd-test: FAIL, {reason}")
        return 1
    return result.returncode
