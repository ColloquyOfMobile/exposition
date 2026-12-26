# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/frequency_sweep.py

"""Step a male's voice through the band the microphones hear, and draw
what female2's microphone hears of each pitch: his speaker's frequency
response, as far as the room, her microphone and its AGC let it show.

Made 2026-12-18, after 'hear each male on female2's microphone': the two
males have different speakers (a big open one and a small enclosed one),
and no filters are fitted yet, so what each speaker can say, and where, is
the question before any pitch is fixed for good.

**The sweep.** `SWEEP_HZ`: the third-octave centres from 100 Hz to 8 kHz,
rounded to the captures' 10 Hz bins (125 -> 130, 315 -> 320), with
female3's 6250 Hz in place of 6300 so all five voices' pitches are on it
(160, 400, 1000, 2500, 6250). 100 Hz is the bottom of the MAX9814's band
and 8 kHz is under the captures' 10 kHz Nyquist. For each pitch, lowest
first: `t <n> <hz>` (teensy_check 13) sounds it on the male's slot,
`ON_SETTLE` later `ON_CAPTURES` captures of female2's microphone (`m 2`)
are measured at that pitch, then `t 0`, `OFF_SETTLE`, and `OFF_CAPTURES`
more with him silent: the room's own level at that pitch. About 1.5 s a
pitch, half a minute a sweep.

What comes out of a slot with no voice card is the Teensy's square
through the jumper (pins 1-3), and the level is the Goertzel at the
fundamental, so the square's odd harmonics do not count against it. The
MAX9814's AGC turns its gain down for a loud pitch: the curve is
flattened at the top, not shaped by it - a pitch that reads low is low.

**The files stay local** (`local/test results/frequency sweep/`):
`<date> <male> to female2.csv`, one row per capture with its pitch, the
pitches as `# mark` lines. `add the last sweep ... to git` puts it on
`test-results` (`tests/results_branch.py`). The raw reads are not kept: a
sweep is a curve, and each capture is measured where it is taken.

**The graph**: the median level with the tone and in silence at each
pitch, in dB re 1 mV, x the log of the pitch, each voice's pitch marked.

**Two sets of pitches** (`PITCH_SETS`), each a sweep of its own per male
with its own presses and files: `THIRD_OCTAVES` above, and `FIVE_PITCHES`
(510, 880, 1590, 2860, 5340 Hz, the user's list for the sol2 step after
the first sweep, 2026-12-18), whose runs sit in a `five pitches` folder
under the first's so neither lists the other's.
"""
import math
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import NamedTuple

import serial

from colloquy.base import Base
from colloquy.base_thread import BaseThread
from colloquy.drivers.audio import BODIES, VOICES
from colloquy.refusal import Reason, Refused, Step
from colloquy.ui import leaves
from colloquy.ui.graph_view import GraphView, log_hz_label

from ..test_goertzel_ear import goertzel
from . import sketch
from .microphone_recording import (
    CAPTURE_TIMEOUT, MISSES_ALLOWED, TEST_RESULTS, clipped, level_mv, mean_volts, rms_mv,
)
from .sensor_recording import download_link, file_name

FOLDER_NAME = "frequency sweep"
RESULTS_FOLDER = TEST_RESULTS / FOLDER_NAME
# Third-octave centres, 100 Hz to 8 kHz, on 10 Hz bins; 6250 (female3)
# for 6300.
SWEEP_HZ = (
    100, 130, 160, 200, 250, 320, 400, 500, 630, 800, 1000,
    1250, 1600, 2000, 2500, 3150, 4000, 5000, 6250, 8000,
)


class Pitches(NamedTuple):
    """One set of pitches a male is swept through."""
    # Before "sweep" in every press and label: "" or "five-pitch ".
    prefix: str
    hz: tuple
    # Under RESULTS_FOLDER (and FOLDER_NAME on git); "" for the folder
    # itself.
    folder: str


THIRD_OCTAVES = Pitches("", SWEEP_HZ, "")
FIVE_PITCHES = Pitches("five-pitch ", (510, 880, 1590, 2860, 5340), "five pitches")
PITCH_SETS = (THIRD_OCTAVES, FIVE_PITCHES)
# A pitch's first captures wait this long: the speaker starts, the
# MAX9814's gain control settles.
ON_SETTLE = 0.3
ON_CAPTURES = 3
# Silence right after a tone is not silence: the room rings.
OFF_SETTLE = 0.5
OFF_CAPTURES = 2
# The microphone heard, and who is swept in front of it.
FEMALE = "female2"
SWEEP_MALES = ("male1", "male2")

