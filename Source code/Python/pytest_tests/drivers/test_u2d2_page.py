"""The servo bus as the page draws it: `drivers > u2d2 > <body>`.

The installation PCB guide sends a person to `drivers > u2d2 > female1`
to press `init hardware` on a newly plugged body (2026-11-30: the node was
built but never drawn, so the address led nowhere). What is pinned: every
servo is drawn by what it moves, every drawn name dispatches, and a
servo's page offers `init hardware`.
"""
from colloquy.drivers.u2d2 import U2D2


def make_u2d2(stub_factory, port="COM4", motors_plugged_in=True):
    from types import SimpleNamespace

    params = {"u2d2": {"communication port": port}}
    motors = SimpleNamespace(is_plugged_in=motors_plugged_in, unplugged_at="2026-11-27T10:00:00")
    colloquy = SimpleNamespace(params=params, hardware=SimpleNamespace(motors=motors))
    return U2D2(owner=stub_factory(colloquy=colloquy))


def test_every_servo_is_drawn_by_what_it_moves(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    assert tuple(u2d2.snapshot_children) == (
        "com port", "open the servo bus",
        "female1", "female2", "female3", "male1", "male2", "bar",
        "mirror1", "mirror2", "mirror3",
    )


def test_every_drawn_name_dispatches_to_that_servo(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    for role in U2D2.PAGE_ORDER:
        assert u2d2[role] is u2d2.snapshot_children[role] is u2d2.dxls[role]


def test_a_servo_offers_init_hardware(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    female1 = u2d2["female1"]
    assert female1.snapshot_children["init hardware"] == female1.init_hardware
    assert female1["init hardware"] == female1.init_hardware


# --- 2026-11-30, the note on 'check female1': init hardware on a bus that
# startup never opened, and nowhere on the page to say which lead.

import pytest  # noqa: E402

from colloquy.drivers.u2d2 import NoServoPort  # noqa: E402


def test_an_unnamed_bus_says_where_to_pick_the_lead(stub_factory):
    u2d2 = make_u2d2(stub_factory, port=None)

    with pytest.raises(NoServoPort) as raised:
        u2d2.open()
    assert "drivers > u2d2 > com port" in str(raised.value)
    assert "main pcb" not in str(raised.value)


def test_with_the_motors_noted_unplugged_it_says_so(stub_factory):
    u2d2 = make_u2d2(stub_factory, port=None, motors_plugged_in=False)

    with pytest.raises(NoServoPort) as raised:
        u2d2.open_the_servo_bus()
    assert "the motors are back" in str(raised.value)
    assert "2026-11-27T10:00:00" in str(raised.value)


def test_picking_a_lead_remembers_it_and_opens_the_bus(stub_factory):
    u2d2 = make_u2d2(stub_factory, port=None)
    opened = []
    u2d2.open = lambda: opened.append(u2d2.port_name)

    said = u2d2.com_port.choose("COM7")

    assert opened == ["COM7"]
    assert u2d2.colloquy.params["u2d2"]["communication port"] == "COM7"
    assert said == "the servo bus is open on COM7"


def test_open_the_servo_bus_uses_the_remembered_lead(stub_factory):
    u2d2 = make_u2d2(stub_factory, port="COM9")
    opened = []
    u2d2.open = lambda: opened.append(u2d2.port_name)

    u2d2["open the servo bus"]()

    assert opened == ["COM9"]


def test_the_failed_command_page_links_to_the_picker():
    from colloquy.server2 import remedies

    html = remedies.remedy_html(NoServoPort("no lead"))
    assert 'href="/app/drivers/u2d2/com%20port"' in html


# --- 2026-12-08: the laptop's own restart left the bus closed with COM4
# remembered; a test opens it itself, and closes it only if it opened it.


class FakeHandler:
    def __init__(self, name):
        self.name = name
        self.is_open = True
        self.closed = 0

    def setBaudRate(self, rate):
        return True

    def closePort(self):
        self.is_open = False
        self.closed += 1


def simulated_u2d2(stub_factory, port, monkeypatch, motors_plugged_in=True):
    from types import SimpleNamespace

    u2d2 = make_u2d2(stub_factory, port=port, motors_plugged_in=motors_plugged_in)
    handlers = []

    def handler(name):
        handlers.append(FakeHandler(name))
        return handlers[-1]

    u2d2.colloquy.virtual_drivers = SimpleNamespace(u2d2_port_handler=handler)
    monkeypatch.setattr(type(u2d2), "is_simulated", property(lambda self: True))
    return u2d2, handlers


def test_open_takes_the_remembered_lead_when_none_is_named(stub_factory, monkeypatch):
    u2d2, handlers = simulated_u2d2(stub_factory, "COM4", monkeypatch)
    assert u2d2.port_name is None  # startup named nothing

    u2d2.open()

    assert [h.name for h in handlers] == ["COM4"]
    assert u2d2.port_name == "COM4" and u2d2.is_open and u2d2.ever_opened


def test_open_does_not_take_it_while_the_motors_are_noted_unplugged(stub_factory, monkeypatch):
    u2d2, handlers = simulated_u2d2(stub_factory, "COM4", monkeypatch, motors_plugged_in=False)

    with pytest.raises(NoServoPort) as raised:
        u2d2.open()

    assert handlers == []
    assert "the motors are back" in str(raised.value)


def test_with_opens_a_closed_bus_and_closes_only_what_it_opened(stub_factory, monkeypatch):
    u2d2, handlers = simulated_u2d2(stub_factory, "COM4", monkeypatch)

    with u2d2:
        with u2d2:  # a transaction inside a test's hold
            assert u2d2.is_open
        assert u2d2.is_open  # still held
    assert not u2d2.is_open
    assert len(handlers) == 1 and handlers[0].closed == 1

    u2d2.open()  # open before: left open
    with u2d2:
        pass
    assert u2d2.is_open
