# -*- coding: utf-8 -*-
# Source code/Python/colloquy/server2/test_results.py

"""`/download/test-results/<folder>/<file>`: a recorded test result, as a file.

A route rather than a tree command because the answer is a file (a tree
command cannot have the last word), and off the command lock like every
other download. Only what is under `local/test results/` and has a suffix
in `SUFFIXES`: the path comes from the address bar, so `..` or an absolute
path must find nothing rather than whatever it names.
"""
from pathlib import Path

ROOT = Path("local/test results")
SUFFIXES = {".csv": "text/csv; charset=utf-8"}


def find(parts, root=None):
    """The file `parts` names under `root` (`ROOT`), or None."""
    if not parts:
        return None
    base = Path(ROOT if root is None else root).resolve()
    try:
        path = base.joinpath(*parts).resolve()
    except (OSError, ValueError):
        return None
    if base not in path.parents or path.suffix not in SUFFIXES or not path.is_file():
        return None
    return path


def headers(path, length):
    return [
        ("Content-Type", SUFFIXES[path.suffix]),
        ("Content-Disposition", f'attachment; filename="{path.name}"'),
        ("Content-Length", str(length)),
        ("Cache-Control", "no-store"),
    ]
