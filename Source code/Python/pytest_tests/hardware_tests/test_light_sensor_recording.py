"""`test teensy > record the light sensors`: the file it writes, the page
that reads it back, and the download that hands it out.

Per conftest: nothing is started and no port is opened. The recorder's
setup/loop/setdown are called by hand against a fake lead.
"""
from types import SimpleNamespace

import pytest

from colloquy.refusal import Refused

from colloquy.server2 import test_results
from colloquy.tests.test_teensy import sensor_recording as recording
from colloquy.tests.test_teensy import sketch

from test_teensy import built_node  # pytest_tests/hardware_tests/, on the path


def counts(first, rest=500):
    return (first,) + (rest,) * (len(sketch.SENSOR_NAMES) - 1)


class FakeLead:
    """Answers `?` as teensy_check 6 and `s` from a list, then silence."""

    def __init__(self, sensor_lines):
        self._sensor_lines = list(sensor_lines)
        self._last = None
        self.closed = False

    def write(self, data):
        self._last = data.decode("ascii").strip()

    def readline(self):
        if self._last == "?":
            return b"teensy_check firmware=6 board=teensy41 f_cpu=600000000\r\n"
        if self._last == "s" and self._sensor_lines:
            return (self._sensor_lines.pop(0) + "\r\n").encode("ascii")
        return b""

    def close(self):
        self.closed = True


def sensors_line(values):
    return "sensors " + " ".join(str(value) for value in values)


