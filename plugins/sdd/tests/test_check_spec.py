"""Tests of `sdd-check-spec`: plan commands holding a backtick (conventions 8.3), the README limit, chunks."""

from pathlib import Path

import pytest
from conftest import config
from sdd import check_spec as cs
from sdd import plan_text
from sdd import verify_plan as vp
from sdd.config import Config


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    """Specs in tmp_path/specs, one roadmap with stage item B0.1, tooling in agent-workflow/."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "roadmap.md").write_text("# Roadmap\n\n- **B0.1** A sample item\n")
    settings = {
        "docs": {"specs": "specs", "roadmaps": ["roadmap.md"], "stage_letters": "AB", "tooling_folder": "agent-workflow"}
    }
    return config(tmp_path, settings)

SPEC = """# Spec

- Status: approved
- Stage: —

## 1. Problem

## 2. Acceptance criteria

- **AC-1** The script shall pass.
- **AC-2** The script shall fail.
"""

PLAN = """# Plan

- Spec: [spec.md](spec.md) · Project: backtester · Workflow: single-agent · Chunks: main

## 1. Constraints

## 2. Steps

### 2.1 [ ] One
- Covers: AC-1, AC-2
- Check: {check}

## 3. Verification

- AC-1 — {verification}
- AC-2 — the reader sees the output is short

## 4. Open findings

