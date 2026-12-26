"""`test males together`: `test females together`'s shape for the two
males - their two origins, both swaying, both males' strips blinking.

The shared behaviour is held by test_females_together.py; this holds what
the males' hooks change. Per conftest: called unbound on doubles.
"""
from types import SimpleNamespace

from colloquy.tests.test_females_together import TestFemalesTogether as FemalesTogether
from colloquy.tests.test_males_together import SET_ORIGINS
from colloquy.tests.test_males_together import TestMalesTogether as MalesTogether


def test_it_is_the_females_shape_with_the_males_hooks():
    assert issubclass(MalesTogether, FemalesTogether)
    assert MalesTogether.set_origins_press == SET_ORIGINS == "set the two origins here"
    assert MalesTogether.servo_word == "two"
    assert MalesTogether.scenario_names == ("males-together-test",)


def test_the_two_servos_are_the_males_and_no_mirror():
    male1, male2 = SimpleNamespace(name="male1"), SimpleNamespace(name="male2")
    females = [SimpleNamespace(name="female1", mirror=SimpleNamespace(name="mirror1"))]
    node = SimpleNamespace(drivers=SimpleNamespace(males=(male1, male2), females=females))

    assert MalesTogether._axes(node) == [male1, male2]
    assert MalesTogether._bodies(node) == [male1, male2]


def test_the_blink_lights_the_males_not_the_females():
    said = []
    teensy = SimpleNamespace(
        light_the_males=lambda lit: said.append(("males", lit)),
        light_the_females=lambda lit: said.append(("females", lit)),
    )
    node = SimpleNamespace(_teensy=teensy)

    MalesTogether._light(node, True)
    MalesTogether._light(node, False)

    assert said == [("males", True), ("males", False)]


def test_a_driven_male_refuses_by_his_name():
    male1 = SimpleNamespace(
        name="male1", is_started=True,
        turn_back_and_forth=SimpleNamespace(is_started=False),
        path="drivers/male1",
    )
    node = SimpleNamespace(
        colloquy=SimpleNamespace(
            hardware=SimpleNamespace(
                main_pcb=SimpleNamespace(is_mounted=True),
                motors=SimpleNamespace(
                    is_plugged_in=True, were_unplugged_this_run=False, unplugged_at=""
                ),
            ),
            drivers=SimpleNamespace(u2d2=SimpleNamespace(is_open=True)),
            servos_can_be_commanded=True,
            is_simulated=False,
        ),
        drivers=SimpleNamespace(is_started=False),
        pronoun="him",
        _bodies=lambda: [male1],
    )

    reason = MalesTogether._servo_refusal(node)

    assert reason == "male1 is being driven - stop him first"
