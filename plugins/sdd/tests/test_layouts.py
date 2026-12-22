"""A second repo layout and the generic adapter, run through the `bin/` commands as a consumer would."""

import json
import subprocess
from pathlib import Path

from conftest import BIN, git

SPEC = """# Spec: S2-export

- Status: {status}
- Sources: the export issue

## 1. Problem and motivation

## 2. Goals

## 3. Non-goals

{non_goals}

## 4. User stories

## 5. Acceptance criteria

- **AC-1** WHEN the user exports, the tool shall write a CSV file. (covers S2.1, REQ-1.1)

## 6. Edge cases

## 7. Non-functional requirements

## 8. Inputs (provenance)

- The rows [reused: store]

## 9. Untrusted inputs

## 10. Decisions

## 11. Open questions
"""

PLAN = """# Plan: S2 export

- Spec: [spec.md](spec.md) · Project: tool · Workflow: single-agent · Chunks: main

## 1. Constraints

## 2. Steps

### 2.1 [ ] Export
- Covers: AC-1
- Check: `{check}`

## 3. Verification

- AC-1 — `{verification}`

## 4. Open findings

_None._
"""

LAYOUT = {
    "owner_term": "lead",
    "docs": {
        "root": "design",
        "specs": "design/features",
        "tooling_folder": "infra",
    },
    "projects": {
        "tool": {
            "adapter": "generic",
            "check": "make check",
            "check_full": "make full",
            "lint": "echo LINT {files}",
            "test": "echo TEST {selection}",
            "extensions": [".go"],
        }
    },
}


def run(cwd: Path, command: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(BIN / command), *args], cwd=cwd, capture_output=True, text=True, check=False)


def layout_repo(repo, status: str = "approved", non_goals: str = "") -> Path:
    root = repo(LAYOUT)
    (root / "design" / "features" / "tool" / "S2-export").mkdir(parents=True)
    folder = root / "design" / "features" / "tool" / "S2-export"
    (folder / "spec.md").write_text(SPEC.format(status=status, non_goals=non_goals))
    (folder / "plan.md").write_text(PLAN.format(check="echo step", verification="echo verified"))
    (root / "tool").mkdir()
    (root / "tool" / "Makefile").write_text("full:\n\t@echo 'ok   build 0.1 s'\ncheck:\n\t@echo 'ok   build 0.1 s'\n")
    (root / "tool" / "main.go").write_text("package main\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "layout")
    return root


def test_a_spec_in_the_second_layout_passes(repo) -> None:
    root = layout_repo(repo)
    result = run(root, "sdd-check-spec", "design/features/tool/S2-export")
    assert (result.returncode, result.stdout.strip()) == (0, "OK"), result.stdout + result.stderr


def test_the_tracing_options_are_gone(repo) -> None:
    root = layout_repo(repo)
    for args in (["--coverage"], ["--stage", "S2"]):
        result = run(root, "sdd-check-spec", *args)
        assert result.returncode == 2, args
        assert "sdd-check-spec <spec folder>" in result.stderr


def test_an_sdd_json_with_the_dropped_doc_keys_loads_with_a_warning(repo) -> None:
    old = {**LAYOUT, "docs": {**LAYOUT["docs"], "numbered": {"REQ": "r.md"}, "requirements": ["X"], "stage_letters": "S"}}
    root = layout_repo(repo)
    (root / ".claude" / "sdd.json").write_text(json.dumps(old))
    result = run(root, "sdd-check-spec", "design/features/tool/S2-export")
    assert (result.returncode, result.stdout.strip()) == (0, "OK"), result.stdout + result.stderr
    assert result.stderr.strip() == (
        "sdd: .claude/sdd.json has docs.numbered, docs.requirements, docs.stage_letters, "
        "which sdd no longer reads; remove them"
    )


def test_a_step_check_running_the_projects_check_command_is_refused(repo) -> None:
    root = layout_repo(repo)
    plan = root / "design" / "features" / "tool" / "S2-export" / "plan.md"
    plan.write_text(PLAN.format(check="go test ./... && make check", verification="echo verified"))
    result = run(root, "sdd-check-spec", str(plan.parent))
    assert "plan.md: step 2.1: Check runs make check; a step Check runs only its own tests (conventions 8.3)" in result.stdout


def test_verify_plan_runs_the_generic_projects_full_check_and_commands(repo) -> None:
    root = layout_repo(repo)
    result = run(root, "sdd-verify-plan", "design/features/tool/S2-export")
    assert result.returncode == 0, result.stdout
    lines = result.stdout.splitlines()
    assert lines[0].split() == ["ok", "make", "full", "make", "full"]
    assert "verify-plan: 3 ok (0 ran in make full), 0 failed, 0 manual" in lines[-1]


def test_lint_and_test_use_the_generic_commands(repo) -> None:
    root = layout_repo(repo)
    lint = run(root, "sdd-lint", "tool/main.go", "tool/Makefile")
    assert lint.returncode == 0, lint.stdout + lint.stderr
    assert "skip tool/Makefile: no adapter lints it" in lint.stdout
    assert "ok   tool: echo LINT main.go" in lint.stdout
    test = run(root / "tool", "sdd-test", "main.go", "-run", "TestX")
    assert test.returncode == 0, test.stdout + test.stderr
    assert "TEST main.go -run TestX" in test.stdout


def test_a_repo_without_sdd_json_uses_defaults(repo) -> None:
    root = repo(None)
    folder = root / "docs" / "specs" / "tooling" / "x"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC.format(status="draft", non_goals="").replace(" (covers S2.1, REQ-1.1)", ""))
    result = run(root, "sdd-check-spec", str(folder))
    assert (result.returncode, result.stdout.strip()) == (0, "OK"), result.stdout


def test_a_broken_sdd_json_exits_2(repo) -> None:
    root = repo(None)
    (root / ".claude").mkdir()
    (root / ".claude" / "sdd.json").write_text("{not json")
    (root / "s").mkdir()
    (root / "s" / "spec.md").write_text("# x\n")
    result = run(root, "sdd-check-spec", "s")
    assert result.returncode == 2
    assert "sdd.json" in result.stderr