_None._
"""

PYTEST = "`uv run pytest -q tests/test_a.py`"
STEP = (
    "plan.md: step 2.1: Check command holds a backtick; write it without one (conventions 8.3)"
)
AC_22 = '`grep -F "without \\`--full\\`" ../.claude/agents/implementer.md`'


def backtick_findings(tmp_path: Path, cfg: Config, check: str, verification: str) -> list[str]:
    folder = tmp_path / "specs" / "agent-workflow" / "sample"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC, encoding="utf-8")
    plan = PLAN.format(check=check, verification=verification)
    (folder / "plan.md").write_text(plan, encoding="utf-8")
    return [line for line in cs.check_spec(folder, cfg) if "backtick" in line]


def test_check_spec_and_verify_plan_read_plans_with_the_same_regexes() -> None:
    for name in ("CHECK", "VERIFICATION", "LEADING_COMMAND", "PROJECT"):
        assert getattr(cs, name) is getattr(plan_text, name) is getattr(vp, name)


def test_the_test_time_budgets_ac_22_line_is_refused(tmp_path: Path, cfg: Config) -> None:
    found = backtick_findings(tmp_path, cfg, PYTEST, AC_22)

    assert found == [STEP.replace("step 2.1: Check", "AC-1 Verification")]


def test_an_escaped_backtick_check_is_refused(tmp_path: Path, cfg: Config) -> None:
    found = backtick_findings(tmp_path, cfg, "`printf a\\`b`", PYTEST)

    assert found == [STEP]


def test_an_unbalanced_quote_check_is_refused(tmp_path: Path, cfg: Config) -> None:
    found = backtick_findings(tmp_path, cfg, "`grep 'a`b' file.md`", PYTEST)

    assert found == [STEP]


def test_a_double_backtick_span_is_refused(tmp_path: Path, cfg: Config) -> None:
    found = backtick_findings(tmp_path, cfg, "``grep -F `x` file.md``", "``grep -F `x` file.md``")

    assert len(found) == 2


def test_normal_check_and_verification_lines_pass(tmp_path: Path, cfg: Config) -> None:
    check = "`uv run pytest -q -x --tb=short tests/test_a.py && uv run ruff check src/a.py`"
    verification = '`grep -F "don\'t" ../docs/README.md` shows the rule'

    assert backtick_findings(tmp_path, cfg, check, verification) == []


def test_verification_lines_leave_the_stage_line_readable(tmp_path: Path, cfg: Config) -> None:
    folder = tmp_path / "specs" / "backtester" / "B0-sample"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC.replace("Stage: —", "Stage: `B0.1`"), encoding="utf-8")
    (folder / "plan.md").write_text(PLAN.format(check=PYTEST, verification=PYTEST), encoding="utf-8")

    assert "the 'Stage:' line names no stage item" not in cs.check_spec(folder, cfg)


def cd_findings(tmp_path: Path, cfg: Config, plan: str) -> list[str]:
    folder = tmp_path / "specs" / "backtester" / "sample"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC, encoding="utf-8")
    (folder / "plan.md").write_text(plan, encoding="utf-8")
    return [line for line in cs.check_spec(folder, cfg) if "project dir" in line]


def test_a_command_that_enters_its_own_project_is_refused(tmp_path: Path, cfg: Config) -> None:
    # live-start-2026-12-15: verify-plan.py runs commands in backtester/, so all 26 failed on `cd`.
    plan = PLAN.format(
        check="`cd backtester && uv run pytest -q tests/test_a.py`",
        verification="`cd backtester/web && npm run test -- src/a.test.ts`",
    )

    assert cd_findings(tmp_path, cfg, plan) == [
        "plan.md: step 2.1: Check command starts with 'cd backtester'; it runs from the project dir, so drop it (plan template)",
        "plan.md: AC-1 Verification command starts with 'cd backtester'; it runs from the project dir, so drop it (plan template)",
    ]


def test_commands_run_from_the_project_dir_pass(tmp_path: Path, cfg: Config) -> None:
    plan = PLAN.format(check=PYTEST, verification="`cd web && npm run test -- src/a.test.ts`")

    assert cd_findings(tmp_path, cfg, plan) == []


def test_a_plan_with_no_project_may_enter_one(tmp_path: Path, cfg: Config) -> None:
    # Tooling plans name no project; their commands run from the repo root.
    plan = PLAN.format(
        check="`cd backtester && uv run pytest -q ../.claude/tests`", verification=PYTEST
    ).replace(" · Project: backtester", "")

    assert cd_findings(tmp_path, cfg, plan) == []


def test_a_manual_verification_line_passes(tmp_path: Path, cfg: Config) -> None:
    found = backtick_findings(tmp_path, cfg, PYTEST, "the reader sees `--full` in the help")

    assert found == []


def readme_case(tmp_path: Path, monkeypatch, size: int) -> list[str]:
    folder = tmp_path / "docs" / "specs" / "proj" / "B1-x"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC.replace("Status: approved", "Status: done"))
    (tmp_path / "proj").mkdir()
    (tmp_path / "proj" / "README.md").write_text("x" * size)
    return cs.check_readme(folder, config(tmp_path))


def test_a_project_readme_over_the_limit_is_refused(tmp_path: Path, monkeypatch) -> None:
    assert readme_case(tmp_path, monkeypatch, 26_000) == [
        "proj/README.md is 26 KB, over 25 KB: link to the spec instead of restating it (conventions 3.5)"
    ]


def test_a_project_readme_at_the_limit_passes(tmp_path: Path, monkeypatch) -> None:
    assert readme_case(tmp_path, monkeypatch, 25_000) == []


def test_a_folder_with_no_project_readme_passes(tmp_path: Path, cfg: Config) -> None:
    folder = tmp_path / "agent-workflow" / "x"
    folder.mkdir(parents=True)
    assert cs.check_readme(folder, config(tmp_path)) == []


CHUNK_STEPS = "### 2.1 [ ] One\n- Check: `true`\n\n### 2.2 [ ] Two\n- Check: `true`\n"


def test_a_chunk_marked_opus_or_sonnet_passes() -> None:
    assert cs.check_chunks("2.1 opus | 2.2 sonnet", CHUNK_STEPS) == []


def test_a_chunk_naming_another_model_is_refused() -> None:
    found = cs.check_chunks("2.1 | 2.2 haiku", CHUNK_STEPS)

    assert found == ["plan.md: Chunks: '2.2 haiku' names model 'haiku'; a chunk names only `opus` (conventions 8.11)"]
