# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/__init__.py

"""Is the Teensy alive? Flash it, ask it, and look at its LEDs.

The first test of the shields design's step 2: a Teensy 4.1 on the
adapter plate, the plate on the backplane, and nothing else mounted or
wired. Its only lead is USB, so that is all this talks over.

**Three presses, in order.**

1. `com port` - pick the Teensy. Only real leads are offered (no
   stand-in, for the Goertzel ear's reason: a simulated Teensy answering
   "fine" is the one false confidence this exists against), and the list
   names each one by its USB ids, so a Teensy reads as a Teensy.
2. `flash firmware` - put `Source code/Arduino/teensy_check/` on it, with
   arduino-cli and PJRC's Teensy core (installed through the Arduino IDE's
   Boards Manager). It ends by asking the board, as every flasher here
   does.
3. `start` - one pass of checks, a second or so: the status line, the
   version, the clock speed, the die temperature, a hundred echoes over
   USB, and whether the board's clock keeps time with this computer's.
   Then it makes the LED flicker for five seconds and walks the
   backplane's yellow `TONE 1`-`TONE 5` LEDs, and **that is the half a
   person does**: look, and say what lit. See `checks.py` for what each
   check can and cannot settle.

**The backplane's LEDs.** With only the Teensy's USB in, the green
`MEGA 5V` LED is lit (the Teensy's 5 V through the adapter's Schottky)
and `+5V` / `+12V` are dark (no rack supply). The five tone pins (2, 4,
5, 6, 28) reach the yellow `TONE` LEDs through the adapter's translators,
which the Teensy's own USB powers, so `light the tone LEDs` works with
nothing else plugged in: each slot alone for a second, in order, then all
five. A slot that stays dark can be held lit (`hold TONE n`) and its
`TONE n` test pin metered: about 5 V there with the LED dark is the LED
or its 1.5 K; 0 V is the adapter's side.

**A Teensy does not reboot when its port opens** (no DTR reset, unlike a
Mega), so nothing greets: the sketch is asked with `?` instead. And a
Teensy's COM port is the sketch's own - a board running a sketch built
without USB Type "Serial" has no COM port at all. If the picker shows no
Teensy, press the white button on it once and flash from the Arduino IDE
(Tools > Port, the "teensy" ports); from then on it has a COM port and
this page can do the rest.
"""
from datetime import datetime
from random import Random
from time import monotonic, sleep, time

import serial

from colloquy import refusal
from colloquy.base_thread import BaseThread
from colloquy.drivers.arduino import boards
from colloquy.drivers.audio import BODIES
from colloquy.drivers.arduino.flasher.base import SketchFlasher
from colloquy.refusal import Reason, Refused
from colloquy.ui import leaves

from ..bench_com_port import BenchComPort
from . import checks, first_run, sketch
from ..results_branch import ResultsBranch
from .microphone_recording import MICROPHONE_BODIES, VOICES_ON_MICROPHONES, MicrophoneRecording, guide_links
from .sensor_recording import SensorRecording
from .frequency_sweep import PITCH_SETS, SWEEP_MALES, THIRD_OCTAVES, FrequencySweep
from .frequency_sweep import guide_links as sweep_links
from .pattern_hearing import PATTERN_MALES, PatternHearing
from .pattern_hearing import guide_links as pattern_links

# USB serial ignores the rate, but pyserial wants one.
BAUDRATE = 115200
# A reply to one line, over USB, from an idle sketch: milliseconds. A
# second is a board that is not answering.
REPLY_TIMEOUT = 1.0
# After an upload the Teensy reboots and its COM port goes away and comes
# back. How long to wait for it before asking.
REENUMERATE_TIMEOUT = 15.0

SHOW_STEPS_AGAIN = "show the first-run steps again"

# What the backplane's three green LEDs say with only the Teensy's USB in.
# Nothing to press: no pin drives them.
POWER_LEDS = (
    "MEGA 5V lit: the Teensy's USB 5 V reaches the backplane through the "
    "adapter's Schottky. +5V and +12V dark: no rack supply, as expected "
    "with nothing else plugged in"
)


def hold_link(slot):
    """The page link that keeps one TONE LED lit."""
    return f"hold TONE {slot}"


def speaker_link(body):
    """The page link that sounds one body's pitch on its tone pin (`t <n>`):
    heard only through a voice card or a jumper across its slot's pins 1-3."""
    return f"play {body}'s speaker"


def ring_link(body):
    """The page link that lights one body's NeoPixels (`p <n>`). Not
    "ring": a female's are a strip (head, body, feet), a male's line
    carries his ring among the rest."""
    return f"light {body}'s NeoPixels"


def data_link(body):
    """The page link that holds one body's NeoPixel data line high (`d <n>`),
    for metering it end to end."""
    return f"hold {body}'s data line high"


def next_pixel_link(body):
    """The page link that lights the next pixel of one body alone
    (`p <n> <k>`), one further along the line at each press."""
    return f"light the next pixel of {body} alone"


# Two reads of a sensor closer than this, in counts, did not change: the
# ADC's own noise on a held voltage is a count or two.
UNCHANGED_COUNTS = 2

RINGS_OFF = "NeoPixels off"
RING_LIT = "the NeoPixels lit"
RING_DARK = "the NeoPixels stayed dark"
READ_SENSORS = "read the light sensors"
# A guide's way to the recorder's start and stop. Not the recorder's own
# name ("record the light sensors"), which is its node: `press` would call
# the node instead of starting it.
START_RECORDING = "start recording the light sensors"
STOP_RECORDING = "stop recording the light sensors"


