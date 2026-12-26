# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/pattern_hearing.py

"""A male sings his patterns, female2's microphone hears them, and she
lights when she reads one: the piece's message carried by sound instead of
light, end to end, before firmware 5.

Made 2026-12-18, the sol2 step after the five-pitch sweeps: male1 was
heard on female2's microphone at all five pitches, so the next question is
whether a *pattern* gets through - the room's echo, the MAX9814's gain
control recovering after each note, the speaker's own ring - and is read.

**The male's half is the Teensy's** (teensy_check 14, `n <n> <hz>
<bits>`): his pattern from `Colloquy.light_patterns`, a 1 sung at
`PATTERN_HZ` and a 0 silent, on TJ's clock (`light_pattern_timing.py`:
200 ms bits, the 2 s burst, then silence to 4.35 s). Its own timer turns
the square on and off, so nothing the host does moves a bit's edge.

**Her half is this module.** Short captures of female2's microphone (`m 2
<LISTEN_SAMPLES>`, 25 ms each, several per bit), each measured at
`PATTERN_HZ` (Goertzel, `microphone_recording.level_mv`), called a 1 above
`bit_threshold_mv`, timestamped on this machine's clock - the decoder is
never told when a burst began. Then `pattern_matching.match`, the rule a
female reads light by (every offset in a bit, a majority per bit), but
each pattern only as sent and every bit right (`ROTATIONS`,
`MAX_MISMATCHES`). A read pattern lights female2 (`p 2`); a cycle that
reads nothing darkens her (`p 0`).

**Why not the light's rule as it is** (the first two runs, 2026-12-18
13:19 and 13:21, on `test-results`): a note rang on for about 0.3 s above
8x her silence (270, 80, 48, 13, 6 mV, one capture apart), so every 1
spread into the next 0, and the start of a burst after the silence read
as a rotated O 0.75 s in: 3 of 9 right, all O. A 1 is therefore a capture
above **half the loudest of the last cycle** (`LOUD_FRACTION`; never under
8x her silence), which cuts the ring on the first capture after a note,
and the silence framing a burst is trusted to place it: no rotation, no
bit wrong (P and O differ by two bits, so one allowed lets a window a bit
early read the wrong one). Replayed, both runs read 18 of 18 right and
nothing in silence, for any fraction from a quarter to two thirds.

**The run** (`PLAN`): one silent cycle to measure her silence at the pitch
(the floor of the threshold is `goertzel.HEARD_RATIO` times it), one more silent cycle
in which nothing may be read, then each of the male's three drives (`O`,
`P`, `O+P`) for `CYCLES_EACH` cycles. Every cycle is an episode with a
verdict: right, WRONG (another pattern read), MISSED, or FALSE (read in
silence). About 48 s.

**The files stay local** (`local/test results/sound patterns/`), `<date>
<male> to female2.csv`: one row per capture (its level and bit), cycle
starts and readings as `# mark` lines, each cycle's episode as a `#
episode` line. `add the last run ... to git` puts it on `test-results`.
"""
from datetime import datetime
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from typing import NamedTuple

import serial

from colloquy.base import Base
from colloquy.base_thread import BaseThread
from colloquy.drivers.audio import BODIES
from colloquy.light_pattern_timing import BIT_DURATION, BITS, CYCLE_DURATION
from colloquy.pattern_matching import match
from colloquy.refusal import Reason, Refused, Step
from colloquy.ui import leaves
from colloquy.ui.graph_view import GraphView

from ..test_goertzel_ear import goertzel
from . import sketch
from .frequency_sweep import decibels
from .microphone_recording import CAPTURE_TIMEOUT, MISSES_ALLOWED, TEST_RESULTS, clipped, level_mv, mean_volts
from .sensor_recording import download_link, file_name

