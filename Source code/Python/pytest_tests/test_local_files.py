"""`local files`: browsing local/ from the page, and `/download/local/...`."""
import os

from colloquy import local_files as node
from colloquy.server2 import local_files

from test_standby import FakeWSGI, header


def make_local(tmp_path):
    (tmp_path / "test results" / "test sensors").mkdir(parents=True)
    (tmp_path / "test results" / "test sensors" / "run one.csv").write_bytes(b"a,b\n1,2\n")
    (tmp_path / "videos").mkdir()
    (tmp_path / "videos" / "clip.mp4").write_bytes(b"\0" * (local_files.CHUNK + 10))
    (tmp_path / "params.json").write_text("{}")
    (tmp_path.parent / "outside.txt").write_text("not yours")
    return tmp_path


def test_any_file_under_local_is_found_and_nothing_outside_it(tmp_path):
    root = make_local(tmp_path / "local")
    assert local_files.find(("params.json",), root) == (root / "params.json").resolve()
    assert local_files.find(("videos", "clip.mp4"), root) is not None
    for wrong in [(), ("videos",), ("missing.csv",), ("..", "outside.txt"),
                  (str(tmp_path / "outside.txt"),)]:
        assert local_files.find(wrong, root) is None, wrong


def test_a_file_is_handed_out_in_pieces_as_an_attachment(tmp_path, monkeypatch):
    root = make_local(tmp_path / "local")
    monkeypatch.setattr(local_files, "ROOT", root)

    status, headers, body = FakeWSGI().get("/download/local/videos/clip.mp4")
    assert status.startswith("200")
    pieces = list(body)
    assert len(pieces) == 2 and sum(map(len, pieces)) == local_files.CHUNK + 10
    assert header(headers, "Content-Length") == str(local_files.CHUNK + 10)
    assert header(headers, "Content-Type") == "video/mp4"
    assert header(headers, "Content-Disposition").startswith('attachment; filename="clip.mp4"')

    status, _, body = FakeWSGI().get(
        "/download/local/test%20results/test%20sensors/run%20one.csv"
    )
    assert status.startswith("200") and b"".join(body) == b"a,b\n1,2\n"

    for wrong in ("../outside.txt", "videos", "missing.csv", "videos/../../outside.txt"):
        status, _, _ = FakeWSGI().get(f"/download/local/{wrong}")
        assert status.startswith("404"), wrong


def test_each_folder_is_a_node_and_its_files_a_table_of_links(tmp_path, monkeypatch):
    root = make_local(tmp_path / "local")
    monkeypatch.setattr(local_files, "ROOT", root)
    local = node.LocalFolder(None, root)

    assert local.name == "local files"
    assert list(local.snapshot_children) == ["test results", "videos"]
    results = local.snapshot_children["test results"]
    sensors = results.snapshot_children["test sensors"]
    assert sensors.name == "test sensors"

    markup = node.table(root / "test results" / "test sensors", ("test results", "test sensors"))
    assert 'href="/download/local/test%20results/test%20sensors/run%20one.csv"' in markup
    assert "run one.csv" in markup
    assert "(no files here)" in node.table(root / "test results", ("test results",))
    # The leaf's name is never a child's: a subfolder called that is left out.
    (root / node.FILES_KEY).mkdir()
    assert node.FILES_KEY not in local.snapshot_children


def test_files_are_newest_first_and_a_long_folder_is_cut_short(tmp_path, monkeypatch):
    for index in range(5):
        path = tmp_path / f"{index}.log"
        path.write_text("x")
        os.utime(path, (1000 + index, 1000 + index))
    monkeypatch.setattr(local_files, "MAX_LISTED", 3)
    monkeypatch.setattr(local_files, "ROOT", tmp_path)
    entries, total = local_files.files(tmp_path)
    assert [e.name for e in entries] == ["4.log", "3.log", "2.log"] and total == 5
    assert "newest 3 of 5" in node.table(tmp_path, ())


def test_a_folder_that_vanished_draws_rather_than_raises(tmp_path):
    gone = tmp_path / "gone"
    assert local_files.folders(gone) == []
    assert local_files.files(gone) == ([], 0)
    assert "(no files here)" in node.table(gone, ("gone",))


def test_sizes_read_as_people_say_them():
    assert local_files.size_text(12) == "12 B"
    assert local_files.size_text(2048) == "2.0 KB"
    assert local_files.size_text(5 * 1024 * 1024) == "5.0 MB"
