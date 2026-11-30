"""The servo bus as the page draws it: `drivers > u2d2 > <body>`.

The installation PCB guide sends a person to `drivers > u2d2 > female1`
to press `init hardware` on a newly plugged body (2026-11-30: the node was
built but never drawn, so the address led nowhere). What is pinned: every
servo is drawn by what it moves, every drawn name dispatches, and a
servo's page offers `init hardware`.
"""
from colloquy.drivers.u2d2 import U2D2


def make_u2d2(stub_factory):
    return U2D2(owner=stub_factory(colloquy=None))


def test_every_servo_is_drawn_by_what_it_moves(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    assert tuple(u2d2.snapshot_children) == (
        "female1", "female2", "female3", "male1", "male2", "bar",
        "mirror1", "mirror2", "mirror3",
    )


def test_every_drawn_name_dispatches_to_that_servo(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    for role, dxl in u2d2.snapshot_children.items():
        assert u2d2[role] is dxl is u2d2.dxls[role]


def test_a_servo_offers_init_hardware(stub_factory):
    u2d2 = make_u2d2(stub_factory)
    female1 = u2d2["female1"]
    assert female1.snapshot_children["init hardware"] == female1.init_hardware
    assert female1["init hardware"] == female1.init_hardware