COLUMNS = ("seconds", "hz", "tone", "level mV", "rms mV", "mean V", "clipped")


# --- pure ---------------------------------------------------------------------

def what(male):
    return f"{male}'s speaker on {FEMALE}'s microphone"


def guide_links(male, pitches=THIRD_OCTAVES):
    """A sweep's presses as a guide's step names them: start, stop, add."""
    sweep = f"{pitches.prefix}sweep"
    return (
        f"start the {sweep} of {what(male)}",
        f"stop the {sweep} of {what(male)}",
        f"add the last {sweep} of {what(male)} to git",
    )


def folder_of(pitches):
    """Where a set's runs are kept on this machine."""
    return RESULTS_FOLDER / pitches.folder if pitches.folder else RESULTS_FOLDER


def git_folder_of(pitches):
    return f"{FOLDER_NAME}/{pitches.folder}" if pitches.folder else FOLDER_NAME


def run_suffix(male):
    return f" {male} to {FEMALE}"


def run_file_name(at, male):
    return file_name(at)[:-4] + run_suffix(male) + ".csv"


def male_of(stem):
    """The male a run's name says was swept, or None."""
    words = stem.split(" ")
    if len(words) >= 3 and words[-2] == "to" and words[-3] in SWEEP_MALES:
        return words[-3]
    return None


def header_lines(started, male, port, status_line, hz=SWEEP_HZ):
    return [
        f"# frequency sweep, {male}'s speaker on {FEMALE}'s microphone, "
        f"started {started:%Y-%m-%d %H:%M:%S}",
        f"# {len(hz)} pitches {', '.join(map(str, hz))} Hz; each {ON_CAPTURES} captures "
        f"with the tone, {OFF_CAPTURES} without; {FEMALE}'s microphone raw (no analyser, no filter)",
        f"# port {port}, board said: {status_line}",
        "# level mV: amplitude at the row's pitch at the Teensy pin; rms mV: the whole capture",
        ",".join(COLUMNS),
    ]


def row(seconds, hz, state, level, rms, mean, clips):
    return f"{seconds:.3f},{hz},{state},{level:.3f},{rms:.3f},{mean:.4f},{clips}"


def mark_line(seconds, label):
    return f"# mark,{seconds:.3f},{label}"


def read(path):
    """A file -> [(hz, tone, level mV, mean V, clipped)]. Bad lines are
    skipped."""
    found = []
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("seconds"):
                continue
            cells = line.split(",")
            if len(cells) != len(COLUMNS):
                continue
            try:
                found.append((int(cells[1]), cells[2], float(cells[3]), float(cells[5]), int(cells[6])))
            except ValueError:
                continue
    return found


def response(rows):
    """[(hz, median level with the tone, median in silence)], lowest pitch
    first; a pitch missing either half is left out."""
    on, off = {}, {}
    for hz, tone, level, _mean, _clips in rows:
        (on if tone == "on" else off).setdefault(hz, []).append(level)
    return [(hz, median(on[hz]), median(off[hz])) for hz in sorted(on) if hz in off]


def is_heard(loud, quiet):
    return loud / max(quiet, 1e-6) >= goertzel.HEARD_RATIO


def verdict(rows, male=None):
    """The sweep in one sentence: where it is loudest, which pitches are
    heard (`goertzel.HEARD_RATIO` times their own silence), and his own."""
    points = response(rows)
    if not points:
        return "no pitch has captures with the tone and without - nothing to compare"
    heard = [hz for hz, loud, quiet in points if is_heard(loud, quiet)]
    best_hz, best, _ = max(points, key=lambda point: point[1])
    text = f"loudest at {best_hz} Hz ({best:.1f} mV); "
    if heard:
        text += f"{len(heard)} of {len(points)} pitches heard, {heard[0]} to {heard[-1]} Hz"
        missing = [hz for hz, _, _ in points if heard[0] <= hz <= heard[-1] and hz not in heard]
        if missing:
            text += f" (not {', '.join(map(str, missing))})"
    else:
        text += f"NOT one of {len(points)} pitches heard"
    own = VOICES.get(male, {}).get("hz") if male else None
    for hz, loud, quiet in points:
        if hz == own:
            text += (
                f". His own {own} Hz: {loud:.1f} mV, "
                f"{'heard' if is_heard(loud, quiet) else 'NOT heard'} ({loud / max(quiet, 1e-6):.0f}x)"
            )
    clips = sum(1 for *_, c in rows if c)
    if clips:
        text += f". {clips} captures touched a rail (clipped)"
    return text