class TeensyComPort(BenchComPort):
    """Which lead the Teensy is on. Real leads only."""

    params_section = "teensy"
    offers_stand_in = False


class TeensyFlasher(SketchFlasher):
    """`teensy_check`, onto the Teensy the test is pointed at.

    Everything about the job is `SketchFlasher`'s. What differs: the board
    type, the kind of board the chosen port must be, and the check
    afterwards, which waits for the Teensy to come back on the bus first.
    """

    @property
    def sketch_folder(self):
        return sketch.SKETCH_FOLDER

    @property
    def fqbn(self):
        return sketch.FQBN

    @property
    def port(self):
        return self.owner.com_port.chosen

    def sketch_says(self):
        return sketch.describe()

    def _wrong_kind_of_board(self, board):
        if board.is_teensy:
            return None
        return (
            f"{board.device} is {board.name}, not a Teensy. Pick the Teensy "
            "under 'com port'."
        )

    def _check_the_board(self, state):
        port = self.port
        deadline = monotonic() + REENUMERATE_TIMEOUT
        while monotonic() < deadline:
            if any(board.device == port for board in boards.detect()):
                break
            sleep(0.5)
        else:
            return (
                f"uploaded, but {port} did not come back within "
                f"{REENUMERATE_TIMEOUT:.0f}s - check 'com port': the Teensy "
                "may have come back on another one"
            )
        # The port is listed a moment before it can be opened.
        sleep(1.0)
        try:
            said = self.owner.handshake()
        except Exception as error:  # noqa: BLE001 - a lead pulled mid-flash
            return f"uploaded, but the board could not be asked: {error}"
        return f"flashed - {said}"

    def _extra_readings(self, leaf):
        leaf("board last said", self.owner.board_verdict)


