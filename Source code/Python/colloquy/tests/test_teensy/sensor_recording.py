# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/sensor_recording.py

"""Record the eleven light sensors for a few minutes, through the Teensy.

Made for the sensors found stuck at count 16 (female1 and female2,
`check female2`, 2026-11-30): is a stuck sensor stuck, or does it move a
little when a light is flashed in front of it? One `s` reading is a
snapshot; this is a film. Press `start`, flash a light in front of the
body's sensor now and then, and the run stops by itself after
`DURATION` seconds (`stop` ends it sooner, and keeps what was read).

**Through `teensy_check`**, the sketch the rack runs before firmware 5:
the recorder asks `s` over and over, about 90 times a second (the loop
sleeps 10 ms between reads). Every sensor goes into every row, not just
the body being worked on, so a run also says what the others did meanwhile.

**The file** is `local/test results/light sensor recording/<date>.csv`:
lines starting with `#` say when, which port and which sketch; then a
header `seconds,female1,...,male2 D` and one row per read, raw 10-bit
counts of the Teensy's 3.3 V at the pin (`sketch.sensor_volts` turns a
count back into the sensor's own output, through the 100 K / 150 K
divider). `pandas.read_csv(path, comment="#")` reads it. Every recording
is listed under `recordings`, each with its download link, its summary
and a graph per sensor.
"""
from datetime import datetime
from pathlib import Path
from time import monotonic
from urllib.parse import quote

import serial

from colloquy.base import Base
from colloquy.base_thread import BaseThread
from colloquy.refusal import Refused
from colloquy.ui import leaves
from colloquy.ui.graph_view import Columns, GraphView

from . import sketch

# Where every run is written, relative to the repo root (main.py's cwd).
TEST_RESULTS = Path("local/test results")
FOLDER_NAME = "light sensor recording"
RESULTS_FOLDER = TEST_RESULTS / FOLDER_NAME
# How long a run records unless stopped. "2-3 minutes, flashing a light."
DURATION = 180.0
# Rows written between flushes, so a crash loses under a second.
FLUSH_EVERY = 50
# Reads in a row that may fail before the run gives up on the board.
MISSES_ALLOWED = 20
# `s` exists from teensy_check 3.
FIRST_VERSION_WITH_SENSORS = 3
# Spread, in counts, under which a whole run is called flat.
FLAT_COUNTS = 2

COLUMNS = ("seconds",) + sketch.SENSOR_NAMES

# The pictures drawn on a run's page, a body's sensors per picture: no
# more lines than `graph_view.SERIES_COLOURS` has colours, and a stuck
# female set beside the other two.
GROUPS = (
    ("females", sketch.SENSOR_NAMES[:3]),
    ("male1", sketch.SENSOR_NAMES[3:7]),
    ("male2", sketch.SENSOR_NAMES[7:11]),
)


def file_name(at):
    """A run's file name, from when it started. Sorts by date."""
    return at.strftime("%Y_%m_%d_%Hh_%Mmin_%Ss") + ".csv"


def download_url(path):
    """Where the page links a recorded file, under `/download/`."""
    relative = Path(path).relative_to(TEST_RESULTS)
    return "/download/test-results/" + "/".join(quote(part) for part in relative.parts)


def header_lines(started, port, status_line):
    return [
        f"# light sensor recording, started {started:%Y-%m-%d %H:%M:%S}",
        f"# port {port}, board said: {status_line}",
        "# counts are 10-bit of 3.3 V at the Teensy pin, after the 100 K / 150 K divider",
        ",".join(COLUMNS),
    ]


def row(seconds, counts):
    return f"{seconds:.3f}," + ",".join(str(count) for count in counts)


def read(path):
    """A recorded file -> (seconds, {sensor name: counts}). Bad lines -
    a half-written last row, a comment - are skipped, never raised on."""
    seconds = []
    counts = {name: [] for name in sketch.SENSOR_NAMES}
    names = None
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            cells = line.split(",")
            if names is None:
                if cells[0] == "seconds":
                    names = cells[1:]
                continue
            if len(cells) != len(names) + 1:
                continue
            try:
                moment = float(cells[0])
                values = [int(cell) for cell in cells[1:]]
            except ValueError:
                continue
            seconds.append(moment)
            for name, value in zip(names, values):
                if name in counts:
                    counts[name].append(value)
    return seconds, counts


def summary(values):
    """One sensor over a run, in words."""
    if not values:
        return "no reads"
    low, high = min(values), max(values)
    changes = sum(1 for before, after in zip(values, values[1:]) if before != after)
    mean = sum(values) / len(values)
    text = (
        f"count {low} to {high} (mean {mean:.1f}; "
        f"{sketch.sensor_volts(low):.2f} to {sketch.sensor_volts(high):.2f} V), "
        f"{changes} changes"
    )
    if high - low <= FLAT_COUNTS:
        text += " - flat the whole run: stuck, or no light reached it"
    return text