def decibels(mv):
    """mV -> dB re 1 mV, floored so a dead-quiet capture stays on the
    picture."""
    return 20 * math.log10(max(mv, 1e-3))


def graph(owner, rows, title):
    """The response as a graph, or None for fewer than two pitches."""
    points = response(rows)
    if len(points) < 2:
        return None
    return GraphView(
        owner=owner,
        series=[
            ("with the tone (dB re 1 mV)", [(math.log10(hz), decibels(loud)) for hz, loud, _ in points]),
            ("silence (dB re 1 mV)", [(math.log10(hz), decibels(quiet)) for hz, _, quiet in points]),
        ],
        marks=[(math.log10(VOICES[body]["hz"]), body) for body in BODIES],
        name=f"graph of {title}",
        x_label=log_hz_label,
    )


# --- the run -----------------------------------------------------------------

class FrequencySweep(BaseThread):
    """`start`: every pitch of one set (`Pitches`) on one male's slot,
    heard on female2's microphone; `add the last sweep to git` keeps it."""

    scenario_names = ("frequency-sweep",)

    def __init__(self, owner, male, results_branch, pitches=THIRD_OCTAVES):
        super().__init__(owner=owner)
        self._male = male
        self._pitches = pitches
        self._voice_number = BODIES.index(male) + 1
        self._number = BODIES.index(FEMALE) + 1
        self._branch = results_branch
        self._runs = SweepRuns(owner=self, male=male, pitches=pitches)
        self[self._runs.name] = self._runs
        self[self.add_link] = self.add_the_last_sweep_to_git
        # How a pause is waited out; a test swaps in its own clock.
        self._wait = self._stop_event.wait
        self._handler = None
        self._file = None
        self._path = None
        self._started = None
        self._index = 0
        self._misses = 0
        self._latest = None        # (hz, state, level)
        self._outcome = None

    @property
    def male(self):
        return self._male

    @property
    def pitches(self):
        return self._pitches

    @property
    def what(self):
        return what(self._male)

    @property
    def label(self):
        """How `test teensy`'s readings name this sweep."""
        return f"{self._pitches.prefix}sweep of {self.what}"

    @property
    def name(self):
        return f"{self._pitches.prefix}sweep {self.what}"

    @property
    def start_link(self):
        return guide_links(self._male, self._pitches)[0]

    @property
    def stop_link(self):
        return guide_links(self._male, self._pitches)[1]

    @property
    def guide_add_link(self):
        return guide_links(self._male, self._pitches)[2]

    @property
    def add_link(self):
        return "add the last sweep to git"

    @property
    def teensy(self):
        return self.owner

    @property
    def has_run(self):
        return self._outcome is not None

    def start_command(self, request=None):
        reason = self.teensy.recording_refusal(asker=self)
        if reason is not None:
            raise Refused(reason)
        return super().start_command()

    def _clock(self):
        return datetime.now().timestamp()

    def _elapsed(self):
        return self._clock() - self._started

    def setup(self):
        self._handler = self._file = self._path = None
        self._started = None
        self._index = self._misses = 0
        self._latest = None
        self._outcome = None
        refusal = self.teensy.recording_refusal(asker=self)
        if refusal is not None:
            self._finish(f"refused: {refusal}")
            return
        try:
            self._handler = self.teensy._open()
            self._handler.timeout = CAPTURE_TIMEOUT
            status_line = self.teensy._ask(self._handler, "?")
        except serial.SerialException as error:
            self._finish(f"could not open the lead - {error}")
            return
        status = sketch.parse_status(status_line)
        version = None if status is None else sketch.number(status, "firmware")
        if version is None or version < sketch.FIRST_VERSION_WITH_ANY_PITCH:
            self._finish(
                f"refused: the board said {status_line!r}, not teensy_check "
                f"{sketch.FIRST_VERSION_WITH_ANY_PITCH} or later - press 'flash firmware'"
            )
            return
        started = datetime.now()
        folder = folder_of(self._pitches)
        folder.mkdir(parents=True, exist_ok=True)
        self._path = folder / run_file_name(started, self._male)
        self._file = self._path.open("w", encoding="utf-8", newline="\n")
        for line in header_lines(started, self._male, self.teensy.com_port.chosen, status_line, self._pitches.hz):
            self._file.write(line + "\n")
        self._started = self._clock()

    def _finish(self, outcome):
        self._outcome = outcome
        self.stop()

    def loop(self):
        """One pitch per call, so a stop is never more than one away."""
        if self._file is None:
            self.stop()
            return
        hz_list = self._pitches.hz
        if self._index >= len(hz_list):
            self._finish(f"swept {len(hz_list)} pitches in {self._elapsed():.0f} s")
            return
        hz = hz_list[self._index]
        try:
            said = self.teensy._ask(self._handler, f"t {self._voice_number} {hz}")
            if not said.startswith(f"tone {self._voice_number} {hz}"):
                self._file.write(mark_line(self._elapsed(), f"{hz} Hz refused") + "\n")
                self._finish(
                    f"the board did not take 't {self._voice_number} {hz}' - it said {said[:80]!r}; "
                    f"teensy_check {sketch.FIRST_VERSION_WITH_ANY_PITCH} or later takes it"
                )
                return
            self._file.write(mark_line(self._elapsed(), f"{hz} Hz") + "\n")
            if self._wait(ON_SETTLE) or not self._captures(hz, "on", ON_CAPTURES):
                return
            self.teensy._ask(self._handler, "t 0")
            if self._wait(OFF_SETTLE) or not self._captures(hz, "off", OFF_CAPTURES):
                return
        except serial.SerialException as error:
            self._finish(f"the lead failed after {self._elapsed():.0f} s - {error}")
            return
        self._index += 1
        self._file.flush()

    def _captures(self, hz, state, count):
        """`count` captures measured at `hz`; False once the board has
        stopped answering (the run is then finished)."""
        taken = 0
        while taken < count:
            start = self._elapsed()
            said = self.teensy._ask(self._handler, f"m {self._number}")
            end = self._elapsed()
            capture = sketch.parse_capture(said, self._number)
            if capture is None:
                self._misses += 1
                if self._misses > MISSES_ALLOWED:
                    self._finish(f"the board stopped answering 'm {self._number}' - it said {said[:80]!r}")
                    return False
                continue
            self._misses = 0
            level = level_mv(capture.samples, hz, capture.sample_rate)
            self._file.write(row(
                (start + end) / 2, hz, state, level, rms_mv(capture.samples),
                mean_volts(capture.samples), clipped(capture.samples),
            ) + "\n")
            self._latest = (hz, state, level)
            taken += 1
        return True

    def setdown(self):
        try:
            if self._handler is not None and self._file is not None:
                self.teensy._ask(self._handler, "t 0")
        except serial.SerialException:
            pass
        if self._file is not None:
            self._file.close()
        if self._handler is not None:
            self._handler.close()
        self._handler = None
        if self._outcome is None and self._path is not None:
            self._outcome = f"stopped after {self._index} of {len(self._pitches.hz)} pitches"

    # --- keeping a run ---------------------------------------------------

    def last_run(self):
        """The run this page last made, else the newest on disk. None
        while sweeping (the file grows)."""
        if self.is_started:
            return None
        runs = self._runs.snapshot_children
        if self._path is not None and self._path.stem in runs:
            return runs[self._path.stem]
        return next(iter(runs.values()), None)

    def seconds(self):
        """About how long a sweep takes: each pitch's settles, and its
        captures at about 0.15 s each."""
        return len(self._pitches.hz) * (ON_SETTLE + OFF_SETTLE + 0.15 * (ON_CAPTURES + OFF_CAPTURES))

    def add_the_last_sweep_to_git(self, request=None):
        if self.is_started:
            raise Refused(Reason(
                "still sweeping - wait for the sweep to end",
                (Step(f"It stops by itself after the last pitch, in about {self.seconds():.0f} s."),),
            ))
        run = self.last_run()
        if run is None:
            raise Refused(Reason(
                f"no sweep of {self.what} on this machine yet",
                (Step("Press 'start' first."),),
            ))
        return self._branch.add(run.files_for_git(), f"{git_folder_of(self._pitches)} {run.name}")

    # --- the page --------------------------------------------------------

    @property
    def snapshot_children(self):
        children = {self._runs.name: self._runs}
        if not self.is_started:
            children[self.add_link] = self[self.add_link]
        return self._with_scenarios(children)

    def readings(self):
        found = [
            ("board", f"the Teensy on {self.teensy.com_port.chosen or 'no port chosen'}"),
            ("what it does", (
                f"{len(self._pitches.hz)} pitches ({', '.join(map(str, self._pitches.hz))} Hz) on {self._male}'s "
                f"slot, each heard {ON_CAPTURES} times on {FEMALE}'s microphone with the tone and "
                f"{OFF_CAPTURES} without"
            )),
        ]
        if self.is_started and self._started is not None:
            found.append(("sweeping", f"pitch {self._index + 1} of {len(self._pitches.hz)}, {self._elapsed():.0f} s"))
            if self._latest is not None:
                hz, state, level = self._latest
                found.append(("now", f"{hz} Hz, tone {state}: {level:.1f} mV"))
        elif self._outcome is not None:
            found.append(("last sweep", self._outcome))
        run = self.last_run()
        if run is not None:
            found.append(("verdict", f"{run.name}: {run.verdict()}"))
        if self._branch.report:
            found.append(("git", self._branch.report))
        return found

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            leaf(label, text)
        run = self.last_run()
        picture = None if run is None else run.picture(f"last sweep {run.name}")
        if picture is not None:
            states["last sweep"] = leaves.image(path, "last sweep", picture)
        return states


