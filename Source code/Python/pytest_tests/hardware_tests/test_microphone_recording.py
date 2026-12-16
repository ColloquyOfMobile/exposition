"""`test teensy > record female1's microphone`: teensy_check 12's capture,
the arithmetic on it, a run against a fake lead, the guide's step, the
holder's picture, and `add the last run to git` against a real repository.

Per conftest: nothing is started and no port is opened. The recorder's
setup/loop/setdown are called by hand against a fake lead and clock.
"""
import subprocess
from math import pi, sin

import pytest

from colloquy.refusal import Refused
from colloquy.tests import results_branch
from colloquy.tests.test_teensy import microphone_recording as mic
from colloquy.tests.test_teensy import sensor_recording, sketch

from test_teensy import built_node  # pytest_tests/hardware_tests/, on the path

RATE = 20000
COUNT = 2000


def sine(hz, amplitude, rest=381):
    return tuple(round(rest + amplitude * sin(2 * pi * hz * n / RATE)) for n in range(COUNT))


def capture_line(body, samples, micros=(COUNT - 1) * 50):
    return f"mic {body} {len(samples)} {micros} " + " ".join(map(str, samples))


# --- the sketch ------------------------------------------------------------


def test_the_microphone_pins_are_the_adapters_copper():
    from colloquy.hardware.electronics import shields_pinout

    inputs, _ = shields_pinout.connections()
    copper = {
        row["signal"]: int(row["teensy"].split(" / ")[0]) for row in inputs if row["kind"] == "mic"
    }
    assert sketch.mic_pins() == tuple(copper[body + "/microphone"] for body in shields_pinout.BODIES)


def test_every_pitch_falls_on_a_bin_of_one_capture():
    width = sketch.mic_rate_hz() / sketch.mic_samples()
    for hz in sketch.speaker_hz():
        assert hz % width == 0
        assert hz < sketch.mic_rate_hz() / 2


def test_a_capture_is_parsed_with_its_real_rate():
    capture = sketch.parse_capture(capture_line(1, (1, 2, 3), micros=100), 1)
    assert capture.samples == (1, 2, 3)
    assert capture.sample_rate == pytest.approx(20000)


@pytest.mark.parametrize("line", [
    "", "error commands: ? | e <text>", "mic 1 3 100 1 2", "mic 1 3 0 1 2 3", "mic x 3 100 1 2 3",
])
def test_anything_else_is_not_a_capture(line):
    assert sketch.parse_capture(line) is None


def test_another_bodys_capture_is_not_hers():
    assert sketch.parse_capture(capture_line(2, (1, 2, 3), 100), 1) is None


# --- the arithmetic ---------------------------------------------------------


def test_a_sine_reads_as_its_own_amplitude_in_millivolts():
    level = mic.level_mv(sine(1000, 100), 1000, RATE)
    assert level == pytest.approx(100 * 3.3 / 1023 * 1000, rel=0.01)
    assert mic.level_mv(sine(1000, 100), 2500, RATE) < 1
    assert mic.rms_mv(sine(1000, 100)) == pytest.approx(level / 2 ** 0.5, rel=0.01)
    assert mic.mean_volts(sine(1000, 100)) == pytest.approx(381 * 3.3 / 1023, rel=0.001)


def test_reads_at_a_rail_are_counted_as_clipped():
    assert mic.clipped((0, 500, 1023, 1023)) == 3
    assert mic.clipped((1, 500, 1022)) == 0


def test_a_capture_is_on_off_or_at_an_edge():
    windows = [(1.0, 4.0)]
    assert mic.tone_state(1.2, 1.4, windows) == "on"
    assert mic.tone_state(0.2, 0.4, windows) == "off"
    assert mic.tone_state(3.9, 4.1, windows) == "edge"
    assert mic.tone_state(4.1, 4.3, windows) == "edge"  # still settling
    assert mic.tone_state(4.6, 4.8, windows) == "off"


def test_the_verdict_compares_on_with_off():
    heard = mic.verdict(["on", "off", "on", "off"], [80, 1, 90, 2], [1.23], [0])
    assert heard.startswith("HEARD") and "1.23 V" in heard
    assert mic.verdict(["on", "off"], [3, 1]).startswith("NOT heard")
    assert "unplugged" in mic.verdict(["on", "off"], [0, 0], [0.0])
    assert "clipped" in mic.verdict(["on", "off"], [80, 1], [1.2], [5, 0])
    assert "not enough" in mic.verdict(["on"], [80])


