"""`test females together`: six origins set where placed by hand, then the
six servos swaying over half their range while the strips blink.

Per conftest: nothing is started and no Colloquy is built - the methods are
called unbound on duck-typed doubles.
"""
from types import SimpleNamespace

import pytest

from colloquy.refusal import Refused

from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_females_together import (
    ADD_LOG,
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
        if self.name == "mirror2" and self._log and self._log[0] == "mirror2 is mute":
            raise RuntimeError("no status packet")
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


class FakeBus:
    """`with u2d2:` as U2D2 does it: opened if closed, closed after only
    if this opened it. `refuses`: what opening raises."""

    def __init__(self, is_open, port_name=None, remembered_port=None, refuses=None):
        self.is_open = is_open
        self.port_name = port_name
        self.remembered_port = remembered_port
        self.refuses = refuses
        self.events = []
        self._opened_here = []

    def __enter__(self):
        if self.is_open:
            self._opened_here.append(False)
            return
        if self.refuses is not None:
            raise self.refuses
        self.is_open = True
        self._opened_here.append(True)
        self.events.append("open")

    def __exit__(self, *args):
        if self._opened_here.pop():
            self.is_open = False
            self.events.append("close")


def fake(bus_open=True, bus=None, simulated=False):
    log = []
    females = [FakeAxis(f"female{n}", 100 * n, 58.594, log) for n in (1, 2, 3)]
    mirrors = [FakeAxis(f"mirror{n}", 10 * n, 81.211, log) for n in (1, 2, 3)]
    teensy = SimpleNamespace(said=[])
    teensy.light_the_females = lambda lit: teensy.said.append(lit)
    node = SimpleNamespace(
        is_started=False,
        colloquy=SimpleNamespace(
            servos_can_be_commanded=bus_open,
            hardware=SimpleNamespace(
                main_pcb=SimpleNamespace(is_mounted=True),
                motors=SimpleNamespace(
                    is_plugged_in=True, were_unplugged_this_run=False, unplugged_at=""
                ),
            ),
            drivers=SimpleNamespace(
                u2d2=bus if bus is not None else FakeBus(is_open=bus_open)
            ),
            is_simulated=simulated,
        ),
        drivers=SimpleNamespace(is_started=False, females=[]),
        _teensy=teensy,
        set_origins_press=SET_ORIGINS,
        servo_word="six",
        pronoun="her",
        _bodies=lambda: [],
        _light=lambda lit: Together._light(node, lit),
        _axes=lambda: females + mirrors,
        _origin_axes=lambda: females + mirrors,
        _origins_said=None,
        _set_origins=lambda: Together._set_origins(node),
        _servo_refusal=lambda: Together._servo_refusal(node),
        _the_bus=lambda press: Together._the_bus(node, press),
        _refuse=lambda press, reason: Together._refuse(node, press, reason),
        _stop_first=lambda: Together._stop_first(node),
        _none_answered=Together._none_answered,
        _ask_the_six=lambda: Together._ask_the_six(node),
        _turn_to_ends=lambda: Together._turn_to_ends(node),
        _arrived=lambda: Together._arrived(node),
        _blink=lambda lit: Together._blink(node, lit),
        _note=lambda text: node.lines.append(text),
        lines=[],
        _moving=females + mirrors,
        _blink_said=None,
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

    with pytest.raises(Refused) as raised:
        Together.set_the_origins_here(node)

    assert "servo bus is not open" in str(raised.value)
    assert raised.value.steps
    assert node._origins_said.startswith("refused")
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
    Together._turn_to_ends(node)

    Together.setdown(node)

    assert teensy.said[-1] is False
    assert all(a.goal == 0 for a in axes)


def test_the_step_carries_the_test():
    step = steps.STEPS[steps.KEYS.index("blink the females and turn them to origin")]

    assert step.tool == "test females together"
    assert set(TOOL_PRESSES[step.tool]) == {SET_ORIGINS, "start", "stop", ADD_LOG}
    assert steps.KEYS.index(step.key) == steps.KEYS.index("check female3") + 1


def test_a_mute_servo_is_left_out_and_named_not_fatal():
    node, axes, log, _ = fake()
    log.append("mirror2 is mute")

    Together.setup(node)

    assert [a.name for a in node._moving] == [
        "female1", "female2", "female3", "mirror1", "mirror3"
    ]
    assert any("mirror2 left out" in line for line in node.lines)
    assert axes[4].goal is None  # mirror2 never commanded


def test_a_refused_start_is_written_in_the_log():
    node, _, _, _ = fake(bus_open=False)
    node.thread_errors = SimpleNamespace(errors=[], clear=lambda: None)
    node._start = lambda: Together._start(node)

    with pytest.raises(Refused) as raised:
        Together.start_command(node)

    assert node.lines == [f"start: refused: {raised.value}"]


def test_the_log_press_appends_the_log_to_the_steps_note():
    from colloquy.tests.installation_sol2 import StepNode

    saved = []
    step = steps.STEPS[steps.KEYS.index("blink the females and turn them to origin")]
    node = SimpleNamespace(
        _step=step,
        _entry=lambda: SimpleNamespace(note="Not working."),
        save=saved.append,
    )
    tool = SimpleNamespace(log_text=lambda: "09:50:01 start: refused: nope")

    StepNode.add_the_log(node, tool)

    assert saved[0].startswith("Not working.\n\ntest females together log, ")
    assert saved[0].endswith("09:50:01 start: refused: nope")


def test_with_no_servo_answering_nothing_counts_as_a_sway():
    """2026-12-08, 10:06: the servo supply off, all six silent - and the
    log said 'stopped after 77 sways'."""
    node, axes, log, teensy = fake()
    for axis in axes:
        def mute():
            raise RuntimeError("[TxRxResult] There is no status packet!")
        axis.dxl.init_hardware = mute

    Together.setup(node)
    for _ in range(5):
        node._checked_at = 0.0
        node._blinked_at = 0.0
        Together.loop(node)

    assert node._sways == 0
    assert any("servo supply on J7" in line for line in node.lines)
    assert any("no servo answered" in line for line in node.lines)
    assert teensy.said  # the strips still blink


def test_the_first_teensy_answer_is_logged_even_when_it_took():
    node, _, _, _ = fake()

    Together.setup(node)
    Together.loop(node)
    Together.loop(node)

    assert [line for line in node.lines if line.startswith("teensy")] == ["teensy: took it"]


# --- 2026-12-08, 10:06: the servo supply on J7 off, so all six silent ----


def silence(axes):
    from colloquy.drivers.u2d2 import NoServoReply

    def mute(name):
        def read():
            raise NoServoReply(f"{name} did not answer - There is no status packet")
        return read

    for axis in axes:
        axis.dxl.position = SimpleNamespace(read=mute(axis.name))
        axis.dxl.init_hardware = mute(axis.name)


def test_six_silent_servos_refuse_the_start_with_the_supply_first():
    from threading import Event

    node, axes, _, _ = fake()
    silence(axes)
    started = []
    node._shutdown = Event()
    node.thread_errors = SimpleNamespace(errors=[], clear=lambda: None)
    node.start = lambda started_by=None: started.append(True)
    node._start = lambda: Together._start(node)

    with pytest.raises(Refused) as raised:
        Together.start_command(node)

    assert started == []  # refused before any thread, not a sway of nothing
    assert "not one of the six" in str(raised.value)
    assert "J7" in raised.value.steps[0].text
    assert "mirror3" in raised.value.steps[1].text
    assert node.lines[-1].startswith("start: refused: not one of the six")


def test_one_servo_answering_is_enough_to_start():
    from threading import Event

    node, axes, _, _ = fake()
    silence(axes[1:])
    started = []
    node._shutdown = Event()
    node.thread_errors = SimpleNamespace(errors=[], clear=lambda: None)
    node.start = lambda started_by=None: started.append(True)

    assert Together._start(node) == "started"
    assert started == [True]


def test_six_silent_servos_refuse_the_origins_but_keep_what_was_found():
    node, axes, _, _ = fake()
    silence(axes)

    with pytest.raises(Refused) as raised:
        Together.set_the_origins_here(node)

    assert "J7" in raised.value.steps[0].text
    assert node._origins_said.startswith("refused: not one of the six")
    assert any("FAILED" in line for line in node.lines)
    assert [axis.origin for axis in axes] == [None] * 6


# --- 2026-12-08, 10:28: the laptop's own restart left the bus closed, and
# the press refused instead of opening it on the lead it remembers.


def closed_bus(**facts):
    from colloquy.drivers.com_port import SIMULATED_U2D2_PORT

    facts.setdefault("remembered_port", SIMULATED_U2D2_PORT)
    return FakeBus(is_open=False, **facts)


def test_a_closed_bus_on_a_remembered_lead_is_opened_for_the_press_then_closed():
    bus = closed_bus()
    node, axes, _, _ = fake(bus_open=False, bus=bus, simulated=True)

    said = Together.set_the_origins_here(node)

    assert said.startswith("origins kept")
    assert [a.origin for a in axes] == [100, 200, 300, 10, 20, 30]
    assert bus.events == ["open", "close"]


def test_a_bus_already_open_is_left_open():
    bus = FakeBus(is_open=True)
    node, _, _, _ = fake(bus=bus)

    Together.set_the_origins_here(node)

    assert bus.events == [] and bus.is_open


def test_the_start_asks_the_six_on_a_bus_it_opens():
    from threading import Event

    bus = closed_bus()
    node, _, _, _ = fake(bus_open=False, bus=bus, simulated=True)
    started = []
    node._shutdown = Event()
    node.thread_errors = SimpleNamespace(errors=[], clear=lambda: None)
    node.start = lambda started_by=None: started.append(True)

    assert Together._start(node) == "started"
    assert started == [True]
    assert bus.events == ["open", "close"]  # the sway holds its own


def test_a_bus_that_will_not_open_is_refused_and_logged_with_its_steps():
    from colloquy.drivers.u2d2 import ServoPortAbsent
    from colloquy.refusal import Step

    bus = closed_bus(refuses=ServoPortAbsent("COM4 is not here", (Step("Plug it in."),)))
    node, axes, _, _ = fake(bus_open=False, bus=bus, simulated=True)

    with pytest.raises(Refused) as raised:
        Together.set_the_origins_here(node)

    assert "COM4 is not here" in str(raised.value)
    assert raised.value.steps[0].text == "Plug it in."
    assert node.lines == [f"{SET_ORIGINS}: refused: COM4 is not here"]
    assert [a.origin for a in axes] == [None] * 6


def test_a_closed_bus_is_not_opened_to_draw_the_page():
    bus = closed_bus()
    node, _, _, _ = fake(bus_open=False, bus=bus, simulated=True)
    node.log_text = lambda: ""

    found = dict(Together.readings(node))

    assert "opens for a press" in found["servos"]
    assert bus.events == []


def test_the_sway_holds_the_bus_for_its_run():
    assert Together.uses_the_servo_bus is True


def test_leaving_the_step_stops_a_running_sway_and_says_why():
    """2026-12-10: a sway started from a step went on after the guide had
    moved to another one."""
    node, _, _, _ = fake()
    stopped = []
    node.stop = lambda: stopped.append(True)
    node._stop_without_joining = lambda why: Together._stop_without_joining(node, why)

    Together.leave_the_step(node, "the guide left 'x'")
    assert stopped == [] and node.lines == []

    node.is_started = True
    Together.leave_the_step(node, "the guide left 'x'")
    assert stopped == [True]
    assert node.lines == ["stopped: the guide left 'x'"]