class SweepRuns(Base):
    """Every sweep of one male, newest first, rescanned on every request."""

    def __init__(self, owner, male, pitches=THIRD_OCTAVES):
        super().__init__(owner=owner)
        self._male = male
        self._pitches = pitches
        self._children = {}

    @property
    def name(self):
        return "sweeps"

    @property
    def snapshot_children(self):
        folder = folder_of(self._pitches)
        if not folder.is_dir():
            return {}
        found = {}
        for csv_path in sorted(folder.glob(f"*{run_suffix(self._male)}.csv"), reverse=True):
            key = csv_path.stem
            if male_of(key) != self._male:
                continue
            found[key] = self._children.get(key) or SweepRun(owner=self, csv_path=csv_path, pitches=self._pitches)
        self._children = found
        return dict(found)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for key, run in self.snapshot_children.items():
            states[f"download {key}"] = leaves.html(path, f"download {key}", download_link(run.csv_path))
        return states


class SweepRun(Base):
    """One sweep: its verdict, its graph, its download."""

    def __init__(self, owner, csv_path, pitches=THIRD_OCTAVES):
        super().__init__(owner=owner)
        self._csv_path = Path(csv_path)
        self._pitches = pitches
        self._read_size = None
        self._rows = []
        self._graph = None

    @property
    def name(self):
        return self._csv_path.stem

    @property
    def csv_path(self):
        return self._csv_path

    @property
    def male(self):
        return male_of(self.name)

    def _load(self):
        try:
            size = self._csv_path.stat().st_size
        except OSError:
            return
        if size == self._read_size:
            return
        try:
            self._rows = read(self._csv_path)
        except (OSError, UnicodeDecodeError):
            self._rows = []
        self._read_size = size
        self._graph = graph(self, self._rows, f"the response of {what(self.male)}")

    def rows(self):
        self._load()
        return self._rows

    def verdict(self):
        self._load()
        if not self._rows:
            return "nothing readable in this file"
        return verdict(self._rows, self.male)

    def picture(self, title):
        """The response drawn under `title`, as an SVG, or None. Never
        raises."""
        try:
            drawn = graph(self, self.rows(), title)
            return None if drawn is None else drawn.svg()
        except Exception:  # noqa: BLE001 - a render must not raise
            return None

    def files_for_git(self):
        return {f"{git_folder_of(self._pitches)}/{self._csv_path.name}": self._csv_path.read_text(encoding="utf-8")}

    @property
    def snapshot_children(self):
        self._load()
        return {} if self._graph is None else {self._graph.name: self._graph}

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        states["download"] = leaves.html(path, "download", download_link(self._csv_path))
        leaf("verdict", self.verdict())
        picture = self.picture(f"the response of {what(self.male)}")
        if picture is not None:
            states["picture"] = leaves.image(path, "picture", picture)
        return states
