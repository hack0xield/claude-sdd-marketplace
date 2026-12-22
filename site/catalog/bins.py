"""The usage text of a `bin/` command, read without running it (AC-3, 6.9).

- A Python file with a module docstring: that docstring.
- A thin Python launcher (`from <pkg>.cli import run` ... `run("<name>")`): the docstring of the
  module `<pkg>/cli.py`'s `COMMANDS["<name>"]` names, under the plugin's `lib/`.
- A shell script: its leading `#` comment block after the shebang.
- Anything else: no usage text.
"""

from __future__ import annotations

import ast
from pathlib import Path


def usage_text(path: Path, plugin_dir: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    first = text.splitlines()[0] if text else ""
    if path.suffix == ".py" or (first.startswith("#!") and "python" in first):
        return _python_usage(text, plugin_dir)
    if first.startswith("#!") and any(sh in first for sh in ("sh", "bash", "zsh")):
        return _comment_block(text)
    return ""


def first_line(usage: str) -> str:
    for line in usage.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _docstring(text: str) -> tuple[str, ast.Module | None]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return "", None
    return (ast.get_docstring(tree) or "").strip(), tree


def _python_usage(text: str, plugin_dir: Path) -> str:
    doc, tree = _docstring(text)
    if doc or tree is None:
        return doc
    package = name = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.endswith(".cli"):
            if any(a.name == "run" for a in node.names):
                package = node.module[: -len(".cli")]
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "run"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            name = node.args[0].value
    if not package or not name:
        return ""
    lib = plugin_dir / "lib"
    cli = lib.joinpath(*package.split("."), "cli.py")
    module = _commands(cli).get(name)
    if not module:
        return ""
    target = lib.joinpath(*module.split(".")).with_suffix(".py")
    if not _inside(target, plugin_dir):
        return ""
    try:
        return _docstring(target.read_text(encoding="utf-8"))[0]
    except (OSError, UnicodeDecodeError):
        return ""


def _commands(cli: Path) -> dict[str, str]:
    try:
        tree = ast.parse(cli.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "COMMANDS" for t in node.targets):
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                return {}
            if isinstance(value, dict):
                return {str(k): str(v) for k, v in value.items()}
    return {}


def _comment_block(text: str) -> str:
    out: list[str] = []
    for line in text.splitlines()[1:]:
        if line.startswith("#"):
            out.append(line[1:].strip())
        elif line.strip() or out:
            break
    return "\n".join(out).strip()


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False
