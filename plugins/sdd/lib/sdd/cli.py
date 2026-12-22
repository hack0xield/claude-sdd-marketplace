"""Entry points of the `bin/sdd-*` commands."""

from __future__ import annotations

import importlib

COMMANDS = {
    "check-spec": "sdd.check_spec",
    "verify-plan": "sdd.verify_plan",
    "ac-citations": "sdd.ac_citations",
    "git-guard": "sdd.git_guard",
    "session-metrics": "sdd.session_metrics",
    "lint": "sdd.lint",
    "test": "sdd.run_tests",
    "init": "sdd.init",
}


def run(name: str, argv: list[str]) -> int:
    return importlib.import_module(COMMANDS[name]).main(argv) or 0
