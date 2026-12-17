"""`test male voices`: each male turned in front of female2 and his voice
heard on her microphone, through `test teensy`'s recorders.

The shared behaviour is held by test_females_together.py; this holds what
the turn changes, the recorder sounding one body and listening on another,
and the step. Per conftest: called unbound on doubles, or on a built
`TestTeensy` with a fake lead.
"""
from types import SimpleNamespace

import pytest

from colloquy.drivers.audio import VOICES
from colloquy.refusal import Refused
from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_females_together import ADD_LOG
from colloquy.tests.test_females_together import TestFemalesTogether as Together
from colloquy.tests.test_male_voices import (
    FEMALE, MALES, RECORDING_PRESSES, TestMaleVoices as MaleVoices, turn_link,
)
from colloquy.tests.test_teensy import TestTeensy as Teensy
from colloquy.tests.test_teensy import microphone_recording as mic

from test_microphone_recording import Clock, capture_line, recorder_with, sine

STEP = "hear each male on female2's microphone"


# --- the turn ------------------------------------------------------------------


class Axis:
    def __init__(self, name, log):
        self.name = name
        self._log = log
        self.dxl = SimpleNamespace(init_hardware=lambda: log.append(("init", name)))
        self.goal = None
        self.is_moving = False

    def turn_to_origin(self):
        self._log.append(("home", self.name))
        self.goal = 0


def fake(meetings=None):
    meetings = meetings or {("male1", FEMALE): 64.453, ("male2", FEMALE): 246.094}
    log = []
    bar = Axis("bar", log)
    bar.meeting_angle = lambda male, female: meetings[(male, female)]

    def meet(male, female):
        log.append(("meet", male, female))
        bar.goal = meetings[(male, female)]

    bar.set_male_in_front_of_female = meet
    females = [Axis(name, log) for name in ("female1", "female2", "female3")]
    males = [Axis(name, log) for name in ("male1", "male2")]
    node = SimpleNamespace(
        is_started=True,
        drivers=SimpleNamespace(is_started=False, bar=bar, females=females, males=males),
        lines=[],
        _male="male1",
        _checked_at=0.0,
        stopped=[],
    )
    node._note = node.lines.append
    node.stop = lambda: node.stopped.append(True)
    node._female = lambda: MaleVoices._female(node)
    node._male_named = lambda name: MaleVoices._male_named(node, name)
    node.meeting = lambda: MaleVoices.meeting(node)
    node._arrived = lambda: Together._arrived(node)
    return node, log


def test_a_turn_brings_the_male_to_female2_by_the_table():
    node, log = fake()

    MaleVoices.setup(node)

    assert [axis.name for axis in node._moving] == ["bar", "female2", "male1"]
    assert ("meet", "male1", FEMALE) in log
    assert node.drivers.bar.goal == 64.453
    assert node._female().goal == 0 and node._male_named("male1").goal == 0
    assert node._male_named("male2").goal is None
    # Each servo initialised before it is moved.
    assert log.index(("init", "bar")) < log.index(("meet", "male1", FEMALE))
    assert any("64.453" in line for line in node.lines)


def test_a_silent_servo_is_left_out_and_the_rest_turn():
    node, _ = fake()

    def silent():
        raise RuntimeError("There is no status packet")

    node._male_named("male1").dxl.init_hardware = silent

    MaleVoices.setup(node)

    assert [axis.name for axis in node._moving] == ["bar", "female2"]
    assert any("male1 left out" in line and "J7" in line for line in node.lines)


def test_arrival_ends_the_run_once_and_asks_the_person_to_look():
    node, _ = fake()
    MaleVoices.setup(node)
    node._moving[0].is_moving = True

    MaleVoices.loop(node)
    assert node.stopped == [] and node._arrived_at is None

    node._moving[0].is_moving = False
    node._checked_at = 0.0
    MaleVoices.loop(node)
    assert node.stopped == [True] and node._arrived_at is not None
    assert sum("arrived" in line for line in node.lines) == 1

    # Arrival says so; setdown moves nothing and adds nothing.
    MaleVoices.setdown(node)
    assert node._female().goal == 0 and not any("stopped;" in line for line in node.lines)


def test_a_turn_that_never_arrives_is_left_where_it_is(monkeypatch):
    from colloquy.tests import test_male_voices

    node, log = fake()
    MaleVoices.setup(node)
    node._moving[0].is_moving = True
    node._started_at -= test_male_voices.ARRIVAL_TIMEOUT + 1
    log.clear()

    MaleVoices.loop(node)
    MaleVoices.setdown(node)

    assert node.stopped == [True]
    assert log == []  # nothing turned back
    assert any("left where they are" in line for line in node.lines)


def test_there_is_no_bare_start():
    with pytest.raises(Refused, match="which male"):
        MaleVoices.start_command(SimpleNamespace())


def test_a_turn_while_turning_is_refused():
    node, _ = fake()
    node._refuse = lambda press, reason: Together._refuse(node, press, reason)
    node.set_origins_press = "unused"

    with pytest.raises(Refused, match="still being turned"):
        MaleVoices.turn(node, "male2")


