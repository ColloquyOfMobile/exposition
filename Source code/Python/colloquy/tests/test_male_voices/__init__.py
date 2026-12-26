# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_male_voices/__init__.py

"""`test male voices`: each male's voice heard on female2's microphone,
the two face to face.

Made 2026-12-17, once female2's own voice had been heard on her
microphone in the room ('back in the room: hear female2'). Her holder is
then mounted where it stays, and each male is brought in front of her
**by hand** (the person's choice, 2026-12-17: nothing here turns a
servo). So this is not a thread, only presses through `test teensy`'s
lead:

- **`light male1`** / **`light male2`**: female2 and that male lit dim
  white together, his up-ring on the bar with him (`teensy_check` 10's
  `p a 2 <m>`, held `PAIR_HOLD_MS`, five minutes), so the person sees
  which male is which while turning them. `lights off` darkens them.
- **`start recording maleN's voice on female2's microphone`** and the
  rest: `test teensy`'s recorders (`VOICES_ON_MICROPHONES`): the male's
  pitch, 3 s every 6 s for a minute, heard on female2's microphone and
  judged at his pitch.

Light first, then record: a recording holds the lead for its minute.
"""
from time import time

from colloquy.base import Base
from colloquy.refusal import Refused
from colloquy.ui import leaves

from ..test_teensy import sketch
from ..test_teensy.microphone_recording import VOICES_ON_MICROPHONES, guide_links

FEMALE = "female2"
MALES = tuple(voice for voice, body in VOICES_ON_MICROPHONES if body == FEMALE)
LIGHTS_OFF = "lights off"


def light_link(male):
    return f"light {male}"


# The recorders' presses, as `test teensy` names them, in step order.
RECORDING_PRESSES = tuple(link for male in MALES for link in guide_links(FEMALE, male))


class TestMaleVoices(Base):
    """Lights and recordings for the step; nothing of its own runs."""

    GUIDE_PRESSES = (*(light_link(male) for male in MALES), LIGHTS_OFF, *RECORDING_PRESSES)

    # Its group lists which of its tests are running (`TestGroup`) and
    # asks every one: this one never runs, the recorders are the Teensy's.
    is_started = False

    def __init__(self, owner, teensy):
        super().__init__(owner=owner)
        self._teensy = teensy
        self._lit = None  # (male, when) while a light press holds them
        for male in MALES:
            self[light_link(male)] = self._lighter(male)
        self[LIGHTS_OFF] = self.lights_off

    @property
    def name(self):
        return "test male voices"

    # --- the lights -----------------------------------------------------

    def _lighter(self, male):
        def light(request=None):
            return self.light(male)

        return light

    def light(self, male):
        """female2 and this male lit, his bar up-ring with him; nothing
        moves."""
        said = self._teensy.light_the_pair(FEMALE, male, True)
        if said is not None:
            raise Refused(said)
        self._lit = (male, time())
        return self._lit_reading()

    def lights_off(self, request=None):
        said = self._teensy.light_the_pair(FEMALE, None, False)
        self._lit = None
        if said is not None:
            raise Refused(said)
        return "dark"

    def _lit_reading(self):
        """Who is lit now, or None. Never raises."""
        if self._lit is None:
            return None
        male, at = self._lit
        try:
            left = sketch.pair_hold_seconds() - (time() - at)
        except Exception:  # noqa: BLE001 - a render must not raise
            return f"{FEMALE} and {male} lit"
        if left <= 0:
            return f"{FEMALE} and {male} were lit; dark again - press '{light_link(male)}' for more"
        return (
            f"{FEMALE} and {male} lit, his up-ring on the bar with him; dark by "
            f"themselves in {left / 60:.0f} min ({left:.0f} s)"
        )

    # --- for a guide's step -------------------------------------------

    def offered_presses(self):
        try:
            teensy = set(self._teensy.offered_presses())
        except Exception:  # noqa: BLE001 - a render must not raise
            return ()
        recording = [press for press in RECORDING_PRESSES if press in teensy]
        if any(press.startswith("stop recording") for press in recording):
            return tuple(recording)  # the lead is the recorder's
        lights = [light_link(male) for male in MALES] + [LIGHTS_OFF]
        return (*lights, *recording)

    def press(self, name):
        if name in RECORDING_PRESSES:
            return self._teensy.press(name)
        if name not in self.GUIDE_PRESSES:
            return f"refused: {name!r} is not offered to a guide"
        return self[name]()

    def readings(self):
        """(label, text) for this page and the step. Never raises."""
        found = []
        lit = self._lit_reading()
        found.append(("lights", lit or "dark"))
        try:
            teensy = self._teensy.readings()
        except Exception as error:  # noqa: BLE001 - a render must not raise
            teensy = [("can talk", f"not read - {error}")]
        prefixes = tuple(f"{male}'s voice on {FEMALE}'s microphone" for male in MALES)
        found += [(label, text) for label, text in teensy
                  if label.startswith(prefixes) or label == "can talk"]
        return found

    def pictures(self, presses=()):
        try:
            return self._teensy.pictures(presses)
        except Exception:  # noqa: BLE001 - a render must not raise
            return []

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        for label, text in self.readings():
            leaf(label, text)
        for name in self.offered_presses():
            if name in self:
                states[name] = self[name]
        return states
