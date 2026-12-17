# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/microphone_recording.py

"""Play a body's voice on and off for a minute and listen to it on her own
microphone, raw: no MSGEQ7 (sol2's analyser slot is empty), no filter.

Made 2026-12-16, once every speaker had been heard through its jumper
(`hear each speaker through a jumper`): the next link is the microphone.
`start` runs for `DURATION` seconds. Every `CYCLE` seconds the Teensy
sounds the body's pitch (`t <n>`, 3 s, teensy_check's SPEAKER_MS) and
then lets it go quiet, so a run is ten tones with silence between. All
the while it captures the microphone (`m <n>`, teensy_check 12: 2000 raw
reads at 20 kHz, 100 ms) as fast as the lead allows, and each capture is
measured here:

- **level at the pitch**: `goertzel.magnitude` at the body's pitch,
  turned into the sine's amplitude in mV at the pin (a Goertzel divided
  by the sample count gives half the amplitude);
- **whole signal**: the capture's RMS about its own mean, in mV - all
  frequencies at once, what a scope would call the AC part;
- **mean**: the DC at the pin, in V. A MAX9814 sits at 1.25 V (the guide
  meters about 1.23 V at `M1`); 0 V is an unplugged microphone.

Each capture is labelled by when it was taken against when the tone was
sent: `on` (wholly inside a tone), `off` (wholly outside every tone, the
first `SETTLE` seconds after one excepted), or `edge`. The verdict
compares the median level `on` with the median `off`.

**The files stay local** (`local/test results/microphone recording/`):
`<date> <body>.csv` (one row per capture, the tones as `# mark` lines),
and beside it in `samples/` every raw read of the run (a few MB a
minute). `add the last run to git` puts the levels file and one on and
one off capture (`waveforms/`) on the `test-results` branch
(`tests/results_branch.py`) and pushes it; the raw reads stay here.

**Two sources for the tone** (2026-12-16). `start` sounds the body's
own voice through the Teensy (`t <n>`: her amplifier and speaker).
`start ... the tone from this computer` plays the same pitch, a sine,
out of the speakers of the machine running this (`test_goertzel_ear`'s
`Tone`), for the same 3 s every 6 s: the microphone heard with no
amplifier, harness or voice of hers in the chain, as on the bench with
the holder wired straight to the backplane's connector. The file's
header says which; the name and everything after are the same.

**Another body's voice** (2026-12-17). A recorder may sound one body
and listen on another (`VOICES_ON_MICROPHONES`): a male's voice heard on
female2's microphone, the pair face to face (`test male voices` turns
them). Its runs are `<date> <voice> to <body>.csv`, judged at the
voice's pitch; a body's own runs never list them. It has no tone from
this computer: that one is her own microphone's question.
"""
from datetime import datetime
from pathlib import Path
from statistics import median
from time import monotonic

import serial

from colloquy.base import Base
from colloquy.base_thread import BaseThread
from colloquy.drivers.audio import BODIES
from colloquy.refusal import Reason, Refused, Step
from colloquy.ui import leaves
from colloquy.ui.graph_view import Columns, GraphView

from ..test_goertzel_ear import goertzel
from ..test_goertzel_ear.tone import Tone
from . import sketch
from .sensor_recording import TEST_RESULTS, download_link, file_name

FOLDER_NAME = "microphone recording"
RESULTS_FOLDER = TEST_RESULTS / FOLDER_NAME
SAMPLES_FOLDER = RESULTS_FOLDER / "samples"
WAVEFORMS_FOLDER = RESULTS_FOLDER / "waveforms"
# "Play a sound with interval for 1 min."
DURATION = 60.0
# A tone every CYCLE seconds: SPEAKER_MS on, the rest quiet.
CYCLE = 6.0
# Silence right after a tone is not counted as silence: the room rings
# and the MAX9814's gain control is still recovering.
SETTLE = 0.5
# Captures in a row that may fail before the run gives up on the board.
MISSES_ALLOWED = 10
# A capture's reply is 2000 numbers; the 100 ms capture comes first.
CAPTURE_TIMEOUT = 2.0
# The bodies with a recorder on the page. One per microphone wired and
# worth listening to; add a body when its microphone is in.
MICROPHONE_BODIES = ("female1", "female2")
# (voice, microphone): one body sounding, another listening, face to face.
VOICES_ON_MICROPHONES = (("male1", "female2"), ("male2", "female2"))
# A MAX9814 at rest, at its pin (`mount the microphones`).
REST_VOLTS = 1.23

