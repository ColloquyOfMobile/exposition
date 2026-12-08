# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_males_together/__init__.py

"""`test males together`: the two males at once, as `test females together`
does the females, and in its shape (its hooks are all that differ).

- **`set the two origins here`**: male1 and male2 placed by hand where
  each should call zero, then this press: each initialised (torque on, so
  he holds) and his reading kept as his `dxl origin`, which has never been
  measured (0 in params until it is).
- **`start` / `stop`**: both males' NeoPixels blink together - each one's
  body line and his up-ring on the bar, the two strips his male static
  board carries (`teensy_check` 8's `p m` and `p 0` in turn) - while the
  two sway together over half their range of motion. `stop` darkens them
  and sends both to their origins; torque stays on.

The bar does not move: it is not one of the two, and nothing here starts a
male's search, the only thing that sets it wandering.
"""
from ..test_females_together import ADD_LOG, TestFemalesTogether

SET_ORIGINS = "set the two origins here"


class TestMalesTogether(TestFemalesTogether):
    scenario_names = ("males-together-test",)

    set_origins_press = SET_ORIGINS
    servo_word = "two"
    pronoun = "him"

    GUIDE_PRESSES = (SET_ORIGINS, "start", "stop", ADD_LOG)

    @property
    def name(self):
        return "test males together"

    def _bodies(self):
        return list(self.drivers.males)

    def _axes(self):
        """male1, then male2. A male has no mirror."""
        return list(self.drivers.males)

    def _light(self, lit):
        return self._teensy.light_the_males(lit)