# --- a run ------------------------------------------------------------------


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class FakeLead:
    """teensy_check 12: a tone takes; a capture holds a sine while a tone
    sounds, silence otherwise. Each capture costs 0.15 s of the clock."""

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
        if last == "t 1":
            self.tone_until = self.clock.now + 3.0
            return b"tone 1 1000\r\n"
        if last == "t 0":
            return b"tone off\r\n"
        if last == "m 1":
            sounding = self.tone_until is not None and self.clock.now + 0.15 <= self.tone_until
            self.clock.now += 0.15
            samples = sine(1000, 120) if sounding else sine(1000, 2)
            return (capture_line(1, samples) + "\r\n").encode("ascii")
        return b""

    def close(self):
        self.closed = True


def recorder_with(monkeypatch, tmp_path, lead, clock):
    node, _ = built_node(monkeypatch)
    folder = tmp_path / mic.FOLDER_NAME
    monkeypatch.setattr(sensor_recording, "TEST_RESULTS", tmp_path)
    monkeypatch.setattr(mic, "RESULTS_FOLDER", folder)
    monkeypatch.setattr(mic, "SAMPLES_FOLDER", folder / "samples")
    monkeypatch.setattr(mic, "WAVEFORMS_FOLDER", folder / "waveforms")
    monkeypatch.setattr(mic, "monotonic", clock)
    monkeypatch.setattr(mic, "DURATION", 12.0)
    monkeypatch.setattr(node, "recording_refusal", lambda asker=None: None)
    monkeypatch.setattr(node, "_open", lambda: lead)
    return node, node["record female1's microphone"]


def test_a_run_sings_listens_and_is_heard(tmp_path, monkeypatch):
    clock = Clock()
    lead = FakeLead(clock)
    node, recorder = recorder_with(monkeypatch, tmp_path, lead, clock)

    recorder.setup()
    # Never started, so `stop()` sets nothing: the run's outcome ends it.
    for _ in range(200):
        if recorder.has_run:
            break
        recorder.loop()
    recorder.setdown()

    assert lead.closed and lead.sent.count("t 1") == 2 and lead.sent[-1] == "t 0"
    files = list((tmp_path / mic.FOLDER_NAME).glob("*.csv"))
    assert [f.name.endswith(" female1.csv") for f in files] == [True]
    found = mic.read(files[0])
    assert {"on", "off"} <= set(found["tone"])
    assert [label for _, label in found["marks"]] == ["tone on", "tone off"] * 2
    assert (tmp_path / mic.FOLDER_NAME / "samples" / files[0].name).is_file()

    readings = dict(recorder.readings())
    assert readings["last run"] == "recorded 12 s"
    assert "HEARD" in readings["verdict"]
    assert any("HEARD" in text for label, text in node.readings() if label.startswith("female1's"))

    run = recorder._recordings.snapshot_children[files[0].stem]
    states = run._snapshot_if_opened(())
    assert "HEARD" in states["verdict"]["value"]
    assert "graph of the level at 1000 Hz" in run.snapshot_children
    assert "graph of one capture on and one off (ms)" in run.snapshot_children
    assert "<svg" in states["picture of the level at 1000 Hz"]["image"]
    assert "samples" in states["download every raw read"]["html"]
    page = recorder._snapshot_if_opened(())
    assert any(key.startswith("last run") for key in page)
    assert set(run.files_for_git()) == {
        f"microphone recording/{files[0].name}",
        f"microphone recording/waveforms/{files[0].name}",
    }


class FakeTone:
    """`test_goertzel_ear`'s Tone, without a sound card: what was played
    and when it stopped, on the run's clock."""

    is_available = True

    def __init__(self, clock, lead):
        self.clock = clock
        self.lead = lead
        self.events = []

    def play(self, hz):
        self.events.append(("play", hz, self.clock.now))
        self.lead.tone_until = self.clock.now + 3.0
        return hz

    def stop(self):
        self.events.append(("stop", None, self.clock.now))
        if self.lead.tone_until is not None and self.lead.tone_until > self.clock.now:
            self.lead.tone_until = self.clock.now