COLUMNS = ("seconds", "tone", "level mV", "rms mV", "mean V", "clipped")

# Where the tone comes from: the body's voice through the Teensy, or this
# computer's speakers.
VOICE = "voice"
COMPUTER = "computer"
# The header's words for the computer, which `source_of` looks for.
FROM_THE_COMPUTER = "this computer's speakers"


# --- pure ---------------------------------------------------------------------

def pitch_of(body_number):
    """The pitch `t <n>` sounds for body n."""
    return sketch.speaker_hz()[body_number - 1]


def tone_state(start, end, windows, settle=SETTLE):
    """'on', 'off' or 'edge' for a capture taken between `start` and `end`
    (seconds), against the tones' (on, off) windows."""
    for on, off in windows:
        if on <= start and end <= off:
            return "on"
    for on, off in windows:
        if start < off + settle and end > on:
            return "edge"
    return "off"


def level_mv(samples, hz, sample_rate):
    """The amplitude of `hz` in a capture, in mV at the pin."""
    return 2 * goertzel.magnitude(samples, hz, sample_rate) * sketch.count_volts(1) * 1000


def rms_mv(samples):
    """The capture's RMS about its own mean, in mV at the pin."""
    if not samples:
        return 0.0
    mean = sum(samples) / len(samples)
    power = sum((s - mean) ** 2 for s in samples) / len(samples)
    return power ** 0.5 * sketch.count_volts(1) * 1000


def mean_volts(samples):
    return sketch.count_volts(sum(samples) / len(samples)) if samples else 0.0


def clipped(samples):
    """Reads at either rail: the ADC saw more than it can say."""
    return sum(1 for s in samples if s <= 0 or s >= sketch.SENSOR_FULL_SCALE)


def heard(body, voice=None):
    """What a recorder listens to, in words: `female2's microphone`, or
    `male1's voice on female2's microphone`."""
    if voice is None or voice == body:
        return f"{body}'s microphone"
    return f"{voice}'s voice on {body}'s microphone"


def guide_links(body, voice=None):
    """A recorder's presses as a guide's step names them: start, stop,
    add."""
    what = heard(body, voice)
    return (
        f"start recording {what}",
        f"stop recording {what}",
        f"add the last run of {what} to git",
    )


def run_suffix(body, voice=None):
    """How a run's file name ends: ` female2`, or ` male1 to female2`."""
    if voice is None or voice == body:
        return f" {body}"
    return f" {voice} to {body}"


def parties(stem):
    """(voice, microphone) out of a run's name; the voice is the
    microphone's own when the name has no `to`."""
    words = stem.split(" ")
    if len(words) >= 3 and words[-2] == "to":
        return words[-3], words[-1]
    return words[-1], words[-1]


def run_file_name(at, body, voice=None):
    return file_name(at)[:-4] + run_suffix(body, voice) + ".csv"


def header_lines(started, body, hz, port, status_line, source=VOICE, voice=None):
    voice = voice or body
    sounds = f"{voice}'s voice" if source == VOICE else f"{FROM_THE_COMPUTER} (a sine)"
    return [
        f"# microphone recording, {body}, started {started:%Y-%m-%d %H:%M:%S}",
        f"# {sounds} at {hz} Hz every {CYCLE:.0f} s, {body}'s microphone raw (no analyser)",
        f"# port {port}, board said: {status_line}",
        "# level mV: amplitude at the pitch at the Teensy pin; rms mV: the whole capture; "
        "tone: on, off or edge",
        ",".join(COLUMNS),
    ]


def row(seconds, state, level, rms, mean, clips):
    return f"{seconds:.3f},{state},{level:.3f},{rms:.3f},{mean:.4f},{clips}"


def mark_line(seconds, label):
    return f"# mark,{seconds:.3f},{label}"