FOLDER_NAME = "sound patterns"
RESULTS_FOLDER = TEST_RESULTS / FOLDER_NAME
FEMALE = "female2"
PATTERN_MALES = ("male1", "male2")
# Which pitch each male sings his pattern at: no voice is assigned a pitch
# yet. 880 Hz is one of the five (`frequency_sweep.FIVE_PITCHES`); male1
# was heard there at about 230 mV over 0.4-0.8 mV of silence (five-pitch
# sweep 2026_12_18_12h_30min_24s), clear of the mains' harmonics.
PATTERN_HZ = 880
# One capture: 25 ms at 20 kHz, 22 whole cycles of 880 Hz, so the pitch
# sits on its bin; about 6 captures a 200 ms bit, with the reply's time.
LISTEN_SAMPLES = 500
# A silence quieter than this, in mV at the pin, is not divided by: a floor
# near zero would make noise a 1.
MIN_FLOOR_MV = 0.2
# Each drive's pattern sung this many cycles.
CYCLES_EACH = 3
DRIVES = (("O",), ("P",), ("O", "P"))
# None: a silent cycle. The first measures her silence; the second must
# read nothing.
PLAN = (None, None, *(drive for drive in DRIVES for _ in range(CYCLES_EACH)))
# How much of the past the decoder is shown: one pattern and one bit, as
# `ReadPattern` keeps.
BUFFER_SECONDS = BIT_DURATION * (BITS + 1)
# A capture is a 1 above this fraction of the loudest capture of the last
# cycle (and never under the floor): a note rings on in the room, and the
# ring falls below half on the first capture after it (2026-12-18 runs).
LOUD_FRACTION = 0.5
# Each pattern only as sent, every bit right: the silence frames a burst.
ROTATIONS = False
MAX_MISMATCHES = 0

COLUMNS = ("seconds", "level mV", "bit", "mean V", "clipped", "threshold mV")
# The first two runs (2026-12-18) had no threshold column.
OLD_COLUMNS = 5

RIGHT = "right"
WRONG = "WRONG"
MISSED = "MISSED"
QUIET = "quiet"
FALSE = "FALSE"


# --- pure ---------------------------------------------------------------------

def patterns():
    """{male: {drive: bits}}: what a female compares against."""
    # Here, not at the top: the package imports its tests while it is
    # being built.
    from colloquy import Colloquy

    table = SimpleNamespace(light_patterns=Colloquy.light_patterns.fget(None))
    return Colloquy.readable_light_patterns.fget(table)


def drive_words(drive):
    """("O", "P") -> "O+P"; None -> "silence"."""
    return "silence" if drive is None else "+".join(drive)


def heard_words(found):
    """A `match` -> "male1 O+P", or "nothing"."""
    if found is None:
        return "nothing"
    male, drive = found
    return f"{male} {drive_words(drive)}"


def bits_of(male, drive):
    """The `n` command's bits for one male's drive: "1100000111"."""
    return "".join(str(bit) for bit in patterns()[male][drive])


def episode_verdict(male, sent, found):
    """One cycle: what was sung (a drive, or None) against what was read."""
    if sent is None:
        return QUIET if found is None else FALSE
    if found is None:
        return MISSED
    return RIGHT if found == (male, sent) else WRONG


def threshold_mv(silent_levels):
    """The floor of the threshold: `HEARD_RATIO` times her silence."""
    floor = median(silent_levels) if silent_levels else MIN_FLOOR_MV
    return goertzel.HEARD_RATIO * max(floor, MIN_FLOOR_MV)


def bit_threshold_mv(floor, recent_levels):
    """Above this a capture is a 1: `LOUD_FRACTION` of the loudest of
    `recent_levels` (the last cycle's, this capture's included), never
    under `floor`."""
    loudest = max(recent_levels, default=0.0)
    return max(floor, LOUD_FRACTION * loudest)


def guide_links(male):
    return (
        f"start sending {male}'s patterns to {FEMALE}",
        f"stop sending {male}'s patterns to {FEMALE}",
        f"add the last run of {male}'s patterns to git",
    )


def run_suffix(male):
    return f" {male} to {FEMALE}"


def run_file_name(at, male):
    return file_name(at)[:-4] + run_suffix(male) + ".csv"


def male_of(stem):
    words = stem.split(" ")
    if len(words) >= 3 and words[-2] == "to" and words[-3] in PATTERN_MALES:
        return words[-3]
    return None


def header_lines(started, male, port, status_line):
    return [
        f"# sound patterns, {male} sings to {FEMALE}'s microphone, started {started:%Y-%m-%d %H:%M:%S}",
        f"# {PATTERN_HZ} Hz; bits {BIT_DURATION:.3f} s, every {CYCLE_DURATION:.2f} s; "
        f"plan {' '.join(drive_words(drive).replace('silence', '-') for drive in PLAN)}",
        f"# captures of {LISTEN_SAMPLES} reads; a capture is a 1 above {LOUD_FRACTION:g} of the loudest "
        f"of the last cycle and {goertzel.HEARD_RATIO:g}x the first cycle's silence; patterns read "
        f"{'in any rotation' if ROTATIONS else 'as sent'} with {MAX_MISMATCHES} bits wrong",
        f"# port {port}, board said: {status_line}",
        ",".join(COLUMNS),
    ]