def test_a_file_reads_back_past_its_comments_and_a_half_written_row(tmp_path):
    from datetime import datetime

    path = tmp_path / "run.csv"
    lines = recording.header_lines(datetime(2026, 12, 3, 10, 0, 0), "COM7", "teensy_check firmware=6")
    lines += [recording.row(0.0, counts(16)), recording.row(0.011, counts(240)), "0.02,16,5"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    seconds, read = recording.read(path)

    assert seconds == [0.0, 0.011]
    assert read["female1"] == [16, 240]
    assert read["male2 D"] == [500, 500]


def test_a_sensor_that_never_moved_is_called_flat():
    assert "flat the whole run" in recording.summary([16] * 100)
    moved = recording.summary([16, 16, 300, 16])
    assert "count 16 to 300" in moved and "2 changes" in moved
    assert "flat" not in moved
    assert recording.summary([]) == "no reads"


def test_the_download_address_is_quoted_and_under_test_results():
    path = recording.RESULTS_FOLDER / "2026_12_03_10h_00min_00s.csv"
    assert recording.download_url(path) == (
        "/download/test-results/light%20sensor%20recording/2026_12_03_10h_00min_00s.csv"
    )


def test_only_a_csv_under_test_results_is_found(tmp_path):
    folder = tmp_path / "light sensor recording"
    folder.mkdir()
    (folder / "run.csv").write_text("seconds\n", encoding="utf-8")
    (folder / "notes.txt").write_text("x", encoding="utf-8")
    (tmp_path.parent / "outside.csv").write_text("x", encoding="utf-8")

    assert test_results.find(("light sensor recording", "run.csv"), tmp_path) is not None
    assert test_results.find(("light sensor recording", "notes.txt"), tmp_path) is None
    assert test_results.find(("light sensor recording", "missing.csv"), tmp_path) is None
    assert test_results.find(("..", "outside.csv"), tmp_path) is None
    assert test_results.find((), tmp_path) is None


def recorder_with(monkeypatch, tmp_path, lead):
    node, _ = built_node(monkeypatch)
    monkeypatch.setattr(recording, "TEST_RESULTS", tmp_path)
    monkeypatch.setattr(recording, "RESULTS_FOLDER", tmp_path / recording.FOLDER_NAME)
    monkeypatch.setattr(node, "recording_refusal", lambda asker=None: None)
    monkeypatch.setattr(node, "_open", lambda: lead)
    recorder = node["record the light sensors"]
    recorder._recordings._folder = tmp_path / recording.FOLDER_NAME
    return node, recorder


def test_a_run_writes_every_read_and_the_page_reads_it_back(tmp_path, monkeypatch):
    lead = FakeLead([sensors_line(counts(16)), "garbled", sensors_line(counts(250))])
    node, recorder = recorder_with(monkeypatch, tmp_path, lead)

    recorder.setup()
    for _ in range(3):
        recorder.loop()
    recorder.setdown()

    assert lead.closed
    files = list((tmp_path / recording.FOLDER_NAME).glob("*.csv"))
    assert len(files) == 1
    seconds, read = recording.read(files[0])
    assert read["female1"] == [16, 250]
    assert dict(recorder.readings())["light sensor female1"] == "count 250 now, 16 to 250 this run"

    page = recorder._snapshot_if_opened(())
    assert recording.download_url(files[0]) in page["file"]["html"]

    run = recorder._recordings.snapshot_children[files[0].stem]
    states = run._snapshot_if_opened(())
    assert "count 16 to 250" in states["light sensor female1"]["value"]
    assert "flat the whole run" in states["light sensor female2"]["value"]
    assert "download" in states["download"]["html"]
    assert "graph female1" in run.snapshot_children
    for group in ("females", "male1", "male2"):
        assert f"graph of {group}" in run.snapshot_children
        assert "<svg" in states[f"picture of {group}"]["image"]

    # The recorder's own page draws the run it has just made.
    page = recorder._snapshot_if_opened(())
    assert "<svg" in page[f"last run {files[0].stem}, females"]["image"]


def test_after_a_restart_the_newest_file_is_the_last_run(tmp_path, monkeypatch):
    """The laptop restarts itself on every pull, and the recorder forgets
    which run it made: the newest file on disk stands in."""
    folder = tmp_path / recording.FOLDER_NAME
    folder.mkdir()
    for name, first in (("2026_12_03_09h_00min_00s", 16), ("2026_12_03_10h_00min_00s", 300)):
        lines = [",".join(recording.COLUMNS)] + [
            recording.row(i * 0.01, counts(first + i)) for i in range(5)
        ]
        (folder / f"{name}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    node, recorder = recorder_with(monkeypatch, tmp_path, FakeLead([]))

    labels = [label for label, _ in recorder.last_run_pictures()]

    assert labels[0] == "last run 2026_12_03_10h_00min_00s, females"
    assert [label for label, _ in node.pictures(("start recording the light sensors",))] == labels
    # Another step carrying the Teensy gets none.
    assert node.pictures(("read the light sensors",)) == []


def test_a_board_that_is_not_teensy_check_is_refused_and_nothing_is_written(tmp_path, monkeypatch):
    lead = FakeLead([])
    lead.readline = lambda: b""
    node, recorder = recorder_with(monkeypatch, tmp_path, lead)

    recorder.setup()
    recorder.setdown()

    assert dict(recorder.readings())["last run"].startswith("refused")
    assert not (tmp_path / recording.FOLDER_NAME).exists()


def test_the_run_stops_by_itself_after_its_duration(tmp_path, monkeypatch):
    lead = FakeLead([sensors_line(counts(16))])
    node, recorder = recorder_with(monkeypatch, tmp_path, lead)
    recorder.setup()
    recorder._started -= recording.DURATION

    recorder.loop()
    recorder.setdown()

    assert dict(recorder.readings())["last run"] == f"recorded {recording.DURATION:.0f} s"


def test_the_teensys_other_presses_wait_while_it_records(monkeypatch):
    node, _ = built_node(monkeypatch)
    recorder = node["record the light sensors"]
    recorder._thread = SimpleNamespace(is_alive=lambda: True)

    with pytest.raises(Refused, match="'record the light sensors' is running"):
        node.ask_the_board()
    assert "record the light sensors" in node.snapshot_children
    # A guide is offered only the way out.
    assert node.offered_presses() == ("stop recording the light sensors",)


def test_a_guide_starts_and_stops_the_recorder(monkeypatch):
    node, _ = built_node(monkeypatch)
    recorder = node["record the light sensors"]
    pressed = []
    monkeypatch.setattr(recorder, "start_command", lambda request=None: pressed.append("start"))
    monkeypatch.setattr(recorder, "stop", lambda: pressed.append("stop"))

    assert "start recording the light sensors" in node.offered_presses()
    node.press("start recording the light sensors")
    node.press("stop recording the light sensors")

    assert pressed == ["start", "stop"]


def test_a_finished_run_shows_on_the_teensys_readings(tmp_path, monkeypatch):
    lead = FakeLead([sensors_line(counts(16))])
    node, recorder = recorder_with(monkeypatch, tmp_path, lead)
    recorder.setup()
    recorder.loop()
    recorder.setdown()

    readings = dict(node.readings())
    assert readings["recording: last run"].startswith("stopped after")
    assert readings["recording: file"].endswith(".csv, under 'recordings'")
    assert readings["recording: light sensor female1"].startswith("count 16 now")