def test_a_run_with_the_tone_from_this_computer(tmp_path, monkeypatch):
    clock = Clock()
    lead = FakeLead(clock)
    node, recorder = recorder_with(monkeypatch, tmp_path, lead, clock)
    tone = FakeTone(clock, lead)
    recorder._tone = tone
    recorder._source = mic.COMPUTER

    recorder.setup()
    for _ in range(200):
        if recorder.has_run:
            break
        recorder.loop()
    recorder.setdown()

    # The Teensy only listens: no `t`, not even the closing `t 0`.
    assert not any(sent.startswith("t ") for sent in lead.sent)
    plays = [event for event in tone.events if event[0] == "play"]
    assert [hz for _, hz, _ in plays] == [1000, 1000]
    # Each tone stopped within one capture of its 3 s, and at the end.
    starts = [at for _, _, at in plays]
    stops = [at for kind, _, at in tone.events if kind == "stop"]
    for start in starts:
        assert any(0 <= stop - (start + 3.0) <= 0.3 for stop in stops)
    assert tone.events[-1][0] == "stop"

    files = list((tmp_path / mic.FOLDER_NAME).glob("*.csv"))
    assert mic.source_of(files[0]) == mic.COMPUTER
    assert "HEARD" in dict(recorder.readings())["verdict"]
    run = recorder._recordings.snapshot_children[files[0].stem]
    assert run.sounds() == "tone from this computer's speakers"
    assert "this computer" in run._snapshot_if_opened(())["tone"]["value"]


def test_the_computer_press_is_refused_where_nothing_can_sound(tmp_path, monkeypatch):
    clock = Clock()
    _, recorder = recorder_with(monkeypatch, tmp_path, FakeLead(clock), clock)

    class Mute:
        is_available = False

    recorder._tone = Mute()
    with pytest.raises(Refused, match="cannot play a sound"):
        recorder.start_with_the_computer_s_tone()
    assert recorder.source == mic.VOICE


def test_a_file_written_before_the_choice_is_her_voice(tmp_path):
    path = tmp_path / "old.csv"
    path.write_text("# microphone recording, female1\n# female1's voice at 1000 Hz\nseconds\n", encoding="utf-8")
    assert mic.source_of(path) == mic.VOICE
    assert mic.source_of(tmp_path / "missing.csv") == mic.VOICE


def test_an_older_sketch_is_refused_before_anything_sounds(tmp_path, monkeypatch):
    clock = Clock()
    lead = FakeLead(clock)
    lead.readline = lambda: b"teensy_check firmware=11 board=teensy41\r\n"
    _, recorder = recorder_with(monkeypatch, tmp_path, lead, clock)

    recorder.setup()
    recorder.setdown()

    assert lead.sent == ["?"]
    assert "teensy_check 12 or later" in dict(recorder.readings())["last run"]


def test_with_no_run_there_is_nothing_to_add(tmp_path, monkeypatch):
    clock = Clock()
    _, recorder = recorder_with(monkeypatch, tmp_path, FakeLead(clock), clock)
    with pytest.raises(Refused, match="no run"):
        recorder.add_the_last_run_to_git()


def test_one_recorder_running_refuses_the_other(monkeypatch):
    node, _ = built_node(monkeypatch)
    microphone = node["record female1's microphone"]
    monkeypatch.setattr(type(node._recorder), "is_started", property(lambda self: True))
    assert "record the light sensors" in node.recording_refusal(asker=microphone)
    assert node.offered_presses() == ("stop recording the light sensors",)


# --- the guide --------------------------------------------------------------


def test_the_guide_step_carries_the_recorder_and_shows_the_holder():
    from colloquy.tests.installation_sol2 import pictures, steps
    from colloquy.tests.test_teensy import TestTeensy

    step = steps.STEPS[steps.KEYS.index("hear female1 on her microphone")]
    assert steps.KEYS.index("mount the microphones") < steps.KEYS.index(step.key)
    assert step.tool == "test teensy"
    assert set(step.presses) <= set(TestTeensy.GUIDE_PRESSES)
    assert "older than 12" in step.text
    drawn = pictures.picture(step.key)
    assert "JP1: shunt on 2-3" in drawn and "JP2: shunt on 1-2" in drawn
    assert "50/60/40" in drawn and "500/4K/2K" in drawn


