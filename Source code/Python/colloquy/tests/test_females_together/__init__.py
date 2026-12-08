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
goes on.
"""
from time import time

from colloquy.base_thread import BaseThread
from colloquy.ui import leaves

SET_ORIGINS = "set the six origins here"

# Half a second lit, half dark.
BLINK_SECONDS = 0.5
# Of each servo's range of motion, how much the sway covers.
SHARE_OF_RANGE = 0.5
# Six servos read twice each: not on every 10 ms tick.
MOTION_CHECK_SECONDS = 0.2
# Ends not reached by then (a jammed body, a mirror that fouls): turn back.
END_TIMEOUT = 30


def sway_amplitude(motion_range):
    """Degrees either side of the origin: half the range, centred."""
    return motion_range * SHARE_OF_RANGE / 2


class TestFemalesTogether(BaseThread):
    scenario_names = ("females-together-test",)

    GUIDE_PRESSES = (SET_ORIGINS, "start", "stop")

    def __init__(self, owner, teensy):
        super().__init__(owner=owner)
        self._teensy = teensy
        self[SET_ORIGINS] = self.set_the_origins_here

        self._origins_said = None  # what the last origin press found
        self._blink_said = None    # the Teensy's last refusal, or None
        self._lit = False
        self._blinked_at = 0.0
        self._sign = 1
        self._end_since = 0.0
        self._checked_at = 0.0
        self._sways = 0

    @property
    def name(self):
        return "test females together"

    # --- the six ------------------------------------------------------

    def _axes(self):
        """The three females, then their three mirrors."""
        females = list(self.drivers.females)
        return females + [female.mirror for female in females]

    def _servo_refusal(self):
        if not self.colloquy.servos_can_be_commanded:
            return (
                "the servo bus is not open - pick the U2D2 under 'drivers > "
                "u2d2 > com port', or 'the motors are back' on 'hardware > "
                "motors'"
            )
        if self.drivers.is_started:
            return "the piece is running - stop 'drivers' first"
        for female in self.drivers.females:
            if female.is_started or female.turn_back_and_forth.is_started:
                return f"{female.name} is being driven - stop her first"
        return None

    def set_the_origins_here(self, request=None):
        if self.is_started:
            said = "refused: the sway is running - press 'stop' first"
        else:
            said = self._servo_refusal()
            said = f"refused: {said}" if said else self._set_origins()
        self._origins_said = said
        return said

    def _set_origins(self):
        found = []
        for axis in self._axes():
            try:
                axis.dxl.init_hardware()
                position = axis.dxl.position.read()
                axis.dxl_origin.set(position)
                found.append(f"{axis.name} {position}")
            except Exception as error:  # noqa: BLE001 - one servo must not stop the rest
                found.append(f"{axis.name} FAILED ({error})")
        return "origins kept: " + ", ".join(found)

    # --- start / stop -------------------------------------------------

    def start_command(self, request=None):
        refusal = self._servo_refusal()
        if refusal is not None:
            return f"refused: {refusal}"
        self.start(started_by=None)
        return "swaying and blinking - press 'stop' to end"

    def setup(self):
        self._sways = 0
        self._lit = False
        self._blinked_at = 0.0
        self._blink_said = None
        # A mirror is not initialised at startup, and after a restart
        # nothing has asked for its torque since the origins were set.
        for axis in self._axes():
            axis.dxl.init_hardware()
        self._sign = 1
        self._turn_to_ends()

    def _turn_to_ends(self):
        for axis in self._axes():
            axis.turn_to(self._sign * sway_amplitude(axis.sweep))
        self._end_since = time()

    def loop(self):
        now = time()
        if now - self._blinked_at >= BLINK_SECONDS:
            self._blinked_at = now
            self._lit = not self._lit
            self._blink_said = self._teensy.light_the_females(self._lit)
        if now - self._checked_at < MOTION_CHECK_SECONDS:
            return
        self._checked_at = now
        arrived = not any(axis.is_moving for axis in self._axes())
        if arrived or now - self._end_since > END_TIMEOUT:
            self._sign = -self._sign
            self._sways += 1
            self._turn_to_ends()

    def setdown(self):
        self._lit = False
        try:
            self._blink_said = self._teensy.light_the_females(False)
        except Exception as error:  # noqa: BLE001 - the servos still go home
            self._blink_said = f"could not darken the strips - {error}"
        for axis in self._axes():
            axis.turn_to_origin()

    # --- for a guide's step -------------------------------------------

    def offered_presses(self):
        if self.is_started:
            return ("stop",)
        return (SET_ORIGINS, "start")

    def press(self, name):
        if name not in self.GUIDE_PRESSES:
            return f"refused: {name!r} is not offered to a guide"
        if name == "start":
            return self.start_command()
        if name == "stop":
            # Not stop_command: that joins, and setdown homes six servos.
            self.stop()
            return "stopping: the strips go dark and the six turn to origin"
        return self[name]()

    def readings(self):
        """(label, text) for this page and a guide's step. Never raises."""
        found = [("running", "yes" if self.is_started else "no")]
        if self._origins_said:
            found.append(("origins", self._origins_said))
        if self.is_started:
            found.append(("sways", str(self._sways)))
            found.append(("strips", "lit" if self._lit else "dark"))
        if self._blink_said:
            found.append(("teensy", self._blink_said))
        try:
            if not self.colloquy.servos_can_be_commanded:
                found.append(("servos", "not read - " + self._servo_refusal()))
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
                f"\N{DEGREE SIGN}, sways ±{amplitude:.1f}\N{DEGREE SIGN}"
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
            states[SET_ORIGINS] = self.set_the_origins_here
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            leaf(label, text)
        return states
