#!/usr/bin/env python3
"""Build the marketplace catalog for GitHub Pages (spec docs/specs/site/pages-catalog).

    python3 -m pip install --require-hashes -r site/requirements.txt
    python3 site/build.py [--repo <repo root>] [--out _site]
    python3 -m http.server -d _site 8000

Exits 1 with "<file>: <problem>" when a source is broken (AC-32); nothing is written then.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from catalog import BuildError  # noqa: E402
from catalog.build import build  # noqa: E402


def _toplevel() -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
    return Path(out.stdout.strip())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="site/build.py", description="Build the catalog site.")
    ap.add_argument("--repo", type=Path, help="repo root (default: the git top level of the working directory)")
    ap.add_argument("--out", type=Path, default=Path("_site"), help="output folder (default: _site)")
    args = ap.parse_args(argv)
    try:
        repo = args.repo or _toplevel()
        files = build(repo.resolve(), args.out)
    except BuildError as exc:
        print(f"build failed: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"build failed: not in a git repo ({exc.stderr.strip()})", file=sys.stderr)
        return 1
    pages = sum(1 for k in files if k.endswith(".html"))
    print(f"built {pages} pages into {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
