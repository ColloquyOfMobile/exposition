# -*- coding: utf-8 -*-
# Source code/Python/pytest_tests/test_refusal.py

"""A press that reaches hardware and cannot go on lands on a page that
says what went wrong and the steps that fix it, in order, each press
linked (colloquy/refusal.py).

2026-12-08: `test females together > start`, pressed from the sol2 step,
did "nothing" - the servo bus was not open, then the servo supply on J7
was off. Both answers were returned by the command, and a command's
answer is thrown away (`ui/tree.update`), so both were in a log only.

Per conftest: no Colloquy, nothing started; doubles and unbound calls.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest

from colloquy import refusal
from colloquy.drivers.arduino import Arduino
from colloquy.drivers.arduino.boards import Board
from colloquy.drivers.arduino.errors import ArduinoError
from colloquy.drivers.com_port import SIMULATED_ARDUINO_PORT, SIMULATED_U2D2_PORT
from colloquy.drivers.u2d2 import U2D2, U2D2Error, NoServoPort, NoServoReply, ServoPortAbsent
from colloquy.refusal import Reason, Refused, Step
from colloquy.server2 import remedies
from colloquy.server2.wsgi2 import WSGI2
from colloquy.tests.installation_sol2 import StepNode
from colloquy.ui import tree
from colloquy.ui.tree import CommandFailed
from colloquy.ui.wsgi import MockWSGI

MEGA = Board("COM6", "Arduino Mega 2560 (R3)", True, 0x2341, 0x0042, "A1")
FTDI = Board("COM4", "FTDI FT232R - the U2D2 is an FTDI device", False, 0x0403, 0x6001, "B2")


def linked(error):
    """(label, href) of every step that is a press."""
    return [(step.label, step.href) for step in error.steps if step.href]


# --- the type ----------------------------------------------------------------


def test_a_reason_is_still_the_sentence_every_reading_draws():
    reason = Reason("no port chosen", (Step("plug it in"),))

    assert reason == "no port chosen"
    assert f"no - {reason}" == "no - no port chosen"
    assert Refused(reason).steps == (Step("plug it in"),)


def test_a_plain_sentence_is_refused_with_no_steps():
    error = Refused("the check is running")

    assert str(error) == "the check is running"
    assert error.steps == ()
    assert error.steps_html() == ""


def test_a_refusal_is_still_caught_where_runtime_errors_were():
    """Every `except RuntimeError` written before this still catches it."""
    assert issubclass(Refused, RuntimeError)
    assert issubclass(NoServoPort, U2D2Error) and issubclass(NoServoPort, Refused)
    assert issubclass(NoServoReply, U2D2Error) and issubclass(NoServoReply, Refused)


def test_the_steps_are_an_ordered_list_with_each_press_linked_and_escaped():
    html = refusal.steps_html((
        Step("Switch on the servo supply on J7."),
        Step("Pick <it>:", "/app/drivers/u2d2/com%20port", "com port"),
    ))

    assert html.index("<ol>") < html.index("J7") < html.index("com port")
    assert '<a href="/app/drivers/u2d2/com%20port"><strong>com port</strong></a>' in html
    assert "Pick &lt;it&gt;:" in html


def test_a_node_without_a_path_gives_no_link_rather_than_raising():
    assert refusal.href_of(object()) is None
    assert refusal.where_of(object()) == "its page"
    node = SimpleNamespace(path=Path("tests/manual tests/test teensy"))
    assert refusal.href_of(node) == "/app/tests/manual%20tests/test%20teensy"


# --- the servo bus, most basic fact first --------------------------------------


def bus(**facts):
    defaults = dict(
        pcb_mounted=True, motors_plugged_in=True, unplugged_this_run=False,
        unplugged_at=None, port="COM4", found_devices=["COM4", "COM6"],
        found_labels=[FTDI.label, MEGA.label], stand_in=None,
    )
    defaults.update(facts)
    return refusal.servo_bus_reason(**defaults)


def test_the_main_pcb_noted_out_is_said_before_anything_else():
    reason = bus(pcb_mounted=False, motors_plugged_in=False, port=None)

    assert "main PCB" in reason
    assert reason.steps[0].href is None  # the rack first, by hand
    assert linked(Refused(reason)) == [("the new PCB is mounted", "/")]


def test_motors_noted_unplugged_link_the_motors_are_back():
    for facts in ({"motors_plugged_in": False}, {"unplugged_this_run": True}):
        reason = bus(unplugged_at="2026-12-08T10:00", **facts)

        assert "2026-12-08T10:00" in reason
        texts = [step.text for step in reason.steps]
        assert any("J7" in text for text in texts)
        assert linked(Refused(reason)) == [
            ("the motors are back on hardware > motors", "/app/hardware/motors")
        ]


def test_no_lead_named_links_the_u2d2_picker_and_lists_the_usb_bus():
    reason = bus(port=None)

    assert "no lead is named" in reason
    assert "J7" in reason.steps[0].text
    assert FTDI.label in reason.steps[1].text
    assert linked(Refused(reason)) == [
        ("drivers > u2d2 > com port", "/app/drivers/u2d2/com%20port")
    ]


def test_a_lead_not_on_this_machine_says_which_and_links_the_picker():
    reason = bus(port="COM9")

    assert "COM9" in reason and "not on this computer" in reason
    assert "COM9" in reason.steps[0].text
    assert linked(Refused(reason))[0][1] == "/app/drivers/u2d2/com%20port"


def test_the_stand_in_is_on_this_machine_wherever_the_piece_is_simulated():
    reason = bus(port=SIMULATED_U2D2_PORT, stand_in=SIMULATED_U2D2_PORT)

    assert "not on this computer" not in reason
    assert linked(Refused(reason)) == [
        ("open the servo bus on drivers > u2d2", "/app/drivers/u2d2")
    ]


def test_servos_that_can_be_commanded_are_not_refused():
    colloquy = SimpleNamespace(servos_can_be_commanded=True)

    assert refusal.servo_bus_refusal(colloquy, detect=lambda: []) is None


def test_the_refusal_reads_its_facts_defensively():
    """Half a tree (no hardware node at all) still words a refusal."""
    colloquy = SimpleNamespace(
        servos_can_be_commanded=False,
        drivers=SimpleNamespace(u2d2=SimpleNamespace(port_name="", remembered_port=None)),
    )

    reason = refusal.servo_bus_refusal(colloquy, detect=lambda: [FTDI])

    assert "no lead is named" in reason
    assert FTDI.label in reason.steps[1].text


# --- a servo that does not answer ----------------------------------------------


class SilentBus:
    """The SDK's answer when nothing is on the other end of the chain."""

    def __init__(self, result):
        self._result = result

    def read4ByteTxRx(self, port, dxl_id, address):
        return 0, -3001, 0

    def getTxRxResult(self, result):
        return self._result


