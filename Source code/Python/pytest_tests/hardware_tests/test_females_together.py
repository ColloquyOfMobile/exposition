"""`test females together`: six origins set where placed by hand, then the
six servos swaying over half their range while the strips blink.

Per conftest: nothing is started and no Colloquy is built - the methods are
called unbound on duck-typed doubles.
"""
from types import SimpleNamespace

from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_females_together import (
    SET_ORIGINS,
    TestFemalesTogether as Together,
    sway_amplitude,
)


class FakeDXL:
    def __init__(self, position, log):
        self.position = SimpleNamespace(read=lambda: position)
        self._log = log
        self.name = None

    def init_hardware(self):
        self._log.append(("init", self.name))


class FakeAxis:
    def __init__(self, name, position, sweep, log):
        self.name = name
        self.sweep = sweep
        self.dxl = FakeDXL(position, log)
        self.dxl.name = name
        self._log = log
        self.origin = None
        self.dxl_origin = SimpleNamespace(set=self._set_origin, get=lambda: self.origin)
        self.goal = None
        self.is_moving = False

    def _set_origin(self, value):
        self._log.append(("origin", self.name))
        self.origin = value

    def turn_to(self, degrees):
        self.goal = degrees

    def turn_to_origin(self):
        self.goal = 0


def fake(bus_open=True):
    log = []
    females = [FakeAxis(f"female{n}", 100 * n, 58.594, log) for n in (1, 2, 3)]
    mirrors = [FakeAxis(f"mirror{n}", 10 * n, 81.211, log) for n in (1, 2, 3)]
    teensy = SimpleNamespace(said=[])
    teensy.light_the_females = lambda lit: teensy.said.append(lit)
    node = SimpleNamespace(
        is_started=False,
        colloquy=SimpleNamespace(servos_can_be_commanded=bus_open),
        drivers=SimpleNamespace(is_started=False, females=[]),
        _teensy=teensy,
        _axes=lambda: females + mirrors,
        _origins_said=None,
        _set_origins=lambda: Together._set_origins(node),
        _servo_refusal=lambda: Together._servo_refusal(node),
        _turn_to_ends=lambda: Together._turn_to_ends(node),
        _sign=1,
        _sways=0,
        _lit=False,
        _blinked_at=0.0,
        _checked_at=0.0,
        _end_since=0.0,
    )
    return node, females + mirrors, log, teensy


def test_the_sway_is_half_the_range_centred_on_the_origin():
    assert sway_amplitude(58.594) == 58.594 / 4
    assert sway_amplitude(81.211) == 81.211 / 4


def test_each_of_the_six_is_initialised_before_its_origin_is_read():
    node, axes, log, _ = fake()

    said = Together.set_the_origins_here(node)

    assert [a.origin for a in axes] == [100, 200, 300, 10, 20, 30]
    for axis in axes:
        assert log.index(("init", axis.name)) < log.index(("origin", axis.name))
    assert said.startswith("origins kept")


def test_no_origin_is_set_without_the_bus():
    node, axes, log, _ = fake(bus_open=False)

    said = Together.set_the_origins_here(node)

    assert said.startswith("refused")
    assert log == []


def test_all_six_turn_back_only_once_all_six_arrived():
    node, axes, _, teensy = fake()
    Together._turn_to_ends(node)
    assert [a.goal for a in axes] == [sway_amplitude(a.sweep) for a in axes]

    axes[4].is_moving = True
    Together.loop(node)
    assert node._sign == 1

    axes[4].is_moving = False
    node._checked_at = 0.0
    Together.loop(node)
    assert node._sign == -1
    assert [a.goal for a in axes] == [-sway_amplitude(a.sweep) for a in axes]
    assert teensy.said  # the strips blinked on the way


def test_stopping_darkens_the_strips_and_sends_the_six_home():
    node, axes, _, teensy = fake()
    node._blink_said = None
    Together._turn_to_ends(node)

    Together.setdown(node)

    assert teensy.said[-1] is False
    assert all(a.goal == 0 for a in axes)


def test_the_step_carries_the_test():
    step = steps.STEPS[steps.KEYS.index("blink the females and turn them to origin")]

    assert step.tool == "test females together"
    assert set(TOOL_PRESSES[step.tool]) == {SET_ORIGINS, "start", "stop"}
    assert steps.KEYS.index(step.key) == steps.KEYS.index("check female3") + 1