def test_recording_presses_go_to_the_teensy():
    sent = []
    node = SimpleNamespace(_teensy=SimpleNamespace(press=lambda name: sent.append(name) or "started"))

    for press in RECORDING_PRESSES:
        assert MaleVoices.press(node, press) == "started"

    assert sent == list(RECORDING_PRESSES)


def test_the_recording_presses_are_the_teensy_s():
    assert set(RECORDING_PRESSES) <= set(Teensy.GUIDE_PRESSES)
    assert RECORDING_PRESSES[0] == "start recording male1's voice on female2's microphone"
    assert MALES == ("male1", "male2")


# --- the recorder: his voice, her microphone -----------------------------------


class MaleLead:
    """teensy_check 12: `t 4` sounds male1's 160 Hz, `m 2` hears female2's
    microphone. Each capture costs 0.15 s of the clock."""

    def __init__(self, clock):
        self.clock = clock
        self.sent = []
        self.tone_until = None
        self.closed = False
        self.timeout = None

    def write(self, data):
        self.sent.append(data.decode("ascii").strip())

    def readline(self):
        last = self.sent[-1]
        if last == "?":
            return b"teensy_check firmware=12 board=teensy41\r\n"
        if last == "t 4":
            self.tone_until = self.clock.now + 3.0
            return b"tone 4 160\r\n"
        if last == "t 0":
            return b"tone off\r\n"
        if last == "m 2":
            sounding = self.tone_until is not None and self.clock.now + 0.15 <= self.tone_until
            self.clock.now += 0.15
            samples = sine(160, 120) if sounding else sine(160, 2)
            return (capture_line(2, samples) + "\r\n").encode("ascii")
        return b""

    def close(self):
        self.closed = True


def test_male1_sounds_and_female2_hears_at_his_pitch(tmp_path, monkeypatch):
    clock = Clock()
    lead = MaleLead(clock)
    node, _ = recorder_with(monkeypatch, tmp_path, lead, clock)
    recorder = node["record male1's voice on female2's microphone"]
    assert recorder.hz == VOICES["male1"]["hz"] == 160

    recorder.setup()
    for _ in range(200):
        if recorder.has_run:
            break
        recorder.loop()
    recorder.setdown()

    assert lead.sent.count("t 4") == 2 and lead.sent[-1] == "t 0"
    assert not any(sent.startswith("m ") and sent != "m 2" for sent in lead.sent)
    files = list((tmp_path / mic.FOLDER_NAME).glob("*.csv"))
    assert [f.name.endswith(" male1 to female2.csv") for f in files] == [True]
    assert "male1's voice at 160 Hz" in files[0].read_text(encoding="utf-8")
    assert "HEARD" in dict(recorder.readings())["verdict"]

    # His run is his recorder's, never female2's own.
    assert list(recorder._recordings.snapshot_children) == [files[0].stem]
    assert node["record female2's microphone"]._recordings.snapshot_children == {}
    run = recorder._recordings.snapshot_children[files[0].stem]
    assert run.sounds() == "male1's voice"
    assert "graph of the level at 160 Hz" in run.snapshot_children


def test_a_male_recorder_has_no_tone_from_the_computer(monkeypatch):
    from test_teensy import built_node

    node, _ = built_node(monkeypatch)
    recorder = node["record male2's voice on female2's microphone"]

    assert recorder.computer_link not in recorder.snapshot_children
    with pytest.raises(Refused, match="male2's voice only"):
        recorder.start_with_the_computer_s_tone()
    assert "start recording male2's voice on female2's microphone, the tone from this computer" \
        not in node.offered_presses()


def test_run_names_say_who_sang_and_who_heard():
    assert mic.parties("2026_12_17_13h_17min_13s female2") == ("female2", "female2")
    assert mic.parties("2026_12_17_13h_17min_13s male1 to female2") == ("male1", "female2")
    assert mic.heard("female2") == "female2's microphone"
    assert mic.heard("female2", "male2") == "male2's voice on female2's microphone"


# --- the step ------------------------------------------------------------------


def test_the_step_follows_female2_heard_and_carries_the_test():
    step = steps.STEPS[steps.KEYS.index(STEP)]

    assert steps.KEYS.index(STEP) == steps.KEYS.index("back in the room: hear female2") + 1
    assert step.tool == "test male voices"
    assert set(TOOL_PRESSES[step.tool]) == {
        turn_link("male1"), turn_link("male2"), "stop", *RECORDING_PRESSES, ADD_LOG,
    }
    for press in (turn_link("male1"), turn_link("male2"), RECORDING_PRESSES[0]):
        assert press in step.text
    # The males' own slots get the jumper: slot N is body N.
    assert "`JV4` (male1)" in step.text and "`JV5` (male2)" in step.text
    assert "160 Hz" in step.text and "400 Hz" in step.text
    # The table's female2 entries are the disputed ones: looked at, not changed.
    assert "swapped" in step.text and "do not change the table" in step.text
