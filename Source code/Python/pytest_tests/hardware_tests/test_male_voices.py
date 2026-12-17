"""`test male voices`: female2 lit with one male at a time, so the person
turning them by hand sees which is which, and each male's voice heard on
her microphone through `test teensy`'s recorders.

Per conftest: called on doubles, or on a built `TestTeensy` with a fake
lead.
"""
from types import SimpleNamespace

import pytest

from colloquy.drivers.audio import VOICES
from colloquy.refusal import Reason, Refused
from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_male_voices import (
    FEMALE, LIGHTS_OFF, MALES, RECORDING_PRESSES, TestMaleVoices as MaleVoices, light_link,
)
from colloquy.tests.test_teensy import TestTeensy as Teensy
from colloquy.tests.test_teensy import microphone_recording as mic

from test_microphone_recording import Clock, capture_line, recorder_with, sine

STEP = "hear each male on female2's microphone"


# --- the lights ----------------------------------------------------------------


class FakeTeensy:
    def __init__(self, offered=()):
        self.said = []
        self.refuses = None
        self.offered = offered
        self.pressed = []

    def light_the_pair(self, female, male, lit):
        self.said.append((female, male, lit))
        return self.refuses

    def offered_presses(self):
        return self.offered

    def readings(self):
        return [("can talk", "yes"), ("led", "x"),
                ("male1's voice on female2's microphone: verdict", "HEARD")]

    def press(self, name):
        self.pressed.append(name)
        return "started"


def tool(teensy=None):
    return MaleVoices(owner=None, teensy=teensy or FakeTeensy())


def test_each_light_press_lights_female2_and_that_male():
    teensy = FakeTeensy()
    node = tool(teensy)

    said = node[light_link("male2")]()

    assert teensy.said == [(FEMALE, "male2", True)]
    assert "female2 and male2 lit" in said and "in 5 min" in said
    assert dict(node.readings())["lights"].startswith("female2 and male2 lit")

    node[LIGHTS_OFF]()
    assert teensy.said[-1][2] is False
    assert dict(node.readings())["lights"] == "dark"


def test_a_refused_light_is_raised():
    teensy = FakeTeensy()
    teensy.refuses = Reason("the Teensy's port is not open", ())

    with pytest.raises(Refused, match="not open"):
        tool(teensy)[light_link("male1")]()


def test_the_teensy_lights_female2_with_a_male_by_body_number():
    sent = []
    teensy = SimpleNamespace(_send=lambda command, expected: sent.append(command))
    Teensy.light_the_pair(teensy, FEMALE, "male1", True)
    Teensy.light_the_pair(teensy, FEMALE, "male2", True)
    assert sent == ["p a 2 4", "p a 2 5"]


def test_while_recording_only_the_recording_is_offered():
    idle = tool(FakeTeensy(offered=(RECORDING_PRESSES[0], RECORDING_PRESSES[2])))
    assert idle.offered_presses() == (
        light_link("male1"), light_link("male2"), LIGHTS_OFF,
        RECORDING_PRESSES[0], RECORDING_PRESSES[2],
    )
    busy = tool(FakeTeensy(offered=(RECORDING_PRESSES[1],)))
    assert busy.offered_presses() == (RECORDING_PRESSES[1],)


def test_it_never_runs_and_shows_only_its_own_readings():
    node = tool()
    assert node.is_started is False
    labels = [label for label, _ in node.readings()]
    assert labels == ["lights", "can talk", "male1's voice on female2's microphone: verdict"]


def test_recording_presses_go_to_the_teensy():
    sent = []
    teensy = FakeTeensy()
    node = tool(teensy)

    for press in RECORDING_PRESSES:
        assert node.press(press) == "started"

    assert teensy.pressed == list(RECORDING_PRESSES)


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
        light_link("male1"), light_link("male2"), LIGHTS_OFF, *RECORDING_PRESSES,
    }
    for press in (light_link("male1"), light_link("male2"), RECORDING_PRESSES[0]):
        assert press in step.text
    # The males' own slots get the jumper: slot N is body N.
    assert "`JV4` (male1)" in step.text and "`JV5` (male2)" in step.text
    assert "160 Hz" in step.text and "400 Hz" in step.text
    # Turned by hand: torque off first, back on after.
    assert "by hand" in step.text and "torque enabled" in step.text
    assert "turn male1 in front of female2`" not in step.text