def rate(seconds):
    """Reads per second over a run."""
    if len(seconds) < 2 or seconds[-1] <= seconds[0]:
        return None
    return (len(seconds) - 1) / (seconds[-1] - seconds[0])


def download_link(path):
    return f'<a href="{download_url(path)}" download>download {Path(path).name}</a>'


class SensorRecording(BaseThread):
    """`start`: record the eleven light sensors for DURATION seconds."""

    scenario_names = ("light-sensor-recording",)

    def start_command(self, request=None):
        """Refused on the page, before the thread: `setup` only ever kept
        its refusal as an outcome (colloquy/refusal.py)."""
        reason = self.teensy.recording_refusal(asker=self)
        if reason is not None:
            raise Refused(reason)
        return super().start_command()

    def __init__(self, owner):
        super().__init__(owner=owner)
        self._recordings = Recordings(owner=self, folder=RESULTS_FOLDER)
        self[self._recordings.name] = self._recordings
        self._handler = None
        self._file = None
        self._path = None
        self._started = None       # monotonic() at the first read
        self._rows = 0
        self._misses = 0
        self._latest = None        # the last counts read
        self._low = None           # per sensor, this run
        self._high = None
        self._outcome = None

    @property
    def name(self):
        return "record the light sensors"

    @property
    def teensy(self):
        return self.owner

    @property
    def has_run(self):
        """Whether a run, finished or refused, has anything to say."""
        return self._outcome is not None

    # --- the run ----------------------------------------------------------

    def setup(self):
        self._handler = self._file = self._path = None
        self._started = None
        self._rows = self._misses = 0
        self._latest = self._low = self._high = None
        self._outcome = None

        refusal = self.teensy.recording_refusal(asker=self)
        if refusal is not None:
            self._finish(f"refused: {refusal}")
            return
        try:
            self._handler = self.teensy._open()
            status_line = self.teensy._ask(self._handler, "?")
        except serial.SerialException as error:
            self._finish(f"could not open the lead - {error}")
            return
        status = sketch.parse_status(status_line)
        version = None if status is None else sketch.number(status, "firmware")
        if version is None or version < FIRST_VERSION_WITH_SENSORS:
            self._finish(
                f"refused: the board said {status_line!r}, not teensy_check "
                f"{FIRST_VERSION_WITH_SENSORS} or later - press 'flash firmware'"
            )
            return

        started = datetime.now()
        RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)
        self._path = RESULTS_FOLDER / file_name(started)
        self._file = self._path.open("w", encoding="utf-8", newline="\n")
        for line in header_lines(started, self.teensy.com_port.chosen, status_line):
            self._file.write(line + "\n")
        self._started = monotonic()

    def _finish(self, outcome):
        self._outcome = outcome
        self.stop()

    def loop(self):
        if self._file is None:
            self.stop()
            return
        elapsed = monotonic() - self._started
        if elapsed >= DURATION:
            self._finish(f"recorded {DURATION:.0f} s")
            return
        try:
            said = self.teensy._ask(self._handler, "s")
        except serial.SerialException as error:
            self._finish(f"the lead failed after {elapsed:.0f} s - {error}")
            return
        counts = sketch.parse_sensors(said)
        if counts is None:
            self._misses += 1
            if self._misses > MISSES_ALLOWED:
                self._finish(f"the board stopped answering 's' - it said {said!r}")
            return
        self._misses = 0
        self._file.write(row(elapsed, counts) + "\n")
        self._rows += 1
        if self._rows % FLUSH_EVERY == 0:
            self._file.flush()
        self._latest = counts
        if self._low is None:
            self._low, self._high = list(counts), list(counts)
        else:
            self._low = [min(a, b) for a, b in zip(self._low, counts)]
            self._high = [max(a, b) for a, b in zip(self._high, counts)]

    def setdown(self):
        if self._file is not None:
            self._file.close()
        if self._handler is not None:
            self._handler.close()
        self._handler = None
        if self._outcome is None and self._path is not None:
            elapsed = monotonic() - self._started if self._started else 0
            self._outcome = f"stopped after {elapsed:.0f} s"

    # --- the page ---------------------------------------------------------

    @property
    def snapshot_children(self):
        return self._with_scenarios({self._recordings.name: self._recordings})

    def readings(self):
        found = [
            ("board", f"the Teensy on {self.teensy.com_port.chosen or 'no port chosen'}"),
            ("length", f"{DURATION:.0f} s, or until 'stop'"),
        ]
        if self.is_started and self._started is not None:
            elapsed = monotonic() - self._started
            per_second = self._rows / elapsed if elapsed > 0 else 0
            found.append(
                ("recording", f"{elapsed:.0f} of {DURATION:.0f} s, {self._rows} reads "
                 f"({per_second:.0f} a second) - flash a light at the sensor now")
            )
        elif self._outcome is not None:
            found.append(("last run", self._outcome))
        if self._path is not None:
            found.append(("file", f"{self._path.name}, under 'recordings'"))
        if self._latest is not None:
            for index, name in enumerate(sketch.SENSOR_NAMES):
                found.append((
                    f"light sensor {name}",
                    f"count {self._latest[index]} now, "
                    f"{self._low[index]} to {self._high[index]} this run",
                ))
        return found

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            leaf(label, text)
        if self._path is not None and self._path.is_file():
            states["file"] = leaves.html(path, "file", download_link(self._path))
        for key, picture in self.last_run_pictures():
            states[key] = leaves.image(path, key, picture)
        return states

    def _last_run(self):
        """The run this page last made, else the newest file on disk (a
        restart - the laptop's automatic update - forgets which it made).
        None while recording: the file grows, and every redraw of the live
        page would read it all again."""
        if self.is_started:
            return None
        runs = self._recordings.snapshot_children
        if self._path is not None and self._path.stem in runs:
            return runs[self._path.stem]
        return next(iter(runs.values()), None)

    def last_run_pictures(self):
        """("last run <name>, <group>", svg) per body group."""
        run = self._last_run()
        if run is None:
            return []
        return [
            (f"last run {run.name}, {group}", picture)
            for group, picture in run.group_pictures()
        ]