def row(seconds, level, bit, mean, clips, threshold):
    return f"{seconds:.3f},{level:.3f},{bit},{mean:.4f},{clips},{threshold:.3f}"


def mark_line(seconds, label):
    return f"# mark,{seconds:.3f},{label}"


def threshold_line(mv):
    return f"# threshold,{mv:.3f}"


def episode_line(cycle, sent, found, verdict):
    return f"# episode,{cycle},{drive_words(sent)},{heard_words(found)},{verdict}"


class Episode(NamedTuple):
    cycle: int
    sent: str      # "O+P", "silence"
    heard: str     # "male1 O+P", "nothing"
    verdict: str


class Run(NamedTuple):
    rows: list       # (seconds, level mV, bit, threshold mV or None)
    marks: list      # (seconds, label)
    episodes: list   # Episode
    threshold: float  # mV, or None before it was measured


def read(path):
    """A file -> `Run`. Bad lines are skipped."""
    rows, marks, episodes, threshold = [], [], [], None
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            cells = line.strip().split(",")
            try:
                if cells[0] == "# mark" and len(cells) == 3:
                    marks.append((float(cells[1]), cells[2]))
                elif cells[0] == "# threshold" and len(cells) == 2:
                    threshold = float(cells[1])
                elif cells[0] == "# episode" and len(cells) == 5:
                    episodes.append(Episode(int(cells[1]), cells[2], cells[3], cells[4]))
                elif len(cells) in (OLD_COLUMNS, len(COLUMNS)) and not cells[0].startswith(("#", "seconds")):
                    at = float(cells[5]) if len(cells) == len(COLUMNS) else None
                    rows.append((float(cells[0]), float(cells[1]), int(cells[2]), at))
            except ValueError:
                continue
    return Run(rows, marks, episodes, threshold)


def verdict(episodes):
    """The run in one sentence."""
    sung = [e for e in episodes if e.sent != "silence"]
    quiet = [e for e in episodes if e.sent == "silence"]
    if not episodes:
        return "no cycle ended - nothing to judge"
    count = {word: sum(1 for e in episodes if e.verdict == word) for word in (RIGHT, WRONG, MISSED, FALSE)}
    text = f"{count[RIGHT]} of {len(sung)} patterns read right"
    if count[WRONG]:
        text += f", {count[WRONG]} WRONG ({'; '.join(f'{e.sent} read as {e.heard}' for e in episodes if e.verdict == WRONG)})"
    if count[MISSED]:
        text += f", {count[MISSED]} MISSED ({', '.join(e.sent for e in episodes if e.verdict == MISSED)})"
    if count[FALSE]:
        text += f"; {count[FALSE]} FALSE (read in silence)"
    elif quiet:
        text += "; nothing read in silence"
    return text


def graph(owner, run, title):
    """Level at the pitch over the run, the threshold beside it, cycles and
    readings marked. None for fewer than two captures."""
    if len(run.rows) < 2:
        return None
    series = [(f"level at {PATTERN_HZ} Hz (dB re 1 mV)", [(s, decibels(level)) for s, level, _, _ in run.rows])]
    moving = [(s, decibels(at)) for s, _, _, at in run.rows if at is not None]
    if len(moving) >= 2:
        series.append(("threshold (dB re 1 mV)", moving))
    elif run.threshold is not None:
        ends = (run.rows[0][0], run.rows[-1][0])
        series.append(("threshold (dB re 1 mV)", [(s, decibels(run.threshold)) for s in ends]))
    return GraphView(owner=owner, series=series, marks=run.marks, name=f"graph of {title}")


class Ear:
    """Her hearing once her silence is known: each capture's level -> a
    bit, and the bits -> a pattern read. The run and `replay` both use it,
    so a saved run can be judged again by the rule as it is now."""

    def __init__(self, floor):
        self.floor = floor
        self._recent = []   # (seconds, level), the last cycle
        self._bits = []     # (seconds, bit), the last BUFFER_SECONDS

    def hear(self, seconds, level):
        """(bit, threshold) for one capture."""
        self._recent = [s for s in self._recent if s[0] >= seconds - CYCLE_DURATION] + [(seconds, level)]
        threshold = bit_threshold_mv(self.floor, [loud for _, loud in self._recent])
        bit = 1 if level > threshold else 0
        self._bits = [s for s in self._bits if s[0] >= seconds - BUFFER_SECONDS] + [(seconds, bit)]
        return bit, threshold

    def read(self):
        """The (male, drive) the last pattern's worth of bits holds, or
        None (also while fewer than a pattern's worth are heard)."""
        if self._bits[-1][0] - self._bits[0][0] < BIT_DURATION * BITS:
            return None
        return match(self._bits, patterns(), max_mismatches=MAX_MISMATCHES, rotations=ROTATIONS)