def source_of(path):
    """VOICE or COMPUTER, from a run file's header (VOICE for a file
    written before there was a choice, or one that cannot be read)."""
    try:
        with Path(path).open(encoding="utf-8") as handle:
            for line in handle:
                if not line.startswith("#"):
                    break
                if FROM_THE_COMPUTER in line:
                    return COMPUTER
    except (OSError, UnicodeDecodeError):
        pass
    return VOICE


def read(path):
    """A file -> {"seconds", "tone", "level", "rms", "mean", "clipped":
    lists, "marks": [(seconds, label)]}. Bad lines are skipped."""
    found = {"seconds": [], "tone": [], "level": [], "rms": [], "mean": [], "clipped": [], "marks": []}
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line.startswith("# mark,"):
                parts = line.split(",", 2)
                try:
                    found["marks"].append((float(parts[1]), parts[2]))
                except (IndexError, ValueError):
                    pass
                continue
            if not line or line.startswith("#") or line.startswith("seconds"):
                continue
            cells = line.split(",")
            if len(cells) != len(COLUMNS):
                continue
            try:
                values = (float(cells[0]), cells[1], float(cells[2]), float(cells[3]),
                          float(cells[4]), int(cells[5]))
            except ValueError:
                continue
            for key, value in zip(("seconds", "tone", "level", "rms", "mean", "clipped"), values):
                found[key].append(value)
    return found


def verdict(tones, levels, means=(), clips=()):
    """The run in one sentence: the median level with the tone on, off,
    and their ratio, judged by `goertzel.HEARD_RATIO`."""
    on = [level for tone, level in zip(tones, levels) if tone == "on"]
    off = [level for tone, level in zip(tones, levels) if tone == "off"]
    if not on or not off:
        return "not enough captures with the tone on and off to compare"
    loud, quiet = median(on), median(off)
    ratio = loud / max(quiet, 1e-6)
    heard = ratio >= goertzel.HEARD_RATIO
    text = (
        f"{'HEARD' if heard else 'NOT heard'}: {loud:.1f} mV with the tone on, "
        f"{quiet:.2f} mV in silence ({ratio:.0f}x, heard from {goertzel.HEARD_RATIO:.0f}x; "
        f"{len(on)} captures on, {len(off)} off)"
    )
    if means:
        rest = median(means)
        text += f". At rest the pin sits at {rest:.2f} V"
        if rest < 0.2:
            text += " - nothing there: the microphone is unplugged, or its cable is open"
        elif rest > 2.5:
            text += " - far above a MAX9814's 1.25 V: everything off, check the wiring"
    if clips and any(clips):
        text += f". {sum(1 for c in clips if c)} captures touched a rail (clipped)"
    return text


def waveform_lines(on_capture, off_capture):
    """Two captures side by side, in V at the pin, one row per read."""
    lines = ["ms,tone on V,silence V"]
    rate = (on_capture or off_capture).sample_rate
    length = max(len(c.samples) for c in (on_capture, off_capture) if c is not None)
    for index in range(length):
        cells = [f"{index * 1000 / rate:.3f}"]
        for capture in (on_capture, off_capture):
            if capture is not None and index < len(capture.samples):
                cells.append(f"{sketch.count_volts(capture.samples[index]):.4f}")
            else:
                cells.append("")
        lines.append(",".join(cells))
    return lines


def read_waveforms(path):
    """A waveforms file -> (ms, on volts, off volts), rows with gaps dropped."""
    ms, on, off = [], [], []
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            cells = line.strip().split(",")
            if len(cells) != 3:
                continue
            try:
                values = [float(cell) for cell in cells]
            except ValueError:
                continue
            ms.append(values[0])
            on.append(values[1])
            off.append(values[2])
    return ms, on, off


def graphs(owner, found, body, hz):
    """The run's two graphs, tones marked."""
    if len(found["seconds"]) < 2:
        return []
    return [
        GraphView(
            owner=owner,
            series=[(f"{body} {hz} Hz (mV)", Columns(found["seconds"], found["level"]))],
            marks=found["marks"],
            name=f"graph of the level at {hz} Hz",
        ),
        GraphView(
            owner=owner,
            series=[("whole signal rms (mV)", Columns(found["seconds"], found["rms"]))],
            marks=found["marks"],
            name="graph of the whole signal",
        ),
    ]


