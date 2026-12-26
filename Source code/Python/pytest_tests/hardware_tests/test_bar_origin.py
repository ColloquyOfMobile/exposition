"""`test bar origin`: the bar's origin set where placed by hand, then the
bar, female1 and male1 turned to their origins and the pair lit, for a
person to see them face to face and the bar's cables slack.

The shared behaviour is held by test_females_together.py; this holds what
the bar's hooks change. Per conftest: called unbound on doubles.
"""
from types import SimpleNamespace

from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
import pytest

from colloquy.refusal import Refused
from colloquy.tests.test_bar_origin import FEMALE, LIGHT, LIGHTS_OFF, MALE, SET_ORIGIN
from colloquy.tests.test_bar_origin import TestBarOrigin as BarOrigin
from colloquy.tests.test_females_together import ADD_LOG
from colloquy.tests.test_females_together import TestFemalesTogether as Together
from colloquy.drivers.u2d2 import NoServoReply


class Axis:
    def __init__(self, name, position, log, silent=False):
        self.name = name
        self._log = log
        self._silent = silent
        self.origin = None
        self.dxl_origin = SimpleNamespace(set=self._set_origin, get=lambda: self.origin)
        self.dxl = SimpleNamespace(
            init_hardware=self._init, position=SimpleNamespace(read=lambda: position)
        )
        self.goal = None
        self.is_moving = False

    def _init(self):
        if self._silent:
            raise NoServoReply("There is no status packet")
        self._log.append(("init", self.name))

    def _set_origin(self, value):
        self._log.append(("origin", self.name))
        self.origin = value

    def turn_to_origin(self):
        self._log.append(("home", self.name))
        self.goal = 0


def fake(bar_silent=False, meeting=0):
    log = []
    bar = Axis("bar", 7000, log, silent=bar_silent)
    bar.meeting_angle = lambda male, female: meeting
    female1, female2 = Axis("female1", 100, log), Axis("female2", 200, log)
    male1, male2 = Axis("male1", 300, log), Axis("male2", 400, log)
    teensy = SimpleNamespace(said=[])
    teensy.refuses = None

    def light_the_pair(female, male, lit):
        teensy.said.append((female, male, lit))
        return teensy.refuses

    teensy.light_the_pair = light_the_pair
    node = SimpleNamespace(
        is_started=True,
        drivers=SimpleNamespace(
            is_started=False, bar=bar, females=[female1, female2], males=[male1, male2]
        ),
        _teensy=teensy,
        lines=[],
        _checked_at=0.0,
        _sways=0,
        _lit_by_press_at=None,
    )
    node._note = node.lines.append
    node._pair = lambda: BarOrigin._pair(node)
    node._axes = lambda: BarOrigin._axes(node)
    node._origin_axes = lambda: BarOrigin._origin_axes(node)
    node._light = lambda lit: BarOrigin._light(node, lit)
    node._blink = lambda lit: Together._blink(node, lit)
    node._arrived = lambda: Together._arrived(node)
    node._lit_reading = lambda: BarOrigin._lit_reading(node)
    return node, log, teensy


def test_the_pair_is_the_one_the_table_meets_at_the_bars_origin():
    from colloquy.params import DEFAULTS

    assert DEFAULTS["bar"]["interaction_origins"][MALE][FEMALE] == 0


def test_the_origin_press_sets_only_the_bar():
    node, log, _ = fake()

    said, silent = Together._set_origins(node)

    assert node.drivers.bar.origin == 7000
    assert log == [("init", "bar"), ("origin", "bar")]
    assert said == "origins kept: bar 7000"
    assert silent == []


def test_a_silent_bar_is_named_alone():
    node, _, _ = fake(bar_silent=True)
    _, silent = Together._set_origins(node)

    reason = Together._none_answered(silent, BarOrigin.servo_word)

    assert str(reason).startswith("bar did not answer (no status packet)")


def test_start_turns_the_bar_and_the_pair_to_origin_and_lights_the_pair():
    node, log, teensy = fake()

    BarOrigin.setup(node)

    assert [axis.name for axis in node._moving] == ["bar", "female1", "male1"]
    assert all(axis.goal == 0 for axis in node._moving)
    assert log.index(("init", "bar")) < log.index(("home", "bar"))
    assert teensy.said == [(FEMALE, MALE, True)]


def test_the_pair_stays_lit_and_arrival_is_said_once():
    node, _, teensy = fake()
    BarOrigin.setup(node)
    node._moving[0].is_moving = True

    node._blinked_at = 0.0
    BarOrigin.loop(node)
    assert teensy.said[-1] == (FEMALE, MALE, True)
    assert not node._at_origin

    node._moving[0].is_moving = False
    node._checked_at = 0.0
    BarOrigin.loop(node)
    assert node._at_origin
    assert sum("at origin" in line for line in node.lines) == 1


def test_stop_darkens_the_pair_and_moves_nothing():
    node, log, teensy = fake()
    BarOrigin.setup(node)
    log.clear()

    BarOrigin.setdown(node)

    assert teensy.said[-1] == (FEMALE, MALE, False)
    assert log == []


def test_the_teensy_lights_the_pair_by_body_number():
    from colloquy.tests.test_teensy import TestTeensy

    sent = []
    teensy = SimpleNamespace(_send=lambda command, expected: sent.append((command, expected)))
    TestTeensy.light_the_pair(teensy, FEMALE, MALE, True)
    TestTeensy.light_the_pair(teensy, FEMALE, MALE, False)

    assert sent == [("p a 1 4", "pixels pair 1 4"), ("p 0", "pixels off")]


def test_the_bar_step_carries_the_test():
    step = steps.STEPS[steps.KEYS.index("the bar")]

    assert step.tool == "test bar origin"
    assert set(TOOL_PRESSES[step.tool]) == {
        LIGHT, LIGHTS_OFF, SET_ORIGIN, "start", "stop", ADD_LOG,
    }
    assert f"test bar origin: {LIGHT}" in step.text
    # The lights come before the bar is turned by hand.
    assert step.text.index(LIGHT) < step.text.index("turn it by hand")
    assert f"test bar origin: {SET_ORIGIN}" in step.text
    assert "test bar origin: start" in step.text
    assert "older than 10" in step.text
    assert steps.KEYS.index("the bar") == steps.KEYS.index(steps.MALES_TOGETHER) + 1


def test_the_pair_is_lit_before_anything_moves():
    node, log, teensy = fake()

    said = BarOrigin.light_the_pair(node)

    assert teensy.said == [(FEMALE, MALE, True)]
    assert log == []  # no servo initialised or turned
    assert "nothing moved" in said
    assert "dark by themselves in 5 min" in said


def test_lights_off_darkens_the_pair():
    node, _, teensy = fake()
    BarOrigin.light_the_pair(node)

    BarOrigin.lights_off(node)

    assert teensy.said[-1] == (FEMALE, MALE, False)
    assert node._lit_by_press_at is None


def test_a_refused_light_is_raised_and_logged():
    node, _, teensy = fake()
    teensy.refuses = "the Teensy's port is not open"

    with pytest.raises(Refused):
        BarOrigin.light_the_pair(node)

    assert node._lit_by_press_at is None
    assert any("refused" in line for line in node.lines)


def test_the_teensy_holds_the_pair_for_five_minutes():
    from colloquy.tests.test_teensy import sketch

    assert sketch.pair_hold_seconds() == 300
    assert sketch.pixel_hold_seconds() == 10
