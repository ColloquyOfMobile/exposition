# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_sound_patterns/__init__.py

"""`test sound patterns`: a male sings his patterns, female2's microphone
hears them, and she lights when she reads one.

Made 2026-12-18 for the sol2 step after the five-pitch sweeps, as a copy
of `test male voices` with its recordings swapped: the bodies and the bar
are still turned **by hand**, and nothing here turns a servo.

- **`light male1`** / **`light male2`** / **`lights off`**: as in `test
  male voices`, to see which male is which while turning him in front of
  her. A run darkens them when it starts: from then on her light is her
  answer.
- **`start sending maleN's patterns to female2`** and the rest: `test
  teensy`'s runs (`test_teensy/pattern_hearing.py`, teensy_check 14): two
  silent cycles, then his three drives' patterns three times each; she is
  lit while she reads one.

The last run of each male is drawn on this page and on the step.
"""
from colloquy.ui import leaves

from ..test_male_voices import LIGHTS_OFF, MALES, TestMaleVoices, light_link
from ..test_teensy.pattern_hearing import FEMALE, PATTERN_MALES, guide_links

# `test teensy`'s presses, in step order.
PATTERN_PRESSES = tuple(link for male in PATTERN_MALES for link in guide_links(male))


class TestSoundPatterns(TestMaleVoices):
    """Lights and pattern runs for the step; nothing of its own runs."""

    GUIDE_PRESSES = (*(light_link(male) for male in MALES), LIGHTS_OFF, *PATTERN_PRESSES)

    @property
    def name(self):
        return "test sound patterns"

    def offered_presses(self):
        try:
            teensy = set(self._teensy.offered_presses())
        except Exception:  # noqa: BLE001 - a render must not raise
            return ()
        running = [press for press in PATTERN_PRESSES if press in teensy]
        if any(press.startswith("stop ") for press in running):
            return tuple(running)  # the lead is the run's
        lights = [light_link(male) for male in MALES] + [LIGHTS_OFF]
        return (*lights, *running)

    def press(self, name):
        if name in PATTERN_PRESSES:
            if name.startswith("start "):
                # The run darkens them as it starts.
                self._lit = None
            return self._teensy.press(name)
        if name not in self.GUIDE_PRESSES:
            return f"refused: {name!r} is not offered to a guide"
        return self[name]()

    def readings(self):
        """(label, text) for this page and the step. Never raises."""
        found = [("lights", self._lit_reading() or "dark, or hers while a run reads")]
        try:
            teensy = self._teensy.readings()
        except Exception as error:  # noqa: BLE001 - a render must not raise
            teensy = [("can talk", f"not read - {error}")]
        prefixes = tuple(f"patterns of {male} to {FEMALE}" for male in PATTERN_MALES)
        found += [(label, text) for label, text in teensy
                  if label.startswith(prefixes) or label in ("can talk", "firmware")]
        return found

    def pictures(self, presses=()):
        """Each male's last run, for the males the step's presses name
        (every male when they name none). Never raises."""
        males = [male for male in PATTERN_MALES if set(guide_links(male)) & set(presses)] or PATTERN_MALES
        found = []
        for male in males:
            try:
                run = self._teensy.patterns_of(male).last_run()
                title = f"{male}'s patterns on {FEMALE}'s microphone"
                picture = None if run is None else run.picture(title)
            except Exception:  # noqa: BLE001 - a render must not raise
                continue
            if picture is not None:
                found.append((f"{title}, run {run.name}", picture))
        return found

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for label, picture in self.pictures():
            states[label] = leaves.image(path, label, picture)
        return states
