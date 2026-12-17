# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_male_voices/__init__.py

"""`test male voices`: each male's voice heard on female2's microphone,
the two face to face, in `test females together`'s shape (its log, its
refusals, its bus handling).

Made 2026-12-17, once female2's own voice had been heard on her
microphone in the room ('back in the room: hear female2'). Her holder is
then mounted where it stays, and each male is brought in front of her:

- **`turn male1 in front of female2`** / **`turn male2 ...`**: female2
  and that male turn to their origins and the bar to where the
  calibration table has the two meet (`Bar.set_male_in_front_of_female`,
  `interaction_origins`). The run ends by itself once all three have
  arrived, or after `ARRIVAL_TIMEOUT`; nothing turns back, torque stays
  on. `stop` ends it early, everything where it is.
- **`start recording maleN's voice on female2's microphone`** and the
  rest: `test teensy`'s recorders (`VOICES_ON_MICROPHONES`), forwarded
  through its lead: the male's pitch, 3 s every 6 s for a minute, heard
  on female2's microphone and judged at his pitch.

The table's female2 entries are the ones TJ's model disagrees with (the
males swapped, `simulation > top view`): whether the right male ended in
front of her is for the person to see, and to write in the note.
"""
from time import time

from colloquy.refusal import Reason, Refused, Step

from ..test_females_together import ADD_LOG, TestFemalesTogether, failure
from ..test_teensy.microphone_recording import VOICES_ON_MICROPHONES, guide_links

FEMALE = "female2"
MALES = tuple(voice for voice, body in VOICES_ON_MICROPHONES if body == FEMALE)
# A full bar crossing takes ~32 s (CLAUDE.md, HOMING_TIMEOUT's reason).
ARRIVAL_TIMEOUT = 60
MOTION_CHECK_SECONDS = 0.2


def turn_link(male):
    return f"turn {male} in front of {FEMALE}"


# The recorders' presses, as `test teensy` names them, in step order.
RECORDING_PRESSES = tuple(link for male in MALES for link in guide_links(FEMALE, male))


