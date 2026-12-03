# -*- coding: utf-8 -*-
# Source code/Python/colloquy/server2/local_files.py

"""`/download/local/<path>`: any file under `local/`, as a download.

`local/` is the machine's working state (test results, logs, videos,
params), git-ignored, so the installation laptop's copy never reaches the
other computer except through here. The `local files` node draws the
folders; this is the half that answers with the bytes.

A route rather than a tree command because the answer is a file (a tree
command cannot have the last word), off the command lock like every other
download, and streamed in pieces because a video can be hundreds of
megabytes. The path comes from the address bar, so `..`, an absolute path
or a link pointing out of `local/` must find nothing rather than what it
names. Stdlib only, and nothing here raises for a path that is not there.
"""
import mimetypes
import time
from pathlib import Path
from typing import Iterator, List, NamedTuple, Optional, Sequence, Tuple
from urllib.parse import quote

ROOT = Path("local")
PREFIX = "/download/local/"
CHUNK = 64 * 1024
# More than any folder here holds by hand; a runaway log folder is cut
# short with a note rather than drawn whole.
MAX_LISTED = 500


class Entry(NamedTuple):
    name: str
    size: int
    modified: float


def _base(root) -> Path:
    return Path(ROOT if root is None else root).resolve()


def _inside(base: Path, path: Path) -> bool:
    return path == base or base in path.parents


def find(parts: Sequence[str], root=None) -> Optional[Path]:
    """The file `parts` names under `root` (`ROOT`), or None."""
    if not parts:
        return None
    base = _base(root)
    try:
        path = base.joinpath(*parts).resolve()
        if not _inside(base, path) or path == base or not path.is_file():
            return None
    except (OSError, ValueError):
        return None
    return path


def is_inside(folder: Path, root=None) -> bool:
    """Whether `folder` really lies under `root` once links are followed."""
    try:
        return _inside(_base(root), Path(folder).resolve())
    except (OSError, ValueError):
        return False


def folders(folder: Path, root=None) -> List[str]:
    """The subfolders of `folder` that stay inside `root`, by name."""
    found = []
    try:
        for entry in sorted(Path(folder).iterdir(), key=lambda e: e.name.lower()):
            if entry.is_dir() and is_inside(entry, root):
                found.append(entry.name)
    except OSError:
        return []
    return found


def files(folder: Path, root=None) -> Tuple[List[Entry], int]:
    """(the newest `MAX_LISTED` files in `folder`, how many there are)."""
    found = []
    try:
        for entry in Path(folder).iterdir():
            try:
                if not entry.is_file() or not is_inside(entry, root):
                    continue
                stat = entry.stat()
            except OSError:
                continue
            found.append(Entry(entry.name, stat.st_size, stat.st_mtime))
    except OSError:
        return [], 0
    found.sort(key=lambda e: (-e.modified, e.name.lower()))
    return found[:MAX_LISTED], len(found)


def url(relative_parts: Sequence[str]) -> str:
    return PREFIX + "/".join(quote(part) for part in relative_parts)


def size_text(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size} B"  # unreachable; keeps the type checker content


def modified_text(seconds: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(seconds))


def headers(path: Path, length: int):
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if kind.startswith("text/"):
        kind += "; charset=utf-8"
    name = path.name.replace('"', "'")
    return [
        ("Content-Type", kind),
        (
            "Content-Disposition",
            f"attachment; filename=\"{name}\"; filename*=UTF-8''{quote(path.name)}",
        ),
        ("Content-Length", str(length)),
        ("Cache-Control", "no-store"),
    ]


def chunks(path: Path, size: int = CHUNK) -> Iterator[bytes]:
    """A file in pieces, for a response too big to hold whole."""
    with path.open("rb") as handle:
        while True:
            piece = handle.read(size)
            if not piece:
                return
            yield piece