def open_u2d2(stub_factory, said):
    colloquy = SimpleNamespace(params={"u2d2": {"communication port": "COM4"}})
    u2d2 = U2D2(owner=stub_factory(colloquy=colloquy))
    u2d2._is_open = True
    u2d2._packet_handler = SilentBus(said)
    u2d2._port_handler = object()
    return u2d2


def test_no_status_packet_names_the_servo_and_the_supply_first(stub_factory):
    u2d2 = open_u2d2(stub_factory, "[TxRxResult] There is no status packet!")

    with pytest.raises(NoServoReply) as raised:
        u2d2.read_4_bytes(3, 132)

    assert str(raised.value).startswith("female2 did not answer")
    assert "gave up on dxl 3" in str(raised.value)
    assert "J7" in raised.value.steps[0].text
    assert "female2 (id 3)" in raised.value.steps[1].text
    assert linked(raised.value) == [
        ("init hardware on drivers > u2d2 > female2", "/app/drivers/u2d2/female2")
    ]


def test_a_garbled_answer_is_not_called_silence(stub_factory):
    u2d2 = open_u2d2(stub_factory, "[TxRxResult] Incorrect status packet!")

    with pytest.raises(U2D2Error) as raised:
        u2d2.read_4_bytes(1, 132)

    assert not isinstance(raised.value, Refused)


def test_a_u2d2_lead_not_on_this_machine_is_refused_with_the_picker(stub_factory, monkeypatch):
    from colloquy.drivers.u2d2 import boards

    colloquy = SimpleNamespace(params={"u2d2": {"communication port": "COM9"}})
    u2d2 = U2D2(owner=stub_factory(colloquy=colloquy))
    u2d2.com_port.set("COM9")
    monkeypatch.setattr(boards, "detect", lambda ports=None: [MEGA])

    absent = u2d2._absent_port(OSError("could not open port 'COM9'"))

    assert isinstance(absent, ServoPortAbsent)
    assert "COM9" in str(absent)
    assert MEGA.label in absent.steps[0].text
    assert linked(absent) == [("drivers > u2d2 > com port", "/app/drivers/u2d2/com%20port")]

    monkeypatch.setattr(boards, "detect", lambda ports=None: [FTDI._replace(device="COM9")])
    assert u2d2._absent_port(OSError("held")) is None  # there: something holds it


