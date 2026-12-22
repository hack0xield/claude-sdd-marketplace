"""Adapter detection, commands and the Vitest `-t` trap; a project's own adapter file; sdd-lint routing."""

import json
import subprocess
from pathlib import Path

import pytest
from conftest import BIN, config, git
from sdd import verify_plan as vp
from sdd.adapters import builtin_adapters, load_adapter
from sdd.adapters.node_biome_vitest import NodeBiomeVitest
from sdd.adapters.python_uv import PythonUv


def test_detect_picks_the_stack_from_the_folders_files(tmp_path: Path) -> None:
    py, node = tmp_path / "py", tmp_path / "node"
    py.mkdir()
    node.mkdir()
    (py / "pyproject.toml").write_text("[project]\nname = 'x'\n")
    (node / "package.json").write_text(json.dumps({"devDependencies": {"vitest": "^3"}}))

    def detected(folder: Path) -> str:
        return next(a.name for a in builtin_adapters() if a.detect(folder))

    assert detected(py) == "python-uv"
    assert detected(node) == "node-biome-vitest"
    assert detected(tmp_path) == "generic"


def test_python_uv_lint_fixes_or_only_checks() -> None:
    adapter = PythonUv()
    assert adapter.lint(["a.py"]) == [["uv", "run", "ruff", "check", "--fix", "a.py"], ["uv", "run", "ruff", "format", "a.py"]]
    assert adapter.lint(["a.py"], check_only=True)[1] == ["uv", "run", "--frozen", "ruff", "format", "--check", "a.py"]
    assert adapter.handles(Path("a.py")) and not adapter.handles(Path("a.ts"))


def test_python_uv_stages_can_be_renamed() -> None:
    adapter = PythonUv({"stages": ["unit"]})
    assert adapter.covered("uv run pytest -q tests/test_a.py", "ok   unit 1.0 s\n")
    assert adapter.covered("uv run pytest -q tests/test_a.py", "ok   pytest 1.0 s\nok   pytest-slow 1 s\n") is None


VITEST_NONE = " Test Files  1 skipped (1)\n      Tests  4 skipped (4)\n"
VITEST_RAN = " Test Files  1 passed (1)\n      Tests  1 passed | 3 skipped (4)\n"


@pytest.mark.parametrize(
    ("command", "output", "trapped"),
    [
        ("npm run test -- src/a.test.ts -t AC-3", VITEST_NONE, True),
        ("npm run test -- src/a.test.ts -t AC-3", VITEST_RAN, False),
        ("npm run test -- src/a.test.ts", VITEST_NONE, False),
        ("npm run test -- src/a.test.ts -t AC-3", "no summary", False),
    ],
)
def test_vitest_t_with_no_matching_title_is_a_silent_pass(command: str, output: str, trapped: bool) -> None:
    assert bool(NodeBiomeVitest().no_tests_ran(command, output)) is trapped


def test_verify_plan_fails_a_vitest_t_run_that_ran_no_test(tmp_path: Path, monkeypatch, capsys) -> None:
    plan_dir = tmp_path / "docs" / "specs" / "p" / "x"
    plan_dir.mkdir(parents=True)
    (plan_dir / "plan.md").write_text(
        "- Project: app\n\n## 2. Steps\n\n## 3. Verification\n\n- AC-1 — `npm run test -- src/a.test.ts -t AC-1`\n"
    )
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "check.sh").write_text("")
    cfg = config(tmp_path, {"projects": {"app": {"adapter": "node-biome-vitest"}}})
    monkeypatch.setattr(vp, "run", lambda command, cwd: (True, "ok   vitest 1 s\n" if "check.sh" in command else VITEST_NONE))

    code = vp.main([str(plan_dir)], cfg)

    out = capsys.readouterr().out
    assert code == 1
    assert "FAIL   AC-1      npm run test -- src/a.test.ts -t AC-1" in out
    assert "no test title matched -t" in out


def test_a_projects_own_adapter_file_loads(tmp_path: Path) -> None:
    (tmp_path / "adapters").mkdir()
    (tmp_path / "adapters" / "mine.py").write_text(
        "from sdd.adapters import Adapter\n\n"
        "class Mine(Adapter):\n    name = 'mine'\n    extensions = ('.rs',)\n"
        "    def lint(self, files, check_only=False):\n        return [['cargo', 'clippy', *files]]\n\n"
        "def create(settings):\n    return Mine(settings)\n"
    )
    adapter = load_adapter("file:adapters/mine.py", tmp_path, {})
    assert adapter.name == "mine" and adapter.lint(["a.rs"]) == [["cargo", "clippy", "a.rs"]]


def test_an_unknown_adapter_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown adapter 'ruby'"):
        load_adapter("ruby", tmp_path, {})


def test_owner_of_picks_the_deepest_part(tmp_path: Path) -> None:
    cfg = config(tmp_path, {"projects": {"app": {"adapter": "python-uv", "parts": {"web": {"adapter": "node-biome-vitest"}}}}})
    project, folder, adapter = cfg.owner_of(tmp_path / "app" / "web" / "src" / "a.ts")
    assert (project.name, folder, adapter.name) == ("app", tmp_path / "app" / "web", "node-biome-vitest")
    assert cfg.owner_of(tmp_path / "app" / "src" / "a.py")[2].name == "python-uv"
    assert cfg.owner_of(tmp_path / "other.py") is None


def test_sdd_lint_runs_each_adapter_in_its_folder(repo, tmp_path: Path) -> None:
    fake = tmp_path / "fakebin"
    fake.mkdir()
    for tool in ("uv", "npx"):
        (fake / tool).write_text(f'#!/bin/sh\necho "{tool} in $(basename "$PWD"): $*"\n')
        (fake / tool).chmod(0o755)
    root = repo({"projects": {"app": {"adapter": "python-uv", "parts": {"web": {"adapter": "node-biome-vitest"}}}}})
    (root / "app" / "web" / "src").mkdir(parents=True)
    (root / "app" / "a.py").write_text("")
    (root / "app" / "web" / "src" / "b.ts").write_text("")
    git(root, "add", "-A")

    result = subprocess.run(
        [str(BIN / "sdd-lint"), "--check", "app/a.py", "app/web/src/b.ts"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": f"{fake}:/usr/bin:/bin"},
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok   app: uv run --frozen ruff check a.py" in result.stdout
    assert "ok   app/web: npx biome check src/b.ts" in result.stdout
