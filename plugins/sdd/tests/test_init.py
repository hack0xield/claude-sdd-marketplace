"""sdd-init: detection, the files it writes, and the check script it generates."""

import json
import os
import subprocess
from pathlib import Path

from conftest import BIN
from sdd import config as sdd_config
from sdd import init
from sdd.adapters.node_biome_vitest import NodeBiomeVitest
from sdd.adapters.python_uv import PythonUv

PYPROJECT = '[project]\nname = "x"\nversion = "0"\n'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run(repo: Path, *args: str, stdin: str | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(BIN / "sdd-init"), *args], cwd=repo, input=stdin, capture_output=True, text=True, check=False, env=env
    )


def stub_tools(folder: Path, fail: str = "", exit_code: int = 1) -> dict:
    """PATH with uv, npx and npm stubs that echo their arguments; the one whose arguments
    contain `fail` exits with `exit_code`."""
    folder.mkdir(exist_ok=True)
    for tool in ("uv", "npx", "npm"):
        stub = folder / tool
        stub.write_text(
            f'#!/bin/sh\necho "{tool} $*"\ncase "{tool} $*" in *"{fail or "@@none@@"}"*) exit {exit_code};; esac\n',
            encoding="utf-8",
        )
        stub.chmod(0o755)
    return {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


def test_detect_python_root_with_web_part(repo):
    root = repo()
    write(root / "pyproject.toml", PYPROJECT)
    write(root / "web" / "package.json", json.dumps({"devDependencies": {"vitest": "1"}}))
    write(root / "docs" / "package.json", "{}")  # docs is never a project or part

    proposal = init.detect(root)

    assert proposal["projects"] == {
        root.name: {"path": ".", "adapter": "python-uv", "parts": {"web": {"adapter": "node-biome-vitest"}}}
    }
    assert proposal["docs"]["roadmaps"] == ["roadmap.md"]


def test_detect_top_level_projects(repo):
    root = repo()
    write(root / "api" / "pyproject.toml", PYPROJECT)
    write(root / "web" / "biome.json", "{}")
    write(root / "web" / "package.json", "{}")
    write(root / "cli" / "go.mod", "module x\n")
    write(root / "notes" / "a.md", "x\n")

    proposal = init.detect(root)

    assert proposal["projects"] == {
        "api": {"adapter": "python-uv"},
        "cli": {"adapter": "generic"},
        "web": {"adapter": "node-biome-vitest"},
    }
    assert proposal["docs"]["stage_letters"] == "ACW"
    assert proposal["docs"]["roadmaps"] == ["roadmap-api.md", "roadmap-cli.md", "roadmap-web.md"]


def test_detect_prints_config_and_needs(repo):
    root = repo()
    write(root / "pyproject.toml", PYPROJECT)

    result = run(root, "detect")

    assert result.returncode == 0, result.stderr
    body = "\n".join(line for line in result.stdout.splitlines() if not line.startswith("#"))
    assert json.loads(body)["projects"][root.name]["adapter"] == "python-uv"
    assert "# " + root.name + " (python-uv) needs uv" in result.stdout


def test_apply_writes_files_and_keeps_existing(repo):
    root = repo()
    write(root / "pyproject.toml", PYPROJECT)
    write(root / "INSIGHTS.md", "mine\n")
    settings = init.detect(root)

    result = run(root, "apply", "-", "--local-templates", stdin=json.dumps(settings))

    assert result.returncode == 0, result.stderr
    assert "kept INSIGHTS.md (exists)" in result.stdout
    assert (root / "INSIGHTS.md").read_text(encoding="utf-8") == "mine\n"
    for path in (
        ".claude/sdd.json",
        "docs/README.md",
        ".claude/skills/README.md",
        "check.sh",
        "docs/specs/_template/spec.md",
        "docs/specs/_template/plan.md",
    ):
        assert f"wrote {path}" in result.stdout
    assert json.loads((root / ".claude/sdd.json").read_text(encoding="utf-8")) == settings
    assert os.access(root / "check.sh", os.X_OK)
    assert "missing docs/product.md (REQ)" in result.stdout
    assert "Read(**/.env)" in result.stdout and "settings.local.json)" not in result.stdout
    assert "`/sdd:spec-creator`" in result.stdout

    again = run(root, "apply", "-", stdin=json.dumps(settings))
    assert "wrote" not in again.stdout


def test_apply_rejects_unknown_adapter(repo):
    root = repo()

    result = run(root, "apply", "-", stdin=json.dumps({"projects": {"x": {"adapter": "nope"}}}))

    assert result.returncode == 2
    assert "unknown adapter 'nope'" in result.stderr
    assert not (root / ".claude" / "sdd.json").exists()


def test_overlay_layout_follows_config(repo):
    root = repo()
    settings = {
        "docs": {
            "numbered": {"BIZ": "product.md", "ARCH": "architecture.md", "DEV": "roadmap.md"},
            "requirements": ["BIZ"],
            "roadmaps": ["roadmap-api.md"],
            "stage_letters": "A",
            "overlay": "docs/README.md",
        },
        "projects": {"api": {"adapter": "python-uv"}},
    }
    cfg = sdd_config.from_dict(root, settings)

    text = init.overlay(cfg)

    assert "| `product.md` | What the product does and for whom | `BIZ-3.1` |" in text
    assert '| `roadmap-api.md` | Stages, their items and "Done when" | `A0.1` |' in text
    assert "| `../api/README.md` |" in text
    assert "| `../INSIGHTS.md`, `../api/INSIGHTS.md` | Engineering findings | — |" in text
    assert "{{" not in text


def test_check_script_meets_the_contract(repo, tmp_path):
    root = repo()
    write(root / "pyproject.toml", PYPROJECT)
    write(root / "web" / "package.json", json.dumps({"devDependencies": {"vitest": "1", "@playwright/test": "1"}}))
    init.apply(root, init.detect(root))

    full = subprocess.run(
        ["./check.sh", "--full"], cwd=root, capture_output=True, text=True, check=False, env=stub_tools(tmp_path / "ok")
    )

    assert full.returncode == 0, full.stdout + full.stderr
    stages = [line.split()[1] for line in full.stdout.splitlines() if line.startswith("ok ")]
    assert stages == ["ruff-check", "ruff-format", "pytest", "biome", "vitest", "pytest-slow", "e2e"]
    assert PythonUv().covered("uv run pytest -q tests/test_a.py", full.stdout) is not None
    assert NodeBiomeVitest().covered("npm run build && npm run e2e -- e2e/a.spec.ts", full.stdout) is not None

    fast = subprocess.run(
        ["./check.sh"], cwd=root, capture_output=True, text=True, check=False, env=stub_tools(tmp_path / "ok")
    )
    assert "pytest-slow" not in fast.stdout and "e2e" not in fast.stdout


def test_check_script_stops_at_a_failure_and_allows_no_slow_tests(repo, tmp_path):
    root = repo()
    write(root / "pyproject.toml", PYPROJECT)
    init.apply(root, init.detect(root))

    failed = subprocess.run(
        ["./check.sh"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=stub_tools(tmp_path / "f", fail="format"),
    )
    no_slow = subprocess.run(
        ["./check.sh", "--full"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=stub_tools(tmp_path / "s", fail="-m slow", exit_code=5),
    )

    assert failed.returncode == 1
    assert failed.stdout.splitlines()[-1] == "FAIL ruff-format"
    assert "ok   pytest" not in failed.stdout
    assert no_slow.returncode == 0, no_slow.stdout
    assert "ok   pytest-slow" in no_slow.stdout


def test_generic_check_script(repo):
    root = repo()
    settings = {
        "projects": {
            "cli": {"adapter": "generic", "lint_check": "golint {files}", "test": "go test {selection}"},
            "tool": {},
        }
    }
    write(root / "cli" / "go.mod", "module x\n")
    write(root / "tool" / "Makefile", "x:\n")

    init.apply(root, settings)

    cli = (root / "cli" / "check.sh").read_text(encoding="utf-8")
    assert "check lint 'golint .'" in cli and "check test 'go test'" in cli
    tool = subprocess.run(["./check.sh"], cwd=root / "tool", capture_output=True, text=True, check=False)
    assert tool.returncode == 1
    assert tool.stdout.splitlines()[-1] == "FAIL todo"
    assert "add this project's checks to check.sh" in tool.stdout


def test_project_with_its_own_check_gets_no_script(repo):
    root = repo()

    report = init.apply(root, {"projects": {"app": {"adapter": "python-uv", "check": "make check"}}})

    assert "skipped app check script: its check is `make check`" in report
    assert not (root / "app" / "check.sh").exists()