def test_no_lead_for_the_u2d2_carries_the_steps_to_the_picker(stub_factory, monkeypatch):
    from colloquy.drivers.u2d2 import boards

    monkeypatch.setattr(boards, "detect", lambda ports=None: [FTDI])
    colloquy = SimpleNamespace(
        params={"u2d2": {"communication port": None}},
        hardware=SimpleNamespace(motors=SimpleNamespace(is_plugged_in=True)),
    )
    u2d2 = U2D2(owner=stub_factory(colloquy=colloquy))

    with pytest.raises(NoServoPort) as raised:
        u2d2.open_the_servo_bus()

    assert linked(raised.value) == [
        ("drivers > u2d2 > com port", "/app/drivers/u2d2/com%20port")
    ]


# --- the Arduino's lead ----------------------------------------------------------


def arduino_double(port):
    return SimpleNamespace(
        is_using_the_stand_in=port == SIMULATED_ARDUINO_PORT,
        port_name=port,
        com_port=SimpleNamespace(path=Path("drivers/arduino/com port")),
    )


def test_an_arduino_lead_not_on_this_machine_links_its_picker(monkeypatch):
    from colloquy.drivers import arduino as arduino_module

    monkeypatch.setattr(arduino_module.boards, "detect", lambda ports=None: [FTDI])

    absent = Arduino._lead_refusal(arduino_double("COM5"), OSError("could not open port 'COM5'"))

    assert isinstance(absent, ArduinoError) and isinstance(absent, Refused)
    assert "COM5" in str(absent)
    assert linked(absent) == [
        ("drivers > arduino > com port", "/app/drivers/arduino/com%20port")
    ]
    assert Arduino._lead_refusal(arduino_double(None), OSError("x")) is not None


def test_an_arduino_lead_that_is_here_or_the_stand_in_is_left_to_the_error(monkeypatch):
    from colloquy.drivers import arduino as arduino_module

    monkeypatch.setattr(arduino_module.boards, "detect", lambda ports=None: [MEGA])

    assert Arduino._lead_refusal(arduino_double("COM6"), OSError("busy")) is None
    assert Arduino._lead_refusal(arduino_double(SIMULATED_ARDUINO_PORT), OSError("x")) is None


# --- the page --------------------------------------------------------------------


class FakeWSGI:
    """WSGI2's failure page, borrowed (see test_command_failed_page.py)."""

    _parse_app = WSGI2._parse_app
    _parse_not_found = WSGI2._parse_not_found
    _parse_command_failed = WSGI2._parse_command_failed

    def __init__(self, raises):
        self._raises = raises
        self._root = Path("app")
        self.logged = []

    def get_states(self, *args):
        raise self._raises

    def log(self, line):
        self.logged.append(line)


STEP = ("tests", "manual tests", "installation PCB solution 2", "all steps", "12 sway",
        "call", "test females together: start")


def a_bus_refusal():
    return Refused(bus(motors_plugged_in=False, unplugged_at="2026-12-08T10:06"))


def test_the_page_says_refused_and_lists_the_steps_in_order():
    error = a_bus_refusal()

    status, _, body = FakeWSGI(CommandFailed(("test females together: start",), error))._parse_app(*STEP)
    html = body.decode("utf-8")

    assert status == "200 OK"
    assert "test females together: start was refused." in html
    assert "Refused:" not in html  # a refusal, not a traceback
    assert html.index("Dynamixel chain") < html.index("J7") < html.index("the motors are back")
    assert 'href="/app/hardware/motors"' in html
    # `back` goes to the step, not to the press that was refused.
    assert 'href="/app/tests/manual tests/installation PCB solution 2/all steps/12 sway"' in html


def test_a_step_page_forwarding_a_press_raises_the_tools_refusal_unchanged():
    """The guide's step calls the tool's press, so the same refusal - and
    so the same page - comes out of the step as out of the tool."""
    error = a_bus_refusal()

    def press(name):
        raise error

    step = SimpleNamespace(
        _tool=lambda: SimpleNamespace(press=press),
        _step=SimpleNamespace(tool="test females together"),
    )
    command = StepNode._forward(step, "start")

    with pytest.raises(Refused) as raised:
        tree.update(focus=command)
    assert raised.value is error


def test_the_remedy_is_the_refusals_own_steps():
    error = a_bus_refusal()

    assert remedies.remedy_html(error) == error.steps_html()


def test_the_mock_page_draws_the_same_steps():
    error = a_bus_refusal()
    double = SimpleNamespace(_root=Path("app"), log=lambda line: None)

    _, _, body = MockWSGI._parse_command_failed(double, ("x", "call", "go"), CommandFailed(("go",), error))
    html = body.decode("utf-8")

    assert "go was refused." in html
    assert 'href="/app/hardware/motors"' in html