class TestMaleVoices(TestFemalesTogether):
    scenario_names = ("male-voices-test",)

    servo_word = "three"
    pronoun = "him"

    GUIDE_PRESSES = (
        *(turn_link(male) for male in MALES),
        "stop",
        *RECORDING_PRESSES,
        ADD_LOG,
    )

    _male = None  # the male the last turn brought, or None
    _arrived_at = None  # when all three were there

    def __init__(self, owner, teensy):
        super().__init__(owner=owner, teensy=teensy)
        # Nothing here sets an origin: the bodies' and the bar's are
        # their own steps'.
        self._dict.pop(self.set_origins_press, None)
        self._started_at = 0.0
        for male in MALES:
            self[turn_link(male)] = self._turner(male)

    @property
    def name(self):
        return "test male voices"

    # --- which servos ---------------------------------------------------

    def _female(self):
        return next(f for f in self.drivers.females if f.name == FEMALE)

    def _male_named(self, name):
        return next(m for m in self.drivers.males if m.name == name)

    def _bodies(self):
        """Nothing that turns here may be driven meanwhile."""
        return [self.drivers.bar, self._female(), *(self._male_named(m) for m in MALES)]

    def _axes(self):
        """The bar, female2 and the male being turned to her; both males
        before any turn (what the page reads)."""
        males = [self._male] if self._male else list(MALES)
        return [self.drivers.bar, self._female(), *(self._male_named(m) for m in males)]

    def _light(self, lit):
        return None  # nothing lit: the Teensy's lead is the recorder's

    # --- turning ------------------------------------------------------

    def _turner(self, male):
        def turn(request=None):
            return self.turn(male)

        return turn

    def turn(self, male):
        press = turn_link(male)
        if self.is_started:
            self._refuse(press, Reason(
                f"{self._male} is still being turned - wait, or press 'stop'",
                (Step("It ends by itself once all three have arrived."),),
            ))
        self._male = male
        said = self._start()
        self._note(f"{press}: {said}")
        return said

    def start_command(self, request=None):
        """No bare `start`: which male is the question."""
        raise Refused(Reason(
            "say which male to turn in front of female2",
            tuple(Step(f"Press '{turn_link(male)}'.") for male in MALES),
        ))

    def meeting(self):
        """Where the table has the turned male meet female2, in degrees of
        the bar, or None."""
        if self._male is None:
            return None
        return self.drivers.bar.meeting_angle(self._male, FEMALE)

    def setup(self):
        self._arrived_at = None
        self._started_at = time()
        self._checked_at = 0.0
        self._moving = []
        bar = self.drivers.bar
        moves = (
            (bar, lambda: bar.set_male_in_front_of_female(self._male, FEMALE)),
            (self._female(), self._female().turn_to_origin),
            (self._male_named(self._male), self._male_named(self._male).turn_to_origin),
        )
        for axis, move in moves:
            try:
                axis.dxl.init_hardware()
                move()
            except Exception as error:  # noqa: BLE001 - one servo must not stop the rest
                self._note(f"{axis.name} left out: {failure(error)}")
                continue
            self._moving.append(axis)
        self._note(
            f"turning {self._male} in front of {FEMALE}: the bar to "
            f"{self.meeting()}\N{DEGREE SIGN}, {FEMALE} and {self._male} to their origins "
            f"({', '.join(axis.name for axis in self._moving) or 'none answered'})"
        )
        if not self._moving:
            self.stop()

    def loop(self):
        now = time()
        if now - self._checked_at < MOTION_CHECK_SECONDS:
            return
        self._checked_at = now
        if self._arrived():
            self._arrived_at = now
            self._note(
                f"arrived: is {self._male} in front of {FEMALE}, his speaker "
                "facing her microphone? Write it in the note"
            )
            self.stop()
        elif now - self._started_at > ARRIVAL_TIMEOUT:
            self._note(f"not all arrived after {ARRIVAL_TIMEOUT} s - left where they are")
            self.stop()

    def setdown(self):
        if self._arrived_at is None:
            self._note("stopped; everything stays where it is, torque on")

    def _stop_without_joining(self, why):
        self._note(why)
        self.stop()
        return "stopping: everything stays where it is, torque on"

    # --- for a guide's step -------------------------------------------

    def offered_presses(self):
        if self.is_started:
            return ("stop", ADD_LOG)
        try:
            recording = set(self._teensy.offered_presses())
        except Exception:  # noqa: BLE001 - a render must not raise
            recording = set()
        offered = [turn_link(male) for male in MALES]
        offered += [press for press in RECORDING_PRESSES if press in recording]
        return (*offered, ADD_LOG)

    def press(self, name):
        if name in RECORDING_PRESSES:
            return self._teensy.press(name)
        if name not in self.GUIDE_PRESSES or name == ADD_LOG:
            return f"refused: {name!r} is not offered to a guide"
        if name == "stop":
            return self._stop_without_joining("stop pressed")
        return self[name]()

    def readings(self):
        """The turn, the servos, then the recorders' state. Never raises."""
        found = [
            (label, text)
            for label, text in super().readings()
            if label not in ("swaying", "sways", "strips")
        ]
        if self._male is not None:
            where = "turning" if self.is_started else "last turned"
            found.insert(1, (where, (
                f"{self._male} in front of {FEMALE}: the table has them meet at "
                f"{self.meeting()}\N{DEGREE SIGN} of the bar"
            )))
        try:
            teensy = self._teensy.readings()
        except Exception as error:  # noqa: BLE001 - a render must not raise
            teensy = [("teensy", f"not read - {error}")]
        prefixes = tuple(f"{male}'s voice on {FEMALE}'s microphone" for male in MALES)
        found += [(label, text) for label, text in teensy
                  if label.startswith(prefixes) or label == "can talk"]
        return found

    def pictures(self, presses=()):
        try:
            return self._teensy.pictures(presses)
        except Exception:  # noqa: BLE001 - a render must not raise
            return []

    @staticmethod
    def _axis_reading(axis):
        try:
            return (
                f"origin {axis.dxl_origin.get()}, "
                f"angle {axis.angle.get():.1f}\N{DEGREE SIGN}"
            )
        except Exception as error:  # noqa: BLE001 - a render must not raise
            return f"not read - {error}"

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        states.pop("start", None)
        states.pop(self.set_origins_press, None)
        if not self.is_started:
            for male in MALES:
                states[turn_link(male)] = self[turn_link(male)]
        return states