def replay(run, male):
    """A saved `Run` judged again by the `Ear` as it is now: its
    episodes, from its cycle marks and its levels. Nothing if the run has
    no threshold (it ended in its first cycle)."""
    starts = [(s, int(label.split()[1])) for s, label in run.marks if label.startswith("cycle ")]
    if run.threshold is None or len(starts) < 2:
        return []
    ear = Ear(run.threshold)
    episodes = []
    for index, (start, cycle) in enumerate(starts[1:], start=1):
        end = starts[index + 1][0] if index + 1 < len(starts) else float("inf")
        found = None
        for seconds, level, _, _ in run.rows:
            if start <= seconds < end:
                ear.hear(seconds, level)
                found = found or ear.read()
        if end == float("inf") and not any(e for e in run.episodes if e.cycle == cycle):
            break  # the run stopped in this cycle: not judged
        sent = PLAN[cycle - 1]
        episodes.append(Episode(cycle, drive_words(sent), heard_words(found), episode_verdict(male, sent, found)))
    return episodes


# --- the run -----------------------------------------------------------------

class PatternHearing(BaseThread):
    """`start`: `PLAN` sung on one male's slot, read on female2's
    microphone, female2 lit while she reads; `add the last run to git`
    keeps it."""

    scenario_names = ("female-hears-a-pattern",)

    def __init__(self, owner, male, results_branch):
        super().__init__(owner=owner)
        self._male = male
        self._voice_number = BODIES.index(male) + 1
        self._number = BODIES.index(FEMALE) + 1
        self._branch = results_branch
        self._runs = PatternRuns(owner=self, male=male)
        self[self._runs.name] = self._runs
        self[self.add_link] = self.add_the_last_run_to_git
        self._handler = None
        self._file = None
        self._path = None
        self._started = None
        self._outcome = None
        self._reset()

    def _reset(self):
        self._cycle = -1
        self._silent = []          # levels of the first cycle
        self._ear = None           # her hearing, once her silence is known
        self._threshold = None
        self._found = None         # what this cycle read
        self._lit = False
        self._misses = 0
        self._episodes = []
        self._latest = None        # (level, bit, threshold)

    @property
    def male(self):
        return self._male

    @property
    def what(self):
        return f"{self._male}'s patterns on {FEMALE}'s microphone"

    @property
    def label(self):
        return f"patterns of {self._male} to {FEMALE}"

    @property
    def name(self):
        return f"send {self._male}'s patterns to {FEMALE}"

    @property
    def start_link(self):
        return guide_links(self._male)[0]

    @property
    def stop_link(self):
        return guide_links(self._male)[1]

    @property
    def guide_add_link(self):
        return guide_links(self._male)[2]

    @property
    def add_link(self):
        return "add the last run to git"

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
        self._outcome = None
        self._reset()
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
        if version is None or version < sketch.FIRST_VERSION_WITH_PATTERNS:
            self._finish(
                f"refused: the board said {status_line!r}, not teensy_check "
                f"{sketch.FIRST_VERSION_WITH_PATTERNS} or later - press 'flash firmware'"
            )
            return
        started = datetime.now()
        RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)
        self._path = RESULTS_FOLDER / run_file_name(started, self._male)
        self._file = self._path.open("w", encoding="utf-8", newline="\n")
        for line in header_lines(started, self._male, self.teensy.com_port.chosen, status_line):
            self._file.write(line + "\n")
        try:
            # Dark to begin with: a light from `light male1` is not hers.
            self.teensy._ask(self._handler, "p 0")
        except serial.SerialException as error:
            self._finish(f"the lead failed before the first cycle - {error}")
            return
        self._started = self._clock()

    def _finish(self, outcome):
        self._outcome = outcome
        self.stop()

    def _write(self, line):
        self._file.write(line + "\n")

    def loop(self):
        """One capture per call, so a stop is never more than one away."""
        if self._file is None:
            self.stop()
            return
        try:
            cycle = int(self._elapsed() // CYCLE_DURATION)
            if cycle != self._cycle:
                if self._cycle >= 0:
                    self._end_cycle()
                if cycle >= len(PLAN):
                    self._finish(verdict(self._episodes))
                    return
                if not self._begin_cycle(cycle):
                    return
            self._listen()
        except serial.SerialException as error:
            self._finish(f"the lead failed after {self._elapsed():.0f} s - {error}")

    def _begin_cycle(self, cycle):
        self._cycle = cycle
        self._found = None
        drive = PLAN[cycle]
        if drive is None:
            command, expected = "n 0", "pattern off"
        else:
            bits = bits_of(self._male, drive)
            command = f"n {self._voice_number} {PATTERN_HZ} {bits}"
            expected = f"pattern {self._voice_number} {PATTERN_HZ} {bits}"
        said = self.teensy._ask(self._handler, command)
        if said != expected:
            self._finish(
                f"the board did not take {command!r} - it said {said[:80]!r}; "
                f"teensy_check {sketch.FIRST_VERSION_WITH_PATTERNS} or later takes it"
            )
            return False
        self._write(mark_line(self._elapsed(), f"cycle {cycle + 1} sings {drive_words(drive)}"))
        return True

    def _listen(self):
        start = self._elapsed()
        said = self.teensy._ask(self._handler, f"m {self._number} {LISTEN_SAMPLES}")
        end = self._elapsed()
        capture = sketch.parse_capture(said, self._number)
        if capture is None:
            self._misses += 1
            if self._misses > MISSES_ALLOWED:
                self._finish(f"the board stopped answering 'm {self._number} {LISTEN_SAMPLES}' - it said {said[:80]!r}")
            return
        self._misses = 0
        seconds = (start + end) / 2
        level = level_mv(capture.samples, PATTERN_HZ, capture.sample_rate)
        if self._ear is None:
            self._silent.append(level)
            bit, now = 0, 0.0
        else:
            bit, now = self._ear.hear(seconds, level)
        self._latest = (level, bit, now)
        self._write(row(seconds, level, bit, mean_volts(capture.samples), clipped(capture.samples), now))
        if self._ear is None or self._found is not None:
            return
        found = self._ear.read()
        if found is not None:
            self._found = found
            self._write(mark_line(seconds, f"read {heard_words(found)}"))
            self.teensy._ask(self._handler, f"p {self._number}")
            self._lit = True

    def _end_cycle(self):
        cycle = self._cycle
        if self._threshold is None:
            self._threshold = threshold_mv(self._silent)
            self._ear = Ear(self._threshold)
            self._write(threshold_line(self._threshold))
            return
        sent = PLAN[cycle]
        judged = episode_verdict(self._male, sent, self._found)
        self._episodes.append(Episode(cycle + 1, drive_words(sent), heard_words(self._found), judged))
        self._write(episode_line(cycle + 1, sent, self._found, judged))
        self._file.flush()
        if self._found is None and self._lit:
            self.teensy._ask(self._handler, "p 0")
            self._lit = False

    def setdown(self):
        try:
            if self._handler is not None and self._file is not None:
                self.teensy._ask(self._handler, "n 0")
                self.teensy._ask(self._handler, "p 0")
        except serial.SerialException:
            pass
        if self._file is not None:
            self._file.close()
        if self._handler is not None:
            self._handler.close()
        self._handler = None
        if self._outcome is None and self._path is not None:
            self._outcome = f"stopped in cycle {self._cycle + 1} of {len(PLAN)}: {verdict(self._episodes)}"

    # --- keeping a run ---------------------------------------------------

    def last_run(self):
        """The run this page last made, else the newest on disk. None
        while running (the file grows)."""
        if self.is_started:
            return None
        runs = self._runs.snapshot_children
        if self._path is not None and self._path.stem in runs:
            return runs[self._path.stem]
        return next(iter(runs.values()), None)

    @staticmethod
    def seconds():
        return len(PLAN) * CYCLE_DURATION

    def add_the_last_run_to_git(self, request=None):
        if self.is_started:
            raise Refused(Reason(
                "still singing - wait for the run to end",
                (Step(f"It stops by itself after {len(PLAN)} cycles, about {self.seconds():.0f} s in all."),),
            ))
        run = self.last_run()
        if run is None:
            raise Refused(Reason(
                f"no run of {self.what} on this machine yet",
                (Step("Press 'start' first."),),
            ))
        return self._branch.add(run.files_for_git(), f"{FOLDER_NAME} {run.name}")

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
                f"{self._male} sings his three patterns at {PATTERN_HZ} Hz, {CYCLES_EACH} times each, after "
                f"two silent cycles; {FEMALE} lights when her microphone reads one"
            )),
        ]
        if self.is_started and self._started is not None:
            drive = PLAN[self._cycle] if 0 <= self._cycle < len(PLAN) else None
            found.append(("singing", (
                f"cycle {self._cycle + 1} of {len(PLAN)}: {drive_words(drive)}, "
                f"{self._elapsed():.0f} of {self.seconds():.0f} s"
            )))
            if self._threshold is None:
                found.append(("threshold", "measuring her silence (the first cycle)"))
            else:
                found.append(("threshold", f"her silence x {goertzel.HEARD_RATIO:g}: {self._threshold:.1f} mV"))
            if self._latest is not None:
                level, bit, now = self._latest
                found.append(("now", f"{level:.1f} mV, {'a 1' if bit else 'a 0'} (above {now:.1f} mV is a 1)"))
            found.append((FEMALE, f"lit - she read {heard_words(self._found)}" if self._lit else "dark"))
            if self._episodes:
                found.append(("so far", verdict(self._episodes)))
        elif self._outcome is not None:
            found.append(("last run", self._outcome))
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
        picture = None if run is None else run.picture(f"last run {run.name}")
        if picture is not None:
            states["last run"] = leaves.image(path, "last run", picture)
        return states


