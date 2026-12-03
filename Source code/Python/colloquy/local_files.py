"""`local files`: browse this machine's `local/` folder and download from it.

Each folder is a node whose children are its subfolders, rescanned on
every request (the same arrangement as `logs`), and whose page lists its
files - newest first, with size, date and a download link to
`/download/local/...` (`server2/local_files.py`, which serves the bytes).

Read-only on purpose: nothing here deletes, renames or writes.
"""
from html import escape
from pathlib import Path

from colloquy.base import Base
from colloquy.server2 import local_files
from colloquy.ui import leaves

# The leaf holding the file table. A leaf must not share a name with a
# child, so a subfolder called this is left out of the links.
FILES_KEY = "files in this folder"


class LocalFolder(Base):
    def __init__(self, owner, folder, parts=()):
        super().__init__(owner=owner)
        self._folder = Path(folder)
        self._parts = tuple(parts)
        self._nodes = {}

    @property
    def name(self):
        return self._parts[-1] if self._parts else "local files"

    @property
    def snapshot_children(self):
        found = {}
        for name in local_files.folders(self._folder):
            if name == FILES_KEY:
                continue
            found[name] = self._nodes.get(name) or LocalFolder(
                self, self._folder / name, self._parts + (name,)
            )
        self._nodes = found
        return dict(found)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        try:
            markup = table(self._folder, self._parts)
        except Exception as error:  # noqa: BLE001 - a render must never raise
            markup = f"<div>(folder unavailable: {escape(repr(error))})</div>"
        states[FILES_KEY] = leaves.html(path, FILES_KEY, markup)
        return states


class LocalFiles(LocalFolder):
    def __init__(self, owner):
        super().__init__(owner, local_files.ROOT)


def table(folder, parts):
    """The file table for one folder, as HTML."""
    entries, total = local_files.files(folder)
    if not entries:
        return "<div>(no files here)</div>"
    rows = []
    for entry in entries:
        href = escape(local_files.url(tuple(parts) + (entry.name,)), quote=True)
        rows.append(
            "<tr>"
            f'<td><a href="{href}" download>{escape(entry.name)}</a></td>'
            f'<td style="text-align:right">{local_files.size_text(entry.size)}</td>'
            f"<td>{local_files.modified_text(entry.modified)}</td>"
            "</tr>"
        )
    note = ""
    if total > len(entries):
        note = f"<div>showing the newest {len(entries)} of {total} files</div>"
    return (
        "<table><tr><th>file</th><th>size</th><th>modified</th></tr>"
        + "".join(rows)
        + "</table>"
        + note
    )
