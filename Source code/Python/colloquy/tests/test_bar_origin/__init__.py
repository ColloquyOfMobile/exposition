# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_bar_origin/__init__.py

"""`test bar origin`: the bar's origin set where it was placed by hand, then
checked by eye, in `test females together`'s shape (its log, its refusals,
its bus handling).

- **`light female1 and male1`** / **`lights off`**: the pair lit before
  anything is turned, nothing moved, so the bar can be turned by hand
  towards two bodies that can be seen. `teensy_check` 10 holds them lit
  for `PAIR_HOLD_MS` (five minutes), then they go dark by themselves.
- **`set the bar's origin here`**: the bar turned by hand, torque off, to
  where it should call zero, then this press: it is initialised (torque
  on, so it holds) and its reading kept as its `dxl origin`.
- **`start` / `stop`**: the check. The bar, female1 and male1 turn to
  their origins and the two are lit together, male1's up-ring on the bar
  with him (`teensy_check` 10's `p a 1 4`), steady until `stop`. The
  calibration table has male1 meet female1 at the bar's origin (its 0),
  so a person sees the two face to face, and the bar's cables not wound
  up by the turn there. `stop` darkens them; everything stays where it
  is, torque on.

Nothing sways: the bar travels 2.4 servo turns, and the one move this
makes is to the origin just set.
"""
from time import time

from colloquy.refusal import Refused

from ..test_females_together import ADD_LOG, FIRST_BLINK, TestFemalesTogether, failure
from ..test_teensy import sketch

SET_ORIGIN = "set the bar's origin here"
LIGHT = "light female1 and male1"
LIGHTS_OFF = "lights off"
# The pair the bar's origin brings face to face, by the calibration table
# (`interaction_origins`: male1 meets female1 at 0).
FEMALE = "female1"
MALE = "male1"
# teensy_check holds a lit line for PIXEL_HOLD_MS (10 s): lit again well before.
RELIGHT_SECONDS = 4


