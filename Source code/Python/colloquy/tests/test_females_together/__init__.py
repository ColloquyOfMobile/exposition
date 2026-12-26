# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_females_together/__init__.py

"""`test females together`: the three females and their mirrors at once.

Two things, both pressed from the sol2 step that carries it:

- **`set the six origins here`**: the six servos of the females (three
  bodies, three mirrors) placed by hand where each should call zero, then
  this press: each is initialised (extended position mode, torque on, so
  it holds where it was put) and its present reading kept as its `dxl
  origin`. Initialised *first*, so the origin is read in the mode every
  later move is written in. This press is the asking that a mirror's torque
  waits for (`drivers/mirror/`).
- **`start` / `stop`**: every female's strip blinks, all three together
  (`teensy_check`'s `p f` and `p 0` in turn), while the six servos sway
  together over half their range of motion - a quarter of each one's
  `motion range` either side of its origin - each pair of ends reached by
  all six before any turns back. `stop` darkens the strips and sends the
  six to their origins; torque stays on.

The NeoPixels go through `test teensy`'s lead (one board, one lead), the
servos through the U2D2: a blink the Teensy refuses is shown and the sway
goes on, and a servo that does not answer is left out of the sway and
named, not allowed to stop the other five.

**Nothing it does is silent.** A tree command's answer is thrown away
(`ui/tree.update`) and a thread's errors are drawn only on its own page,
so a refused or failed start looked like nothing at all from the step
(2026-12-08). A refusal is now raised (`colloquy/refusal.py`), so the
press lands on a page saying what went wrong and the steps that fix it -
the bus not open, the motors noted out, the piece running, or not one of
the six answering (`start` asks them before it starts: that was the
servo supply on J7). Every press, every servo left out, every change in
what the Teensy says and every error also goes into `log`, drawn on the
step, and `add the log to the note` puts it in the step's note - the one
thing that travels from the laptop through git.
"""
from collections import deque
from contextlib import contextmanager
from datetime import datetime
from time import time

from colloquy import refusal
from colloquy.base_thread import BaseThread
from colloquy.drivers.u2d2 import NoServoReply
from colloquy.refusal import Reason, Refused, Step
from colloquy.ui import leaves

SET_ORIGINS = "set the six origins here"
# Handled by the guide's step, which owns the note: see installation_sol2.
ADD_LOG = "add the log to the note"
# Lines kept, newest last.
LOG_LINES = 60
# Not an answer: what `_blink` compares the first one against, so it is logged.
FIRST_BLINK = object()

# Half a second lit, half dark.
BLINK_SECONDS = 0.5
# Of each servo's range of motion, how much the sway covers.
SHARE_OF_RANGE = 0.5
# Six servos read twice each: not on every 10 ms tick.
MOTION_CHECK_SECONDS = 0.2
# Ends not reached by then (a jammed body, a mirror that fouls): turn back.
END_TIMEOUT = 30


# What the bus says when a servo is silent. All six at once (2026-12-08,
# 10:06) was the servo supply off, not six broken servos.
NO_REPLY = "There is no status packet"


def failure(error):
    """A servo's error as the log gives it, with what to check when it is silent."""
    text = repr(error)
    if NO_REPLY in text:
        return f"no reply - is the servo supply on J7 switched on? ({text})"
    return text


def sway_amplitude(motion_range):
    """Degrees either side of the origin: half the range, centred."""
    return motion_range * SHARE_OF_RANGE / 2