def waveform_graph(owner, path):
    """The waveforms file as one graph (x in ms), or None."""
    if not Path(path).is_file():
        return None
    ms, on, off = read_waveforms(path)
    if len(ms) < 2:
        return None
    return GraphView(
        owner=owner,
        series=[("tone on (V)", Columns(ms, on)), ("silence (V)", Columns(ms, off))],
        name="graph of one capture on and one off (ms)",
    )


def _pictures(graph_list):
    pictures = []
    for graph in graph_list:
        try:
            pictures.append((graph.name.replace("graph of ", ""), graph.svg()))
        except Exception:  # noqa: BLE001 - a render must not raise
            continue
    return pictures


# --- the run -----------------------------------------------------------------

class MicrophoneRecording(BaseThread):
    """`start`: a body's voice on and off for DURATION s, heard on her own
    microphone; `add the last run to git` keeps it."""

    scenario_names = ("microphone-recording",)

    def __init__(self, owner, body, results_branch, voice=None):
        super().__init__(owner=owner)
        self._body = body
        self._number = BODIES.index(body) + 1
        self._voice = voice or body
        self._voice_number = BODIES.index(self._voice) + 1
        self._branch = results_branch
        self._recordings = MicrophoneRecordings(owner=self, body=body, voice=self._voice)
        self[self._recordings.name] = self._recordings
        self[self.add_link] = self.add_the_last_run_to_git
        if self.offers_the_computer_s_tone:
            self[self.computer_link] = self.start_with_the_computer_s_tone
        self._source = VOICE
        self._tone = Tone()
        self._tone_off_at = None
        self._handler = None
        self._file = None
        self._samples_file = None
        self._path = None
        self._started = None
        self._windows = []
        self._next_tone = 0.0
        self._rows = 0
        self._misses = 0
        self._latest = None        # (state, level, rms, mean)
        self._on_capture = None
        self._off_capture = None
        self._outcome = None

    @property
    def what(self):
        """What it listens to, in words (`heard`)."""
        return heard(self._body, self._voice)

    @property
    def name(self):
        return f"record {self.what}"

    @property
    def start_link(self):
        """A guide's way to `start` (not the node's own name: `press`
        would call the node)."""
        return guide_links(self._body, self._voice)[0]

    @property
    def stop_link(self):
        return guide_links(self._body, self._voice)[1]

    @property
    def guide_add_link(self):
        """A guide's way to `add_link`."""
        return guide_links(self._body, self._voice)[2]

    @property
    def add_link(self):
        return "add the last run to git"

    @property
    def offers_the_computer_s_tone(self):
        """Only a body's own microphone: the computer's tone asks whether
        her microphone hears at all, whoever stands in front of it."""
        return self._voice == self._body

    @property
    def computer_link(self):
        """This node's press for a run with the tone from this computer."""
        return "start with the tone from this computer"

    @property
    def computer_start_link(self):
        """A guide's way to `computer_link`."""
        return f"start recording {self._body}'s microphone, the tone from this computer"

    @property
    def source(self):
        return self._source

    @property
    def body(self):
        return self._body

    @property
    def voice(self):
        return self._voice

    @property
    def hz(self):
        return pitch_of(self._voice_number)

    @property
    def teensy(self):
        return self.owner

    @property
    def has_run(self):
        return self._outcome is not None

    def start_command(self, request=None):
        return self._start(VOICE)

    def start_with_the_computer_s_tone(self, request=None):
        if not self.offers_the_computer_s_tone:
            raise Refused(Reason(
                f"'{self.name}' sounds {self._voice}'s voice only",
                (Step(f"For the tone from this computer, press it under 'record {self._body}'s microphone'."),),
            ))
        return self._start(COMPUTER)

    def _start(self, source):
        reason = self.teensy.recording_refusal(asker=self)
        if reason is not None:
            raise Refused(reason)
        if source == COMPUTER and not self._tone.is_available:
            raise Refused(Reason(
                "this computer cannot play a sound - no `sounddevice`, or no output device",
                (
                    Step("pip install sounddevice, on the machine running this server."),
                    Step("Plug in or switch on its speakers, then press again."),
                ),
            ))
        self._source = source
        return super().start_command()

    def setup(self):
        self._tone_off_at = None
        self._handler = self._file = self._samples_file = self._path = None
        self._started = None
        self._windows = []
        self._next_tone = 0.0
        self._rows = self._misses = 0
        self._latest = self._on_capture = self._off_capture = None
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
        if version is None or version < sketch.FIRST_VERSION_WITH_MICROPHONES:
            self._finish(
                f"refused: the board said {status_line!r}, not teensy_check "
                f"{sketch.FIRST_VERSION_WITH_MICROPHONES} or later - press 'flash firmware'"
            )
            return
        started = datetime.now()
        SAMPLES_FOLDER.mkdir(parents=True, exist_ok=True)
        self._path = RESULTS_FOLDER / run_file_name(started, self._body, self._voice)
        self._file = self._path.open("w", encoding="utf-8", newline="\n")
        for line in header_lines(
            started, self._body, self.hz, self.teensy.com_port.chosen, status_line, self._source,
            self._voice,
        ):
            self._file.write(line + "\n")
        self._samples_file = (SAMPLES_FOLDER / self._path.name).open("w", encoding="utf-8", newline="\n")
        self._samples_file.write("# seconds,tone,sample rate,then every raw 10-bit read\n")
        self._started = monotonic()

    def _finish(self, outcome):
        self._outcome = outcome
        self.stop()

    def _elapsed(self):
        return monotonic() - self._started

    def loop(self):
        if self._file is None:
            self.stop()
            return
        if self._elapsed() >= DURATION:
            self._finish(f"recorded {DURATION:.0f} s")
            return
        if self._tone_off_at is not None and self._elapsed() >= self._tone_off_at:
            # Late by at most one capture (~0.25 s), inside SETTLE: the
            # captures in between are counted as `edge`, never as silence.
            self._tone.stop()
            self._tone_off_at = None
        try:
            if self._elapsed() >= self._next_tone and self._next_tone < DURATION - 1:
                self._sound()
            start = self._elapsed()
            said = self.teensy._ask(self._handler, f"m {self._number}")
            end = self._elapsed()
        except serial.SerialException as error:
            self._finish(f"the lead failed after {self._elapsed():.0f} s - {error}")
            return
        capture = sketch.parse_capture(said, self._number)
        if capture is None:
            self._misses += 1
            if self._misses > MISSES_ALLOWED:
                self._finish(f"the board stopped answering 'm {self._number}' - it said {said[:80]!r}")
            return
        self._misses = 0
        self._measure(capture, start, end)

    def _sound(self):
        if self._source == COMPUTER:
            self._sound_from_the_computer()
            return
        said = self.teensy._ask(self._handler, f"t {self._voice_number}")
        at = self._elapsed()
        self._next_tone += CYCLE
        if not said.startswith(f"tone {self._voice_number}"):
            self._file.write(mark_line(at, "tone refused") + "\n")
            return
        self._tone_on(at)

    def _sound_from_the_computer(self):
        self._next_tone += CYCLE
        try:
            self._tone.play(self.hz)
        except Exception as error:  # noqa: BLE001 - a sound device's own failure
            self._file.write(mark_line(self._elapsed(), f"tone refused - {error}".replace(",", ";")) + "\n")
            return
        at = self._elapsed()
        self._tone_off_at = at + sketch.speaker_seconds()
        self._tone_on(at)

    def _tone_on(self, at):
        off = at + sketch.speaker_seconds()
        self._windows.append((at, off))
        self._file.write(mark_line(at, "tone on") + "\n")
        self._file.write(mark_line(off, "tone off") + "\n")

    def _measure(self, capture, start, end):
        state = tone_state(start, end, self._windows)
        level = level_mv(capture.samples, self.hz, capture.sample_rate)
        rms = rms_mv(capture.samples)
        mean = mean_volts(capture.samples)
        clips = clipped(capture.samples)
        moment = (start + end) / 2
        self._file.write(row(moment, state, level, rms, mean, clips) + "\n")
        self._samples_file.write(
            f"{moment:.3f},{state},{capture.sample_rate:.1f}," + ",".join(map(str, capture.samples)) + "\n"
        )
        self._rows += 1
        if self._rows % 20 == 0:
            self._file.flush()
            self._samples_file.flush()
        self._latest = (state, level, rms, mean)
        if state == "on":
            self._on_capture = capture
        elif state == "off":
            self._off_capture = capture

    def setdown(self):
        self._tone.stop()
        self._tone_off_at = None
        try:
            if self._handler is not None and self._file is not None and self._source == VOICE:
                self.teensy._ask(self._handler, "t 0")
        except serial.SerialException:
            pass
        for handle in (self._file, self._samples_file):
            if handle is not None:
                handle.close()
        if self._handler is not None:
            self._handler.close()
        self._handler = None
        if self._path is not None and (self._on_capture or self._off_capture):
            WAVEFORMS_FOLDER.mkdir(parents=True, exist_ok=True)
            (WAVEFORMS_FOLDER / self._path.name).write_text(
                "\n".join(waveform_lines(self._on_capture, self._off_capture)) + "\n",
                encoding="utf-8",
            )
        if self._outcome is None and self._path is not None:
            self._outcome = f"stopped after {self._elapsed():.0f} s"

    # --- keeping a run ---------------------------------------------------

    def _last_run(self):
        """The run this page last made, else the newest on disk. None
        while recording (the file grows)."""
        if self.is_started:
            return None
        runs = self._recordings.snapshot_children
        if self._path is not None and self._path.stem in runs:
            return runs[self._path.stem]
        return next(iter(runs.values()), None)

    def add_the_last_run_to_git(self, request=None):
        if self.is_started:
            raise Refused(Reason(
                "still recording - wait for the run to end",
                (Step("It stops by itself after a minute."),),
            ))
        run = self._last_run()
        if run is None:
            raise Refused(Reason(
                f"no run of {self.what} on this machine yet",
                (Step("Press 'start' first."),),
            ))
        return self._branch.add(run.files_for_git(), f"{FOLDER_NAME} {run.name}")

    # --- the page --------------------------------------------------------

    @property
    def snapshot_children(self):
        children = {self._recordings.name: self._recordings}
        if not self.is_started:
            if self.offers_the_computer_s_tone:
                children[self.computer_link] = self[self.computer_link]
            children[self.add_link] = self[self.add_link]
        return self._with_scenarios(children)

    def readings(self):
        found = [
            ("board", f"the Teensy on {self.teensy.com_port.chosen or 'no port chosen'}"),
            ("what it does", (
                f"{self._sounds()} ({self.hz} Hz) for {sketch.speaker_seconds():.0f} s every "
                f"{CYCLE:.0f} s, for {DURATION:.0f} s, heard on {self._body}'s microphone "
                f"(Teensy pin {sketch.mic_pins()[self._number - 1]}, raw)"
            )),
        ]
        if self.is_started and self._started is not None:
            found.append(("recording", f"{self._elapsed():.0f} of {DURATION:.0f} s, {self._rows} captures"))
            if self._latest is not None:
                state, level, rms, mean = self._latest
                found.append(("now", (
                    f"tone {state}: {level:.1f} mV at {self.hz} Hz, {rms:.1f} mV rms in all, "
                    f"pin at {mean:.2f} V"
                )))
        elif self._outcome is not None:
            found.append(("last run", self._outcome))
        run = self._last_run()
        if run is not None:
            found.append(("verdict", f"{run.name} ({run.sounds()}): {run.verdict()}"))
        if self._branch.report:
            found.append(("git", self._branch.report))
        return found

    def _sounds(self):
        """What makes the tone: the source of the run going, or else of
        the next `start` (`start` is her voice; the other press says so)."""
        if self.is_started and self._source == COMPUTER:
            return f"{FROM_THE_COMPUTER}, a sine"
        if self.is_started or not self.offers_the_computer_s_tone:
            return f"{self._voice}'s voice"
        return (
            f"{self._voice}'s voice (`start`) or {FROM_THE_COMPUTER} "
            f"(`{self.computer_link}`)"
        )

    def last_run_pictures(self):
        run = self._last_run()
        return [] if run is None else [(f"last run {run.name}, {key}", svg) for key, svg in run.pictures()]

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            leaf(label, text)
        for key, picture in self.last_run_pictures():
            states[key] = leaves.image(path, key, picture)
        return states