class TestBarOrigin(TestFemalesTogether):
    scenario_names = ("bar-origin-test",)

    set_origins_press = SET_ORIGIN
    servo_word = "three"
    pronoun = "it"

    GUIDE_PRESSES = (LIGHT, LIGHTS_OFF, SET_ORIGIN, "start", "stop", ADD_LOG)

    _at_origin = False  # every servo of the run has arrived
    _lit_by_press_at = None  # when `light female1 and male1` lit them

    def __init__(self, owner, teensy):
        super().__init__(owner=owner, teensy=teensy)
        self[LIGHT] = self.light_the_pair
        self[LIGHTS_OFF] = self.lights_off

    @property
    def name(self):
        return "test bar origin"

    def _pair(self):
        female = next(f for f in self.drivers.females if f.name == FEMALE)
        male = next(m for m in self.drivers.males if m.name == MALE)
        return female, male

    def _bodies(self):
        return [self.drivers.bar, *self._pair()]

    def _axes(self):
        """The bar first, then the pair it brings face to face."""
        return [self.drivers.bar, *self._pair()]

    def _origin_axes(self):
        """Only the bar: the pair's origins are their own steps'."""
        return [self.drivers.bar]

    def _light(self, lit):
        return self._teensy.light_the_pair(FEMALE, MALE, lit)

    # --- the pair lit, nothing moved ----------------------------------

    def light_the_pair(self, request=None):
        """female1 and male1 lit, his bar ring with him; nothing moves."""
        said = self._light(True)
        if said is not None:
            self._note(f"{LIGHT}: refused: {said}")
            raise Refused(said)
        self._lit_by_press_at = time()
        self._note(f"{LIGHT}: lit, nothing moved")
        return self._lit_reading()

    def lights_off(self, request=None):
        said = self._light(False)
        self._lit_by_press_at = None
        if said is not None:
            self._note(f"{LIGHTS_OFF}: refused: {said}")
            raise Refused(said)
        self._note(f"{LIGHTS_OFF}: dark")
        return "dark"

    def _lit_reading(self):
        """What the pair lit by the press is doing now, or None."""
        if self._lit_by_press_at is None:
            return None
        try:
            left = sketch.pair_hold_seconds() - (time() - self._lit_by_press_at)
        except Exception:  # noqa: BLE001 - a render must not raise
            return f"{FEMALE} and {MALE} lit"
        if left <= 0:
            return f"{FEMALE} and {MALE} were lit; dark again - press '{LIGHT}' for more"
        return (
            f"{FEMALE} and {MALE} lit, his ring on the bar with him, nothing "
            f"moved; dark by themselves in {left / 60:.0f} min ({left:.0f} s)"
        )

    def offered_presses(self):
        if self.is_started:
            return ("stop", ADD_LOG)
        return (LIGHT, LIGHTS_OFF, SET_ORIGIN, "start", ADD_LOG)

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        if not self.is_started:
            states[LIGHT] = self.light_the_pair
            states[LIGHTS_OFF] = self.lights_off
        return states

    # --- start / stop -------------------------------------------------

    def setup(self):
        self._sways = 0
        self._blink_said = FIRST_BLINK
        self._at_origin = False
        self._moving = []
        for axis in self._axes():
            try:
                axis.dxl.init_hardware()
                axis.turn_to_origin()
            except Exception as error:  # noqa: BLE001 - one servo must not stop the rest
                self._note(f"{axis.name} left out: {failure(error)}")
                continue
            self._moving.append(axis)
        names = ", ".join(axis.name for axis in self._moving) or "none"
        self._note(f"turning to origin: {names}")
        if not self._moving:
            self._note(
                "no servo answered, so nothing turns - the pair is still lit. "
                "Press stop, check the servo supply, then start again"
            )
        self._lit = True
        self._blinked_at = time()
        self._blink(True)

    def loop(self):
        now = time()
        if now - self._blinked_at >= RELIGHT_SECONDS:
            self._blinked_at = now
            self._blink(True)
        if self._at_origin or now - self._checked_at < 0.2:
            return
        self._checked_at = now
        if self._moving and self._arrived():
            self._at_origin = True
            self._note(
                "at origin: " + ", ".join(axis.name for axis in self._moving)
                + f" - is {MALE} facing {FEMALE}, and is every cable on the bar slack?"
            )

    def setdown(self):
        self._lit = False
        self._lit_by_press_at = None
        try:
            self._blink(False)
        except Exception as error:  # noqa: BLE001
            self._note(f"could not darken the pair: {error!r}")
        self._note("stopped; everything stays at its origin, torque on")

    # --- readings -----------------------------------------------------

    def readings(self):
        """As the shape's, without the sway's, with the table's word on
        where the pair meet. Never raises."""
        found = [
            (label, text)
            for label, text in super().readings()
            if label not in ("swaying", "sways", "strips")
        ]
        lit = None if self.is_started else self._lit_reading()
        if lit:
            found.insert(1, ("pair", lit))
        if self.is_started:
            found.insert(1, ("pair", f"{FEMALE} and {MALE} lit" if self._lit else "dark"))
            found.insert(2, ("at origin", "yes" if self._at_origin else "turning"))
        try:
            meeting = self.drivers.bar.meeting_angle(MALE, FEMALE)
            if meeting:
                found.append((
                    "table",
                    f"the calibration table has {MALE} meet {FEMALE} at "
                    f"{meeting}\N{DEGREE SIGN} of the bar, not at its origin",
                ))
        except Exception:  # noqa: BLE001 - a render must not raise
            pass
        return found

    @staticmethod
    def _axis_reading(axis):
        try:
            return (
                f"origin {axis.dxl_origin.get()}, "
                f"angle {axis.angle.get():.1f}\N{DEGREE SIGN}"
            )
        except Exception as error:  # noqa: BLE001 - a render must not raise
            return f"not read - {error}"