class TestFemalesTogether(BaseThread):
    """Also the shape of `test males together`, which changes only what
    the hooks below say: which servos, which bodies must be idle, which
    strips blink, and the words."""

    uses_the_servo_bus = True  # holds the bus for its run (BaseThread.run)

    scenario_names = ("females-together-test",)

    set_origins_press = SET_ORIGINS
    servo_word = "six"
    pronoun = "her"

    GUIDE_PRESSES = (SET_ORIGINS, "start", "stop", ADD_LOG)

    def __init__(self, owner, teensy):
        super().__init__(owner=owner)
        self._teensy = teensy
        self[self.set_origins_press] = self.set_the_origins_here

        self._lines = deque(maxlen=LOG_LINES)
        self._origins_said = None  # what the last origin press found
        self._blink_said = None    # the Teensy's last refusal, or None
        self._moving = []          # the axes that answered at start
        self._lit = False
        self._blinked_at = 0.0
        self._sign = 1
        self._end_since = 0.0
        self._checked_at = 0.0
        self._sways = 0

    @property
    def name(self):
        return "test females together"

    # --- the log ------------------------------------------------------

    def _note(self, text):
        """One line in the log drawn on the step, and in the thread log."""
        stamp = datetime.now().strftime("%H:%M:%S")
        self._lines.append(f"{stamp} {text}")
        try:
            self.log(text)
        except Exception:  # noqa: BLE001 - the page's log is the one that matters
            pass

    def log_text(self):
        """The log as the note gets it, errors included. Never raises."""
        lines = list(self._lines)
        try:
            for error in self.thread_errors.errors:
                lines.append(f"error: {getattr(error, 'error', error)!r}")
        except Exception:  # noqa: BLE001
            pass
        return "\n".join(lines) if lines else "(nothing logged yet)"

    # --- the servos -----------------------------------------------------

    def _bodies(self):
        """The bodies that must not be driven while this runs."""
        return list(self.drivers.females)

    def _axes(self):
        """The three females, then their three mirrors."""
        females = list(self.drivers.females)
        return females + [female.mirror for female in females]

    def _origin_axes(self):
        """The servos the origin press sets: all of `_axes` here."""
        return self._axes()

    def _light(self, lit):
        """The strips lit or dark, through `test teensy`'s lead: None if
        the board took it, else what it said."""
        return self._teensy.light_the_females(lit)

    def _servo_refusal(self):
        """Why the servos may not be commanded now, as a `Reason`, or None."""
        # A press opens the bus for itself (`_the_bus`), and the sway holds
        # it for its run (`uses_the_servo_bus`): only what would stop the
        # bus opening is a refusal, not its being closed.
        bus = refusal.servo_bus_refusal(self.colloquy, opens_itself=True)
        if bus is not None:
            return bus
        if self.drivers.is_started:
            return Reason(
                "the piece is running - stop 'drivers' first",
                (refusal.press(self.drivers, "stop", "Stop the piece:"),),
            )
        for body in self._bodies():
            if body.is_started or body.turn_back_and_forth.is_started:
                return Reason(
                    f"{body.name} is being driven - stop {self.pronoun} first",
                    (refusal.press(body, "stop", f"Stop {body.name}:"),),
                )
        return None

    @contextmanager
    def _the_bus(self, press):
        """The servo bus open for one press: opened if it was closed (on
        the remembered lead), closed after only if this opened it. A bus
        that will not open is logged, then raised."""
        u2d2 = self.colloquy.drivers.u2d2
        try:
            u2d2.__enter__()
        except Refused as refused:
            self._refuse(press, Reason(str(refused), refused.steps))
        except Exception as error:
            self._note(f"{press}: the servo bus would not open: {error!r}")
            raise
        try:
            yield
        finally:
            u2d2.__exit__(None, None, None)

    def _refuse(self, press, reason):
        """Log it, keep it, and raise it for the failed-command page."""
        self._note(f"{press}: refused: {reason}")
        if press == self.set_origins_press:
            self._origins_said = f"refused: {reason}"
        raise Refused(reason)

    def _stop_first(self):
        return Reason(
            "the sway is running - press 'stop' first",
            (refusal.press(self, "stop", "Stop the sway:"),),
        )

    def set_the_origins_here(self, request=None):
        press = self.set_origins_press
        if self.is_started:
            self._refuse(press, self._stop_first())
        reason = self._servo_refusal()
        if reason is not None:
            self._refuse(press, reason)
        with self._the_bus(press):
            said, silent = self._set_origins()
        self._origins_said = said
        self._note(f"{press}: {said}")
        if silent and len(silent) == len(self._origin_axes()):
            self._refuse(press, self._none_answered(silent, self.servo_word))
        return said

    def _set_origins(self):
        """(what the page says, the axes that did not answer at all)."""
        found = []
        silent = []
        for axis in self._origin_axes():
            try:
                axis.dxl.init_hardware()
                position = axis.dxl.position.read()
                axis.dxl_origin.set(position)
                found.append(f"{axis.name} {position}")
            except Exception as error:  # noqa: BLE001 - one servo must not stop the rest
                found.append(f"{axis.name} FAILED ({failure(error)})")
                if isinstance(error, NoServoReply):
                    silent.append(axis)
        return "origins kept: " + ", ".join(found), silent

    @staticmethod
    def _none_answered(silent, word="six"):
        names = [axis.name for axis in silent]
        ids = [getattr(axis.dxl, "_id", "?") for axis in silent]
        if len(silent) == 1:
            sentence = (
                f"{names[0]} did not answer (no status packet) - the bus is "
                "open, so it is its supply, its chain or its id"
            )
        else:
            sentence = (
                f"not one of the {word} servos answered (no status packet) - the bus "
                "is open, so it is their supply, their chain or their ids"
            )
        return Reason(
            sentence,
            refusal.no_servo_reply_steps(names, ids),
        )

    def _ask_the_six(self):
        """Raise when not one of the six answers, before anything starts.

        One that answers is enough to go on: the sway leaves the silent
        ones out and names them in the log. Six silent at once was the
        servo supply on J7 (2026-12-08), and that started a sway of
        nothing that looked like a press that did nothing.
        """
        silent = []
        for axis in self._axes():
            try:
                axis.dxl.position.read()
            except NoServoReply:
                silent.append(axis)
                continue
            except Refused:
                raise
            except Exception:  # noqa: BLE001 - not silence: setup names it
                return
            return
        if silent:
            raise Refused(self._none_answered(silent, self.servo_word))

    # --- start / stop -------------------------------------------------

    def start_command(self, request=None):
        said = self._start()
        self._note(f"start: {said}")
        return said

    def _start(self):
        if self.is_started:
            return "already running"
        reason = self._servo_refusal()
        if reason is not None:
            self._refuse("start", reason)
        if self._shutdown.is_set():
            self._refuse("start", Reason(
                "the installation was stopped (EMERGENCY STOP or shutdown) - restart it",
                (Step("Restart the server; nothing homes on the way:", "/restart", "restart"),),
            ))
        with self._the_bus("start"):
            try:
                self._ask_the_six()
            except Refused as refused:
                self._refuse("start", Reason(str(refused), refused.steps))
        # Pressing start again is the deliberate act that clears the last
        # run's errors; they stay in the log.
        for error in self.thread_errors.errors:
            self._note(f"error of the last run: {getattr(error, 'error', error)!r}")
        self.thread_errors.clear()
        self.start(started_by=None)
        return "started"

    def setup(self):
        self._sways = 0
        self._lit = False
        self._blinked_at = 0.0
        self._blink_said = FIRST_BLINK
        # A mirror is not initialised at startup, and after a restart
        # nothing has asked for its torque since the origins were set.
        # One that does not answer is left out, not allowed to stop the rest.
        self._moving = []
        for axis in self._axes():
            try:
                axis.dxl.init_hardware()
            except Exception as error:  # noqa: BLE001
                self._note(f"{axis.name} left out: {failure(error)}")
                continue
            self._moving.append(axis)
        names = ", ".join(axis.name for axis in self._moving) or "none"
        self._note(f"swaying: {names}")
        if not self._moving:
            self._note(
                "no servo answered, so nothing sways - the strips still blink. "
                "Press stop, check the servo supply, then start again"
            )
        self._sign = 1
        self._turn_to_ends()

    def _turn_to_ends(self):
        for axis in list(self._moving):
            try:
                axis.turn_to(self._sign * sway_amplitude(axis.sweep))
            except Exception as error:  # noqa: BLE001
                self._note(f"{axis.name} left out: {failure(error)}")
                self._moving.remove(axis)
        self._end_since = time()

    def _blink(self, lit):
        """Logs the first answer, then only a change: a blink that works
        once a second must not fill the log."""
        said = self._light(lit)
        if said != self._blink_said:
            self._note(f"teensy: {said or 'took it'}")
        self._blink_said = said

    def _arrived(self):
        for axis in list(self._moving):
            try:
                if axis.is_moving:
                    return False
            except Exception as error:  # noqa: BLE001
                self._note(f"{axis.name} left out: {failure(error)}")
                self._moving.remove(axis)
        return True

    def loop(self):
        now = time()
        if now - self._blinked_at >= BLINK_SECONDS:
            self._blinked_at = now
            self._lit = not self._lit
            self._blink(self._lit)
        if now - self._checked_at < MOTION_CHECK_SECONDS:
            return
        self._checked_at = now
        timed_out = now - self._end_since > END_TIMEOUT
        if not self._moving:
            return
        if self._arrived() or timed_out:
            if timed_out:
                self._note("an end not reached in time - turning back anyway")
            self._sign = -self._sign
            self._sways += 1
            self._turn_to_ends()

    def setdown(self):
        self._lit = False
        try:
            self._blink(False)
        except Exception as error:  # noqa: BLE001 - the servos still go home
            self._note(f"could not darken the strips: {error!r}")
        for axis in self._moving:
            try:
                axis.turn_to_origin()
            except Exception as error:  # noqa: BLE001
                self._note(f"{axis.name} not sent home: {error!r}")
        self._note(f"stopped after {self._sways} sways; sent to origin")

    def stop_command(self, request=None):
        self._note("stop pressed")
        super().stop_command()

    # --- for a guide's step -------------------------------------------

    def offered_presses(self):
        if self.is_started:
            return ("stop", ADD_LOG)
        return (self.set_origins_press, "start", ADD_LOG)

    def press(self, name):
        if name not in self.GUIDE_PRESSES or name == ADD_LOG:
            return f"refused: {name!r} is not offered to a guide"
        if name == "start":
            return self.start_command()
        if name == "stop":
            return self._stop_without_joining("stop pressed")
        return self[name]()

    def _stop_without_joining(self, why):
        # Not stop_command: that joins, and setdown homes every servo.
        self._note(why)
        self.stop()
        return f"stopping: the strips go dark and the {self.servo_word} turn to origin"

    def leave_the_step(self, why):
        """The guide moved to another step: a run started from the step
        stops, as if `stop` were pressed, and the log says why."""
        if self.is_started:
            self._stop_without_joining(f"stopped: {why}")

    def readings(self):
        """(label, text) for this page and a guide's step. Never raises."""
        found = [("running", "yes" if self.is_started else "no")]
        if self._origins_said:
            found.append(("origins", self._origins_said))
        if self.is_started:
            moving = ", ".join(axis.name for axis in self._moving) or "none"
            found.append(("swaying", moving))
            found.append(("sways", str(self._sways)))
            found.append(("strips", "lit" if self._lit else "dark"))
        if self._blink_said and self._blink_said is not FIRST_BLINK:
            found.append(("teensy", self._blink_said))
        found.append(("log", self.log_text()))
        try:
            reason = self._servo_refusal()
            if reason is not None:
                found.append(("servos", "not read - " + reason))
                return found
            if not self.colloquy.drivers.u2d2.is_open:
                # Not opened just to draw a page: the live stream redraws
                # every few seconds, and each read would open the port.
                found.append(("servos", "not read - the bus opens for a press, and for the sway"))
                return found
            axes = self._axes()
        except Exception:  # noqa: BLE001 - a render must not raise
            return found
        for axis in axes:
            found.append((axis.name, self._axis_reading(axis)))
        return found

    @staticmethod
    def _axis_reading(axis):
        try:
            amplitude = sway_amplitude(axis.sweep)
            return (
                f"origin {axis.dxl_origin.get()}, angle {axis.angle.get():.1f}"
                f"\N{DEGREE SIGN}, sways \u00b1{amplitude:.1f}\N{DEGREE SIGN}"
            )
        except Exception as error:  # noqa: BLE001 - a render must not raise
            return f"not read - {error}"

    @property
    def snapshot_children(self):
        return self._with_scenarios({})

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        if not self.is_started:
            states["start"] = self.start_command
            states[self.set_origins_press] = self.set_the_origins_here
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            if label == "log":
                states["log"] = leaves.pre(path, "log", text)
            else:
                leaf(label, text)
        return states