class PatternRuns(Base):
    """Every run of one male, newest first, rescanned on every request."""

    def __init__(self, owner, male):
        super().__init__(owner=owner)
        self._male = male
        self._children = {}

    @property
    def name(self):
        return "runs"

    @property
    def snapshot_children(self):
        if not RESULTS_FOLDER.is_dir():
            return {}
        found = {}
        for csv_path in sorted(RESULTS_FOLDER.glob(f"*{run_suffix(self._male)}.csv"), reverse=True):
            key = csv_path.stem
            if male_of(key) != self._male:
                continue
            found[key] = self._children.get(key) or PatternRun(owner=self, csv_path=csv_path)
        self._children = found
        return dict(found)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for key, run in self.snapshot_children.items():
            states[f"download {key}"] = leaves.html(path, f"download {key}", download_link(run.csv_path))
        return states


class PatternRun(Base):
    """One run: its episodes, its verdict, its graph, its download."""

    def __init__(self, owner, csv_path):
        super().__init__(owner=owner)
        self._csv_path = Path(csv_path)
        self._read_size = None
        self._run = Run([], [], [], None)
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
            self._run = read(self._csv_path)
        except (OSError, UnicodeDecodeError):
            self._run = Run([], [], [], None)
        self._read_size = size
        self._graph = graph(self, self._run, f"{self.male}'s patterns on {FEMALE}'s microphone")

    def episodes(self):
        self._load()
        return self._run.episodes

    def verdict(self):
        self._load()
        if not self._run.rows:
            return "nothing readable in this file"
        return verdict(self._run.episodes)

    def read_again(self):
        """The run judged again by the `Ear` as it is now, or None where
        that says the same as the run did. Never raises."""
        try:
            self._load()
            again = verdict(replay(self._run, self.male))
        except Exception:  # noqa: BLE001 - a render must not raise
            return None
        return None if again == self.verdict() else again

    def picture(self, title):
        """The run drawn under `title`, as an SVG, or None. Never raises."""
        try:
            self._load()
            drawn = graph(self, self._run, title)
            return None if drawn is None else drawn.svg()
        except Exception:  # noqa: BLE001 - a render must not raise
            return None

    def files_for_git(self):
        return {f"{FOLDER_NAME}/{self._csv_path.name}": self._csv_path.read_text(encoding="utf-8")}

    @property
    def snapshot_children(self):
        self._load()
        return {} if self._graph is None else {self._graph.name: self._graph}

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        states["download"] = leaves.html(path, "download", download_link(self._csv_path))
        leaf("verdict", self.verdict())
        again = self.read_again()
        if again is not None:
            leaf("read again by the rule now", again)
        for episode in self.episodes():
            leaf(f"cycle {episode.cycle}", f"sang {episode.sent}, read {episode.heard}: {episode.verdict}")
        picture = self.picture(f"{self.male}'s patterns on {FEMALE}'s microphone")
        if picture is not None:
            states["picture"] = leaves.image(path, "picture", picture)
        return states