class TestTeensy(BaseThread):
    scenario_names = ("teensy-test",)

    def __init__(self, owner):
        super().__init__(owner=owner)

        self._com_port = TeensyComPort(owner=self)
        self[self._com_port.name] = self._com_port
        self._flasher = TeensyFlasher(owner=self)
        self[self._flasher.name] = self._flasher
        self._recorder = SensorRecording(owner=self)
        self[self._recorder.name] = self._recorder
        # One per microphone worth hearing; each run kept on `test-results`.
        self._results_branch = ResultsBranch()
        self._microphones = [
            MicrophoneRecording(owner=self, body=body, results_branch=self._results_branch)
            for body in MICROPHONE_BODIES
        ] + [
            # A male's voice on a female's microphone, the two face to
            # face (`test male voices` turns them).
            MicrophoneRecording(
                owner=self, body=body, results_branch=self._results_branch, voice=voice
            )
            for voice, body in VOICES_ON_MICROPHONES
        ]
        for microphone in self._microphones:
            self[microphone.name] = microphone
        # Each male's speaker swept on female2's microphone (`test male
        # speakers` lights them and draws the two side by side).
        # One per set of pitches (`frequency_sweep.PITCH_SETS`).
        self._sweeps = [
            FrequencySweep(owner=self, male=male, results_branch=self._results_branch, pitches=pitches)
            for pitches in PITCH_SETS
            for male in SWEEP_MALES
        ]
        for sweep in self._sweeps:
            self[sweep.name] = sweep
        # Each male's patterns sung to female2, read on her microphone
        # (`test sound patterns` lights them and draws the runs).
        self._patterns = [
            PatternHearing(owner=self, male=male, results_branch=self._results_branch)
            for male in PATTERN_MALES
        ]
        for run in self._patterns:
            self[run.name] = run

        self._commands = {
            "ask the board": self.ask_the_board,
            "blink the led": self.blink_the_led,
            "the LED blinked": self._led_was(True),
            "the LED did not blink": self._led_was(False),
            "light the tone LEDs": self.light_the_tone_leds,
            "the tone LEDs lit 1 to 5": self._tones_were(True),
            "a tone LED stayed dark": self._tones_were(False),
        }
        for slot in range(1, len(sketch.tone_pins()) + 1):
            self._commands[hold_link(slot)] = self._hold(slot)
        for number, body in enumerate(BODIES, start=1):
            self._commands[speaker_link(body)] = self._play(number, body)
        # A newly plugged body's ring and light sensor, before firmware 5.
        for number, body in enumerate(BODIES, start=1):
            self._commands[ring_link(body)] = self._light_ring(number, body)
            self._commands[data_link(body)] = self._hold_data(number, body)
            self._commands[next_pixel_link(body)] = self._next_pixel(number, body)
        self._commands[RINGS_OFF] = self.rings_off
        self._commands[RING_LIT] = self._ring_was(True)
        self._commands[RING_DARK] = self._ring_was(False)
        self._commands[READ_SENSORS] = self.read_the_light_sensors
        self._commands["ask the board"] = self.ask_the_board
        self._commands["blink the led"] = self.blink_the_led
        self._commands["light the tone LEDs"] = self.light_the_tone_leds
        # A tree command's return value is thrown away (ui/tree.update), so
        # every press keeps what it said, drawn as `last press`: a refusal
        # - an older sketch, no port - was otherwise invisible, and the
        # press looked like it did nothing (2026-11-30, 'check female1').
        for key, command in self._commands.items():
            self._commands[key] = self._recorded(key, command)
            self[key] = self._commands[key]
        # Before the first run: one `done` link per step, and one to bring
        # them all back. See first_run.py.
        self._done_links = {
            first_run.done_link(key): self._mark_done(key) for key in first_run.KEYS
        }
        self._done_links[SHOW_STEPS_AGAIN] = self._show_steps_again
        for key, command in self._done_links.items():
            self[key] = command

        self._status = None       # the last `?` reply, parsed
        self._status_line = None   # and as it came
        self._checks = []          # the last run's `checks.Check`s
        self._outcome = None
        self._ran_at = None
        self._blinked_at = None    # when `b` was last sent
        self._led_seen = None      # what the person said about it
        self._tones_at = None      # when `l` was last sent
        self._tones_seen = None    # what the person said about them
        self._held = None          # the slot last held lit, and when
        self._played = None        # (body, hz, when) the speaker last played
        self._ring = None          # (body, when) the ring last lit
        self._ring_seen = None     # what the person said about it
        self._sensor_reads = []    # the last two `s` answers: (when, counts)
        self._data_held = None     # (body, when) the data line last held high
        self._pixel_cursor = {}    # body -> the pixel last lit alone (1-based)
        self._pixel_alone = None   # (body, k, when) the pixel last lit alone
        self._last_press = None    # (press, what it said, when)

    @property
    def name(self):
        return "test teensy"

    @property
    def params(self):
        return self.colloquy.params

    @property
    def com_port(self):
        return self._com_port

    def use_port(self, com_port):
        """`BenchComPort.set` asks this after writing params. The link is
        opened afresh for every conversation, so there is nothing to
        re-point; what the board said belongs to the old lead, though."""
        self._status = None
        self._status_line = None

    # --- the lead ---------------------------------------------------------

    def _why_not_open(self):
        """Why talking to the Teensy would fail, as a `Reason` carrying
        the steps out of it, or None."""
        chosen = self.com_port.chosen
        found = {board.device: board for board in boards.detect()}
        labels = [board.label for board in found.values()]
        picker = refusal.href_of(self.com_port)
        if chosen is None:
            return Reason(
                "no port chosen - pick the Teensy under 'com port'",
                refusal.port_steps(None, labels, "the Teensy", picker),
            )
        if chosen not in found:
            available = ", ".join(sorted(found)) or "none, is the Teensy plugged in?"
            return Reason(
                f"{chosen!r} is not a port on this machine - available: "
                f"{available}. A Teensy with no COM port is running a sketch "
                "without USB serial: see this test's description",
                refusal.port_steps(chosen, labels, "the Teensy", picker)
                + (
                    refusal.Step(
                        "No Teensy listed at all, with its lead in: it runs a "
                        "sketch without USB serial. Press its white button once "
                        "and flash teensy_check from the Arduino IDE (Tools > "
                        "Port, the 'teensy' ports)."
                    ),
                ),
            )
        if not found[chosen].is_teensy:
            return Reason(
                f"{chosen} is {found[chosen].name}, not a Teensy",
                refusal.wrong_board_steps(
                    chosen, found[chosen].name, "the Teensy", picker
                ),
            )
        return None

    def _lead_failed(self, error):
        """A lead that would not open, as a `Reason` with its steps."""
        chosen = self.com_port.chosen
        return Reason(
            f"could not open the lead - {error}",
            refusal.held_port_steps(chosen, refusal.href_of(self.com_port)),
        )

    def start_command(self, request=None):
        """Refused up front, on the page: a refusal found by `setup` was
        only ever an outcome nobody had asked to see."""
        reason = self._refusal()
        if reason is not None:
            raise Refused(reason)
        return super().start_command()

    def _open(self):
        handler = serial.Serial(
            port=self.com_port.chosen, baudrate=BAUDRATE, timeout=REPLY_TIMEOUT
        )
        handler.reset_input_buffer()
        return handler

    @staticmethod
    def _ask(handler, command):
        """One line out, one line back (stripped), or '' on silence."""
        handler.write(command.encode("ascii") + b"\n")
        return handler.readline().decode("ascii", "replace").strip()

    def _read_status(self, handler):
        self._status_line = self._ask(handler, "?")
        self._status = sketch.parse_status(self._status_line)
        return self._status

    @property
    def board_verdict(self):
        """What the board last said it was, in words."""
        if self._status_line is None:
            return "not known yet - press 'ask the board'"
        return checks.answers(
            self._status, sketch.firmware_version(), sketch.board_name()
        ).said

    def handshake(self):
        """Open the lead, ask `?`, close it. One line for the page."""
        handler = self._open()
        try:
            self._read_status(handler)
        finally:
            handler.close()
        if not self._status_line:
            return (
                "nothing answered '?' - if this is a Teensy it is not "
                "running teensy_check. Press 'flash firmware'"
            )
        return self.board_verdict

    # --- before the first run ---------------------------------------------

    @property
    def _first_run_done(self):
        """params' record of the steps pressed done. Read defensively: a
        hand-edited params must not break the render."""
        section = self.params.get("teensy")
        done = section.get("first run done") if isinstance(section, dict) else None
        return done if isinstance(done, dict) else {}

    def _mark_done(self, key):
        def done(request=None):
            section = self.params["teensy"]
            if not isinstance(section.get("first run done"), dict):
                section["first run done"] = {}
            section["first run done"][key] = time()
            return (
                f"'{key}' done - it hides from this page in "
                f"{first_run.HIDE_AFTER:.0f} seconds"
            )

        return done

    def _show_steps_again(self, request=None):
        self.params["teensy"]["first run done"] = {}
        return "every first-run step is back on the page"

    # --- presses ----------------------------------------------------------

    @property
    def _recorders(self):
        return [self._recorder, *self._microphones, *self._sweeps, *self._patterns]

    @property
    def results_branch(self):
        """Where this test's runs are kept in git (`test-results`)."""
        return self._results_branch

    def sweep_of(self, male, pitches=THIRD_OCTAVES):
        """The `FrequencySweep` of one male's speaker over one set of
        pitches."""
        return next(sweep for sweep in self._sweeps if sweep.male == male and sweep.pitches == pitches)

    def patterns_of(self, male):
        """The `PatternHearing` of one male's patterns on female2."""
        return next(run for run in self._patterns if run.male == male)

    def _busy_recorder(self, asker=None):
        """A recorder holding the lead, other than `asker`, as a Reason."""
        for recorder in self._recorders:
            if recorder is not asker and recorder.is_started:
                return Reason(
                    f"'{recorder.name}' is running - wait, or press 'stop' under it",
                    (refusal.press(recorder, "stop", "Stop the recording:"),),
                )
        return None

    def _refusal(self):
        return self._busy_recorder() or self.recording_refusal()

    def recording_refusal(self, asker=None):
        """Why a recorder (`asker`) may not have the lead, or None.
        Everything `_refusal` asks but the asker itself, which is running
        when it asks."""
        busy = self._busy_recorder(asker)
        if busy is not None:
            return busy
        if self.is_started:
            return Reason(
                "the check is running - wait for it",
                (refusal.Step("It takes a few seconds; then press again."),),
            )
        if self._flasher.is_started:
            return Reason(
                "the flasher is running - wait for it",
                (refusal.Step(
                    "Wait for its outcome, then press again:",
                    refusal.href_of(self._flasher), "flash firmware",
                ),),
            )
        return self._why_not_open()

    def ask_the_board(self, request=None):
        reason = self._refusal()
        if reason is not None:
            raise Refused(reason)
        try:
            return self.handshake()
        except serial.SerialException as error:
            raise Refused(self._lead_failed(error)) from error

    def blink_the_led(self, request=None):
        reason = self._refusal()
        if reason is not None:
            raise Refused(reason)
        try:
            handler = self._open()
            try:
                said = self._ask(handler, "b")
            finally:
                handler.close()
        except serial.SerialException as error:
            raise Refused(self._lead_failed(error)) from error
        if said != "blink fast":
            raise Refused(self._not_taken(said, "b"))
        self._blinked_at = time()
        self._led_seen = None
        return self._led_instruction()

    def _exchange(self, command):
        """One command to the board: (what it said, None), or (None, the
        page's line saying why nothing was said)."""
        reason = self._refusal()
        if reason is not None:
            return None, Reason(f"refused: {reason}", getattr(reason, "steps", ()))
        try:
            handler = self._open()
            try:
                return self._ask(handler, command), None
            finally:
                handler.close()
        except serial.SerialException as error:
            return None, self._lead_failed(error)

    def _send(self, command, expected):
        """One command to the board; None if it took, else the page's line."""
        said, failed = self._exchange(command)
        if failed is not None:
            return failed
        if said != expected:
            return self._not_taken(said, command)
        return None

    def _not_taken(self, said, command):
        """An answer that is not the one this command gets: an older
        teensy_check, which this page can replace."""
        return Reason(
            f"the board did not take the command - it said {said!r}. If "
            f"that lists no '{command.split()[0]}', it runs an older "
            "teensy_check: press 'flash firmware'",
            refusal.teensy_old_firmware_steps(self._flasher, self, "the same press"),
        )

    def _recorded(self, key, command):
        def press(request=None):
            try:
                said = command()
            except Refused as refused:
                # Kept as well as raised: the page it raises to is left
                # with `back`, and this is what stays drawn after.
                self._last_press = (key, f"refused: {refused}", time())
                raise
            self._last_press = (key, said, time())
            return said

        return press

    def _last_press_reading(self):
        key, said, at = self._last_press
        when = datetime.fromtimestamp(at).strftime("%H:%M:%S")
        return f"{key} ({when}): {said}"

    # --- a body's NeoPixels and light sensor ------------------------------

    def _hold_data(self, number, body):
        def hold(request=None):
            failed = self._send(f"d {number}", f"data {number} high")
            if failed is not None:
                raise Refused(failed)
            self._data_held = (body, time())
            self._ring = None
            return self._data_reading()

        return hold

    def _next_pixel(self, number, body):
        def light(request=None):
            count = sketch.pixel_counts()[number - 1]
            k = self._pixel_cursor.get(body, 0) % count + 1
            failed = self._send(f"p {number} {k}", f"pixel {number} {k}")
            if failed is not None:
                raise Refused(failed)
            self._pixel_cursor[body] = k
            self._pixel_alone = (body, k, time())
            self._ring = None
            return self._pixel_reading()

        return light

    def _pixel_reading(self):
        body, k, at = self._pixel_alone
        left = sketch.pixel_hold_seconds() - (time() - at)
        lit = (
            f"pixel {k} of {body} alone, dim white, for {left:.0f} s more"
            if left > 0
            else f"pixel {k} of {body} was lit alone; it is dark again"
        )
        return (
            f"{lit}. Pixel 1 is the one nearest the lead. The right pixel, "
            "white: the data reached it through every pixel before it. Pixel "
            f"{k} dark, or another one lit, or not white: the data is lost or "
            f"garbled before pixel {k} - between pixel {k - 1} and pixel {k} "
            "if the one before passed (its DOUT, the joint or wire to the "
            "next DIN, or that pixel's 5 V and GND)"
            if k > 1
            else f"{lit}. Pixel 1 is the one nearest the lead. It, white "
            "and alone: the data reaches the strip. Then press again for "
            "pixel 2, and so on until one is wrong"
        )

    def _data_reading(self):
        body, at = self._data_held
        number = BODIES.index(body)
        left = sketch.data_hold_seconds() - (time() - at)
        if left <= 0:
            return f"{body}'s data line was held high; it is low again"
        return (
            f"{body}'s data line held high for {left:.0f} s more. Meter it to "
            "GND, from the Teensy outwards: Teensy pin "
            f"{sketch.pixel_pins()[number]} about 3.3 V; the adapter's "
            "translator output and the backplane's 330R about 5 V; then the "
            "body connector's data pin, the harness's data conductor at the "
            "body end, and the strip's DIN (the first pixel's input, its "
            "arrow pointing away from the lead). The first point that reads "
            "0 V is past the break. 5 V all the way to DIN and still no "
            "light: the first pixel, or the strip's 5 V and GND at its end"
        )

    def _light_ring(self, number, body):
        def light(request=None):
            failed = self._send(f"p {number}", f"pixels {number}")
            if failed is not None:
                raise Refused(failed)
            self._ring = (body, time())
            self._ring_seen = None
            return self._ring_instruction()

        return light

    def light_the_females(self, lit):
        """The three females' strips together (`p f`) or every line dark
        (`p 0`). None if the board took it, else the page's line. For
        `test females together`, which blinks them by calling this in
        turn; not a press of its own."""
        if lit:
            return self._send("p f", "pixels females")
        return self._send("p 0", "pixels off")

    def light_the_males(self, lit):
        """Both males together, body lines and bar up-rings (`p m`,
        firmware 8), or every line dark (`p 0`). For `test males
        together`, as `light_the_females` is for the females."""
        if lit:
            return self._send("p m", "pixels males")
        return self._send("p 0", "pixels off")

    def light_the_pair(self, female, male, lit):
        """One female and one male, his bar up-ring with him (`p a <f>
        <m>`, firmware 10, body numbers; held lit five minutes), or every
        line dark. For `test bar origin`: the pair the bar brings face to
        face at its origin."""
        if lit:
            f, m = BODIES.index(female) + 1, BODIES.index(male) + 1
            return self._send(f"p a {f} {m}", f"pixels pair {f} {m}")
        return self._send("p 0", "pixels off")

    def rings_off(self, request=None):
        failed = self._send("p 0", "pixels off")
        if failed is not None:
            raise Refused(failed)
        self._data_held = None
        self._pixel_cursor = {}
        self._pixel_alone = None
        return "every body's NeoPixels are dark and every data line low"

    def _ring_was(self, seen):
        def record(request=None):
            if self._ring is None:
                return "no NeoPixels have been lit yet - press 'light <body>'s NeoPixels'"
            self._ring_seen = seen
            return self._ring_reading()

        return record

    def read_the_light_sensors(self, request=None):
        said, failed = self._exchange("s")
        if failed is not None:
            raise Refused(failed)
        counts = sketch.parse_sensors(said)
        if counts is None:
            raise Refused(self._not_taken(said, "s"))
        self._sensor_reads = (self._sensor_reads + [(time(), counts)])[-2:]
        return "read - see 'light sensor' below; read again after changing its light"

    def _ring_instruction(self):
        body, _ = self._ring
        number = BODIES.index(body)
        return (
            f"look at {body} now: every pixel on {body}'s NeoPixel line "
            f"({sketch.pixel_counts()[number]}) dim white for "
            f"{sketch.pixel_hold_seconds():.0f} s, then dark. Then press "
            f"'{RING_LIT}' or '{RING_DARK}'"
        )

    def _ring_reading(self):
        if self._ring is None:
            return "not checked yet"
        if self._ring_seen is None:
            return self._ring_instruction()
        body, _ = self._ring
        number = BODIES.index(body)
        if self._ring_seen:
            return (
                f"{body}'s NeoPixels seen lit - Teensy pin "
                f"{sketch.pixel_pins()[number]}, its translator, the 330R, "
                "the harness and the strip work"
            )
        return (
            f"{body}'s NeoPixels stayed dark. A lone first pixel lit "
            "(often green) is a strip getting noise, not data. With the "
            "rack's 5 V in range: "
            f"Teensy pin {sketch.pixel_pins()[number]} through the adapter's "
            "translator and the backplane's 330R to the body connector, "
            "then the harness's data line and the strip's 5 V and GND at the "
            f"body: press '{data_link(body)}' and meter it. Only the "
            "first pixels lit: a broken pixel stops the "
            "chain after it"
        )

    def _sensor_readings(self):
        """(label, text) per photosensor, once one has been read."""
        if not self._sensor_reads:
            return [("light sensors", "not read yet")]
        found = []
        at, counts = self._sensor_reads[-1]
        before = self._sensor_reads[0][1] if len(self._sensor_reads) == 2 else None
        when = datetime.fromtimestamp(at).strftime("%H:%M:%S")
        for index, name in enumerate(sketch.SENSOR_NAMES):
            volts = sketch.sensor_volts(counts[index])
            text = f"{volts:.2f} V (count {counts[index]}, {when})"
            if before is not None:
                change = volts - sketch.sensor_volts(before[index])
                text += f", {change:+.2f} V since the read before"
                if abs(counts[index] - before[index]) <= UNCHANGED_COUNTS:
                    text += " - unchanged"
            found.append((f"light sensor {name}", text))
        return found

    def light_the_tone_leds(self, request=None):
        failed = self._send("l", "tone leds")
        if failed is not None:
            raise Refused(failed)
        self._tones_at = time()
        self._tones_seen = None
        self._held = None
        return self._tones_instruction()

    def _tones_were(self, seen):
        def record(request=None):
            if self._tones_at is None:
                return (
                    "the tone LEDs have not been lit yet - press 'light the "
                    "tone LEDs' or 'start'"
                )
            self._tones_seen = seen
            return self._tones_reading()

        return record

    def _hold(self, slot):
        def hold(request=None):
            failed = self._send(f"l {slot}", f"tone led {slot}")
            if failed is not None:
                raise Refused(failed)
            self._held = (slot, time())
            return self._held_reading()

        return hold

    def _play(self, number, body):
        def play(request=None):
            hz = sketch.speaker_hz()[number - 1]
            failed = self._send(f"t {number}", f"tone {number} {hz}")
            if failed is not None:
                raise Refused(failed)
            self._played = (body, hz, time())
            self._held = None
            return self._speaker_reading()

        return play

    def _speaker_reading(self):
        body, hz, at = self._played
        slot = BODIES.index(body) + 1
        left = sketch.speaker_seconds() - (time() - at)
        if left > 0:
            return (
                f"{body} playing now, {hz} Hz for {left:.0f} s more: TONE "
                f"{slot} half-lit, and {body}'s speaker should sound. Write "
                "in the note what was heard"
            )
        return (
            f"{body} played {hz} Hz for {sketch.speaker_seconds():.0f} s. "
            f"Nothing heard with TONE {slot} lit: the jumper on JV{slot}, "
            f"the harness, {body}'s amplifier and its supply, the speaker. "
            f"TONE {slot} dark too: the adapter's side"
        )

    def _led_was(self, seen):
        def record(request=None):
            if self._blinked_at is None:
                return "nothing has blinked yet - press 'blink the led' or 'start'"
            self._led_seen = seen
            return self._led_reading()

        return record

    def _led_instruction(self):
        return (
            f"look at the Teensy now: its small orange LED should flicker "
            f"fast for {sketch.blink_fast_seconds():.0f} seconds, then go "
            "back to a slow blink. Then press 'the LED blinked' or 'the LED "
            "did not blink'"
        )

    def _tones_instruction(self):
        return (
            f"look at the backplane's yellow TONE LEDs now: TONE 1 to TONE 5 "
            f"light one at a time, {sketch.tone_step_seconds():.0f} s each, "
            f"then all five for {sketch.tone_all_seconds():.0f} s, then go "
            "dark. Then press 'the tone LEDs lit 1 to 5' or 'a tone LED "
            "stayed dark'"
        )

    def _tones_reading(self):
        if self._tones_at is None:
            return "not checked yet"
        if self._tones_seen is None:
            return self._tones_instruction()
        if self._tones_seen:
            return (
                "seen, in order - the five tone pins, the adapter's "
                "translators and the backplane's TONE LEDs work"
            )
        return (
            "a slot stayed dark. With MEGA 5V lit: that slot's translator "
            "channel on the adapter (U1 drives TONE 1-4, U2 TONE 5), its "
            "solder joints, its 1.5 K or the LED. All five dark: the "
            "translators' supply or the adapter's seating. Out of order: "
            "a swapped line. Press 'hold TONE n' for a dark one and meter "
            "its TONE n test pin to GND"
        )

    def _held_reading(self):
        slot, at = self._held
        left = sketch.tone_hold_seconds() - (time() - at)
        if left <= 0:
            return f"TONE {slot} was held; it is dark again"
        return (
            f"TONE {slot} alone, lit for {left:.0f} s more. Meter the "
            f"'TONE {slot}' test pin to GND: about 5 V with the LED dark is "
            "the LED or its 1.5 K; 0 V is the adapter's side (Teensy pin "
            f"{sketch.tone_pins()[slot - 1]}, its translator, the slot's "
            "header)"
        )

    def _led_reading(self):
        if self._blinked_at is None:
            return "not checked yet"
        if self._led_seen is None:
            return self._led_instruction()
        if self._led_seen:
            return "seen flickering - pin 13 and the LED work"
        if self._status is not None:
            return (
                "NOT seen, though the board answers - the LED or pin 13 is "
                "at fault, or the adapter plate hides it from view"
            )
        return "NOT seen, and the board does not answer - see the checks"

    # --- the run ----------------------------------------------------------

    def setup(self):
        self._checks = []
        self._outcome = None
        self._ran_at = datetime.now()
        self._led_seen = None
        self._blinked_at = None
        self._tones_seen = None
        self._tones_at = None
        self._held = None

        reason = self._why_not_open()
        if reason is not None:
            self._outcome = f"refused: {reason}"
            return
        if self._flasher.is_started:
            self._outcome = "refused: the flasher is running - wait for it"
            return

        try:
            handler = self._open()
        except serial.SerialException as error:
            self._outcome = f"could not open the lead - {error}"
            return
        try:
            self._run_checks(handler)
        except serial.SerialException as error:
            self._outcome = f"the lead failed during the check - {error}"
        finally:
            handler.close()

    def _run_checks(self, handler):
        started = monotonic()
        first = self._read_status(handler)
        found = [checks.answers(first, sketch.firmware_version(), sketch.board_name())]
        self._checks = found
        if not found[0].passed:
            self._outcome = checks.overall(found)
            return

        found.append(checks.clock_speed(sketch.number(first, "f_cpu")))
        found.append(checks.temperature(sketch.number(first, "temp_c")))

        rng = Random()
        good, times = 0, []
        for index in range(checks.ECHO_ROUNDS):
            if self._stop_event.is_set():
                break
            text = f"e {index:03d} {rng.getrandbits(160):040x}"
            sent_at = monotonic()
            back = self._ask(handler, text)
            times.append((monotonic() - sent_at) * 1000)
            good += back == text
        found.append(checks.echo(len(times), good, times))

        second = self._read_status(handler)
        ended = monotonic()
        board_ms = None
        if second is not None:
            before = sketch.number(first, "uptime_ms")
            after = sketch.number(second, "uptime_ms")
            if before is not None and after is not None:
                board_ms = after - before
        found.append(checks.clock_keeps_time(board_ms, (ended - started) * 1000))

        if self._ask(handler, "b") == "blink fast":
            self._blinked_at = time()
        if self._ask(handler, "l") == "tone leds":
            self._tones_at = time()

        self._checks = found
        self._outcome = checks.overall(found)

    def loop(self):
        # One pass, all of it in setup(). Nothing to poll.
        self.stop()

    def setdown(self):
        pass

    # --- the page ---------------------------------------------------------

    @property
    def snapshot_children(self):
        children = {
            self._com_port.name: self._com_port,
            self._flasher.name: self._flasher,
            "ask the board": self._commands["ask the board"],
            "blink the led": self._commands["blink the led"],
        }
        if self._blinked_at is not None:
            children["the LED blinked"] = self._commands["the LED blinked"]
            children["the LED did not blink"] = self._commands["the LED did not blink"]
        children["light the tone LEDs"] = self._commands["light the tone LEDs"]
        if self._tones_at is not None:
            for key in ("the tone LEDs lit 1 to 5", "a tone LED stayed dark"):
                children[key] = self._commands[key]
            for slot in range(1, len(sketch.tone_pins()) + 1):
                children[hold_link(slot)] = self._commands[hold_link(slot)]
        for body in BODIES:
            children[speaker_link(body)] = self._commands[speaker_link(body)]
        for body in BODIES:
            children[ring_link(body)] = self._commands[ring_link(body)]
        children[RINGS_OFF] = self._commands[RINGS_OFF]
        if self._ring is not None:
            children[RING_LIT] = self._commands[RING_LIT]
            children[RING_DARK] = self._commands[RING_DARK]
        for body in BODIES:
            children[data_link(body)] = self._commands[data_link(body)]
        for body in BODIES:
            children[next_pixel_link(body)] = self._commands[next_pixel_link(body)]
        children[READ_SENSORS] = self._commands[READ_SENSORS]
        children[self._recorder.name] = self._recorder
        for microphone in self._microphones:
            children[microphone.name] = microphone
        for sweep in self._sweeps:
            children[sweep.name] = sweep
        for run in self._patterns:
            children[run.name] = run
        # A step not yet done offers its `done`; one just pressed is still
        # drawn (so the press visibly took) but has nothing left to press.
        steps = first_run.visible(self._first_run_done, time())
        for key, _, left in steps:
            if left is None:
                link = first_run.done_link(key)
                children[link] = self._done_links[link]
        if len(steps) < len(first_run.STEPS):
            children[SHOW_STEPS_AGAIN] = self._done_links[SHOW_STEPS_AGAIN]
        return self._with_scenarios(children)

    # --- from a guide's step ---------------------------------------------
    # `installation PCB solution 2` re-runs this check after mounting, from
    # its own step page: these presses, and `readings()`. The port picker
    # and the flasher stay here.

    GUIDE_PRESSES = (
        "start",
        "ask the board",
        "the tone LEDs lit 1 to 5",
        "a tone LED stayed dark",
        *(speaker_link(body) for body in BODIES),
        *(ring_link(body) for body in BODIES),
        RINGS_OFF,
        RING_LIT,
        RING_DARK,
        *(data_link(body) for body in BODIES),
        *(next_pixel_link(body) for body in BODIES),
        READ_SENSORS,
        START_RECORDING,
        STOP_RECORDING,
        *(link for body in MICROPHONE_BODIES for link in (
            f"start recording {body}'s microphone",
            f"start recording {body}'s microphone, the tone from this computer",
            f"stop recording {body}'s microphone",
            f"add the last run of {body}'s microphone to git",
        )),
        *(link for voice, body in VOICES_ON_MICROPHONES for link in guide_links(body, voice)),
        *(link for pitches in PITCH_SETS for male in SWEEP_MALES for link in sweep_links(male, pitches)),
        *(link for male in PATTERN_MALES for link in pattern_links(male)),
    )

    def _microphone_links(self):
        """{guide press: (recorder, what it does)}."""
        links = {}
        for microphone in self._microphones:
            links[microphone.start_link] = (microphone, "start")
            if microphone.offers_the_computer_s_tone:
                links[microphone.computer_start_link] = (microphone, "start from the computer")
            links[microphone.stop_link] = (microphone, "stop")
            links[microphone.guide_add_link] = (microphone, "add")
        for sweep in self._sweeps:
            links[sweep.start_link] = (sweep, "start")
            links[sweep.stop_link] = (sweep, "stop")
            links[sweep.guide_add_link] = (sweep, "add sweep")
        for run in self._patterns:
            links[run.start_link] = (run, "start")
            links[run.stop_link] = (run, "stop")
            links[run.guide_add_link] = (run, "add patterns")
        return links

    def offered_presses(self):
        """Which of GUIDE_PRESSES make sense now, as this page offers them."""
        if self._recorder.is_started:
            return (STOP_RECORDING,)
        for microphone in [*self._microphones, *self._sweeps, *self._patterns]:
            if microphone.is_started:
                return (microphone.stop_link,)
        if self.is_started:
            return ()
        offered = ["start", "ask the board"]
        if self._tones_at is not None:
            offered += ["the tone LEDs lit 1 to 5", "a tone LED stayed dark"]
        offered += [speaker_link(body) for body in BODIES]
        offered += [ring_link(body) for body in BODIES] + [RINGS_OFF]
        if self._ring is not None:
            offered += [RING_LIT, RING_DARK]
        offered += [data_link(body) for body in BODIES]
        offered += [next_pixel_link(body) for body in BODIES]
        offered.append(READ_SENSORS)
        offered.append(START_RECORDING)
        for link, (_, does) in self._microphone_links().items():
            if does != "stop":
                offered.append(link)
        return tuple(offered)

    def pictures(self, presses=()):
        """(label, svg) for a guide's step: the last recording's graphs,
        on a step that carries the recorder, once the run has ended."""
        found = []
        for microphone in self._microphones:
            if {microphone.start_link, microphone.computer_start_link} & set(presses):
                found += microphone.last_run_pictures()
        if presses and START_RECORDING not in presses:
            return found
        return self._recorder.last_run_pictures() + found

    def press(self, name):
        if name not in self.GUIDE_PRESSES:
            return f"refused: {name!r} is not offered to a guide"
        if name == "start":
            return self.start_command()
        if name == START_RECORDING:
            return self._recorder.start_command()
        if name == STOP_RECORDING:
            # Not stop_command: that joins, and the loop may be waiting
            # out a read's timeout. It ends within a second by itself.
            return self._recorder.stop()
        microphone, does = self._microphone_links().get(name, (None, None))
        if does == "start":
            return microphone.start_command()
        if does == "start from the computer":
            return microphone.start_with_the_computer_s_tone()
        if does == "stop":
            return microphone.stop()
        if does == "add":
            return microphone.add_the_last_run_to_git()
        if does == "add sweep":
            return microphone.add_the_last_sweep_to_git()
        if does == "add patterns":
            return microphone.add_the_last_run_to_git()
        return self[name]()

    def readings(self):
        """The check's state and its last run, as (label, text): drawn on
        this page and on a guide's step."""
        found = []
        reason = self._why_not_open()
        found.append(("can talk", "yes" if reason is None else f"no - {reason}"))
        found.append(("firmware", self.board_verdict))
        if self._last_press is not None:
            found.append(("last press", self._last_press_reading()))
        if self.is_started:
            found.append(("running", "checking - refresh in a moment"))
        if self._recorder.is_started or self._recorder.has_run:
            # Live on a guide's step too: the count now and its range, so
            # the person with the torch sees the sensor answer.
            for label, text in self._recorder.readings():
                if label not in ("board", "length"):
                    found.append((f"recording: {label}", text))
        for microphone in self._microphones:
            if microphone.is_started or microphone.has_run or microphone.readings()[2:]:
                for label, text in microphone.readings():
                    if label not in ("board", "what it does"):
                        found.append((f"{microphone.what}: {label}", text))
        for sweep in self._sweeps:
            if sweep.is_started or sweep.has_run:
                for label, text in sweep.readings():
                    if label not in ("board", "what it does"):
                        found.append((f"{sweep.label}: {label}", text))
        for run in self._patterns:
            if run.is_started or run.has_run:
                for label, text in run.readings():
                    if label not in ("board", "what it does"):
                        found.append((f"{run.label}: {label}", text))
        if self._ran_at is not None:
            found.append(("last run", self._ran_at.strftime("%Y-%m-%d %H:%M:%S")))
        for check in self._checks:
            mark = "ok" if check.passed else "FAILED"
            found.append((f"check: {check.name}", f"{mark} - {check.said}"))
        found.append(("led", self._led_reading()))
        found.append(("tone leds", self._tones_reading()))
        if self._held is not None:
            found.append(("held", self._held_reading()))
        if self._played is not None:
            found.append(("speaker", self._speaker_reading()))
        found.append(("neopixels", self._ring_reading()))
        if self._data_held is not None:
            found.append(("data line", self._data_reading()))
        if self._pixel_alone is not None:
            found.append(("pixel alone", self._pixel_reading()))
        found.extend(self._sensor_readings())
        if self._outcome is not None:
            found.append(("outcome", self._outcome))
        return found

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)

        # First, because nothing below works until they are done.
        for number, (key, text, left) in enumerate(
            first_run.visible(self._first_run_done, time()), start=1
        ):
            if left is not None:
                text = f"done - hides in {left:.0f}s"
            leaf(f"before the first run {number}: {key}", text)

        leaf("port", self.com_port.chosen or "not set")
        leaf("sketch", "Source code/Arduino/teensy_check/")
        if self._status_line:
            leaf("board says", self._status_line)
        for label, text in self.readings():
            leaf(label, text)
        leaf("backplane power leds", POWER_LEDS)
        return states