def test_the_bench_step_wires_the_holder_to_the_copper_s_pins():
    """The holder's J1 (1 GND, 2 +5V, 3 OUT, from its .kicad_pcb) onto the
    female connector's GND, +5V and microphone pins (the backplane's
    circuit), and the press that plays from this computer."""
    import json
    import re

    from colloquy.tests.installation_sol2 import microphone_holder as holder
    from colloquy.tests.installation_sol2 import pictures, steps
    from colloquy.tests.test_teensy import TestTeensy

    body, connector = steps.FEMALE_CONNECTORS[0]
    circuit = holder.REPO / "CAD/KiCad/proposed-solutions/shields/backplane/circuit.json"
    parts = {c["ref"]: c for c in json.loads(circuit.read_text(encoding="utf-8"))["components"]}
    pins = parts[connector]["pins"]
    assert pins[str(steps.DSUB_MICROPHONE_PIN)] == f"{body}/microphone"
    assert pins[str(steps.DSUB_12V_PIN)] == "+12V"
    assert pins[str(steps.DSUB_GND_PIN)] == "GND"
    assert pins[str(steps.DSUB_5V_PIN)] == "+5V"

    board = holder.PCB.read_text(encoding="utf-8")
    j1 = board[board.index("JST_EH_B3B-EH-A_1x03"):][:6000]
    nets = dict(re.findall(r'\(pad "(\d)" .*?\(net (?:\d+ )?"([^"]*)"\)', j1, re.S))
    assert nets == {"1": "GND", "2": "+5V", "3": "OUT"}

    step = steps.STEPS[steps.KEYS.index(steps.MICROPHONE_ON_THE_BENCH)]
    hear = steps.KEYS.index(f"hear {body} on her microphone")
    assert hear < steps.KEYS.index(step.key) < steps.KEYS.index("repair the broken cable")
    assert set(step.presses) <= set(TestTeensy.GUIDE_PRESSES)
    assert f"{body}'s microphone, the tone from this computer" in step.presses[0]
    for line in (
        f"`J1` pin 1 (GND) to `{connector}` pin {steps.DSUB_GND_PIN}",
        f"`J1` pin 2 (+5V) to `{connector}` pin {steps.DSUB_5V_PIN}",
        f"`J1` pin 3 (OUT) to `{connector}` pin {steps.DSUB_MICROPHONE_PIN}",
    ):
        assert line in step.text
    drawn = pictures.picture(step.key)
    assert "J1 pin 3 OUT" in drawn and "+12V" in drawn and "JP1: shunt on 2-3" in drawn


def test_the_broken_cable_is_female2_s():
    from colloquy.tests.installation_sol2 import steps

    text = steps.STEPS[steps.KEYS.index("repair the broken cable")].text
    assert "female2's microphone" in text and "`M2`" in text and "Teensy pin 15" in text
    assert "female1's microphone and" not in text


def test_the_holder_drawing_is_its_copper():
    from colloquy.tests.installation_sol2 import microphone_holder as holder

    parts = holder.board()["parts"]
    for ref in ("JP1", "JP2"):
        pads = {p[0]: p for p in parts[ref]["pads"]}
        assert pads["1"][5] == "rect"  # pad 1, GND, is the square one
        assert pads["2"][5] == "circle"
    # The README's initial assembly, which `mount the microphones` asks for.
    assert holder.SETTINGS["JP1"]["pins"] == (2, 3)
    assert holder.SETTINGS["JP2"]["pins"] == (1, 2)
    assert holder._outline().endswith("Z")


# --- the branch -------------------------------------------------------------


def git(folder, *args):
    return subprocess.run(
        ("git", *args), cwd=folder, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_a_run_lands_on_its_branch_and_the_checkout_never_moves(tmp_path):
    from colloquy.repository.git import Git

    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    git(tmp_path, "init", "--bare", "-q", str(origin))
    git(tmp_path, "init", "-q", str(work))
    git(work, "config", "user.email", "t@example.invalid")
    git(work, "config", "user.name", "t")
    (work / "code.py").write_text("x = 1\n", encoding="utf-8")
    git(work, "add", "code.py")
    git(work, "commit", "-q", "-m", "code")
    git(work, "remote", "add", "origin", str(origin))
    head = git(work, "rev-parse", "HEAD")

    branch = results_branch.ResultsBranch(Git(work))
    first = branch.publish({"microphone recording/a.csv": "1\n"}, "a")
    second = branch.publish({"microphone recording/waveforms/b.csv": "2\n"}, "b")

    assert first.startswith("added and pushed") and second.startswith("added and pushed")
    listed = git(origin, "ls-tree", "-r", "--name-only", "test-results").splitlines()
    assert listed == ["microphone recording/a.csv", "microphone recording/waveforms/b.csv"]
    assert git(origin, "show", "test-results:microphone recording/a.csv") == "1"
    assert git(work, "rev-parse", "HEAD") == head
    assert git(work, "status", "--porcelain") == ""
    assert branch.publish({"microphone recording/a.csv": "1\n"}, "a").startswith("nothing new")