class MicrophoneRecordings(Base):
    """Every run of one body's microphone, newest first, rescanned on every
    request."""

    def __init__(self, owner, body, voice=None):
        super().__init__(owner=owner)
        self._body = body
        self._voice = voice or body
        self._children = {}

    @property
    def name(self):
        return "recordings"

    @property
    def snapshot_children(self):
        if not RESULTS_FOLDER.is_dir():
            return {}
        found = {}
        pattern = f"*{run_suffix(self._body, self._voice)}.csv"
        for csv_path in sorted(RESULTS_FOLDER.glob(pattern), reverse=True):
            key = csv_path.stem
            # `* female2.csv` also finds `... male1 to female2.csv`.
            if parties(key) != (self._voice, self._body):
                continue
            found[key] = self._children.get(key) or MicrophoneRun(owner=self, csv_path=csv_path)
        self._children = found
        return dict(found)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for key, run in self.snapshot_children.items():
            states[f"download {key}"] = leaves.html(path, f"download {key}", download_link(run.csv_path))
        return states


class MicrophoneRun(Base):
    """One run: its verdict, its graphs, its downloads."""

    def __init__(self, owner, csv_path):
        super().__init__(owner=owner)
        self._csv_path = Path(csv_path)
        self._read_size = None
        self._found = None
        self._graphs = []

    @property
    def name(self):
        return self._csv_path.stem

    @property
    def csv_path(self):
        return self._csv_path

    @property
    def waveforms_path(self):
        return self._csv_path.parent / "waveforms" / self._csv_path.name

    @property
    def samples_path(self):
        return self._csv_path.parent / "samples" / self._csv_path.name

    def _body_and_hz(self):
        """(the voice, its pitch): what the run's level is measured at."""
        voice, _ = parties(self.name)
        try:
            return voice, pitch_of(BODIES.index(voice) + 1)
        except (ValueError, IndexError):
            return voice, None

    def _load(self):
        try:
            size = self._csv_path.stat().st_size
        except OSError:
            return
        if size == self._read_size:
            return
        try:
            self._found = read(self._csv_path)
        except (OSError, UnicodeDecodeError):
            self._found = None
        self._read_size = size
        body, hz = self._body_and_hz()
        self._graphs = graphs(self, self._found, body, hz) if self._found and hz else []
        waves = waveform_graph(self, self.waveforms_path)
        if waves is not None:
            self._graphs.append(waves)

    def verdict(self):
        self._load()
        if not self._found:
            return "nothing readable in this file"
        f = self._found
        means = [m for m, t in zip(f["mean"], f["tone"]) if t == "off"]
        return verdict(f["tone"], f["level"], means, f["clipped"])

    def pictures(self):
        self._load()
        return _pictures(self._graphs)

    def sounds(self):
        """Where this run's tone came from, in words."""
        if source_of(self._csv_path) == COMPUTER:
            return f"tone from {FROM_THE_COMPUTER}"
        body, _ = self._body_and_hz()
        return f"{body}'s voice"

    def files_for_git(self):
        """{path on the branch: text}: the levels and the waveforms."""
        folder = FOLDER_NAME
        files = {f"{folder}/{self._csv_path.name}": self._csv_path.read_text(encoding="utf-8")}
        if self.waveforms_path.is_file():
            files[f"{folder}/waveforms/{self._csv_path.name}"] = self.waveforms_path.read_text(encoding="utf-8")
        return files

    @property
    def snapshot_children(self):
        self._load()
        return {graph.name: graph for graph in self._graphs}

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        states["download"] = leaves.html(path, "download", download_link(self._csv_path))
        if self.samples_path.is_file():
            states["download every raw read"] = leaves.html(
                path, "download every raw read", download_link(self.samples_path)
            )
        leaf("tone", self.sounds())
        leaf("verdict", self.verdict())
        for key, picture in self.pictures():
            states[f"picture of {key}"] = leaves.image(path, f"picture of {key}", picture)
        return states