class Recordings(Base):
    """Every recorded run, newest first. Rescanned on every request, so a
    run that has just ended, or one copied from the other computer, is
    there without a restart."""

    def __init__(self, owner, folder):
        super().__init__(owner=owner)
        self._folder = folder
        self._children = {}

    @property
    def name(self):
        return "recordings"

    @property
    def snapshot_children(self):
        if not self._folder.is_dir():
            return {}
        found = {}
        for csv_path in sorted(self._folder.glob("*.csv"), reverse=True):
            key = csv_path.stem
            found[key] = self._children.get(key) or Recording(owner=self, csv_path=csv_path)
        self._children = found
        return dict(found)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for key, recording in self.snapshot_children.items():
            states[f"download {key}"] = leaves.html(
                path, f"download {key}", download_link(recording.csv_path)
            )
        return states


class Recording(Base):
    """One recorded run: its download, each sensor summed up, a graph each.

    Read off the disk when first opened and kept, unless the file has
    grown since (a run still being written)."""

    def __init__(self, owner, csv_path):
        super().__init__(owner=owner)
        self._csv_path = csv_path
        self._read_size = None
        self._seconds = []
        self._counts = {}
        self._graphs = {}
        self._group_graphs = {}

    @property
    def name(self):
        return self._csv_path.stem

    @property
    def csv_path(self):
        return self._csv_path

    def _load(self):
        try:
            size = self._csv_path.stat().st_size
        except OSError:
            return
        if size == self._read_size:
            return
        try:
            self._seconds, self._counts = read(self._csv_path)
        except (OSError, UnicodeDecodeError):
            self._seconds, self._counts = [], {}
        self._read_size = size
        self._graphs = {}
        self._group_graphs = {}
        if len(self._seconds) < 2:
            return
        whole = {
            name: Columns(self._seconds, values)
            for name, values in self._counts.items()
            if len(values) == len(self._seconds)
        }
        for group, names in GROUPS:
            series = [(name, whole[name]) for name in names if name in whole]
            if series:
                self._group_graphs[group] = GraphView(
                    owner=self, series=series, name=f"graph of {group}"
                )
        for name, columns in whole.items():
            self._graphs[name] = GraphView(
                owner=self,
                series=[(f"{name} (count)", columns)],
                name=f"graph {name}",
            )

    def group_pictures(self):
        """(group, svg) per body group, read from the file now; a picture
        that fails to draw is left out, never raised (a render)."""
        self._load()
        pictures = []
        for group, graph in self._group_graphs.items():
            try:
                pictures.append((group, graph.svg()))
            except Exception:  # noqa: BLE001 - a render must not raise
                continue
        return pictures

    @property
    def snapshot_children(self):
        self._load()
        graphs = list(self._group_graphs.values()) + list(self._graphs.values())
        return {graph.name: graph for graph in graphs}

    def _snapshot_if_opened(self, path):
        self._load()
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        states["download"] = leaves.html(path, "download", download_link(self._csv_path))
        if not self._seconds:
            leaf("read", "nothing readable in this file")
            return states
        per_second = rate(self._seconds)
        leaf(
            "length",
            f"{self._seconds[-1]:.0f} s, {len(self._seconds)} reads"
            + (f" ({per_second:.0f} a second)" if per_second else ""),
        )
        for name, values in self._counts.items():
            leaf(f"light sensor {name}", summary(values))
        for group, picture in self.group_pictures():
            states[f"picture of {group}"] = leaves.image(path, f"picture of {group}", picture)
        return states
