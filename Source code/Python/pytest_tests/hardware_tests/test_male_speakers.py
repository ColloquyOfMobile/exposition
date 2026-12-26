"""`test male speakers`: each male's speaker swept on female2's microphone
(`test teensy > sweep ...`, teensy_check 13's `t <n> <hz>`), which male
has which speaker kept on `test-results`, and the sol2 step carrying it.

Per conftest: nothing is started and no port is opened. The sweep's
setup/loop/setdown are called by hand against a fake lead and clock.
"""
import math

import pytest

from colloquy.drivers.audio import VOICES
from colloquy.refusal import Refused
from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_male_speakers import (
    ALL_SWEEP_PRESSES, FIVE_PITCH_PRESSES, SAY_PRESSES, SWEEP_PRESSES, say_link, speaker_title, speakers,
)
from colloquy.tests.test_male_speakers import (
    TestMaleSpeakers as MaleSpeakers,
)
from colloquy.tests.test_male_voices import LIGHTS_OFF, light_link
from colloquy.tests.test_teensy import TestTeensy as Teensy
from colloquy.tests.test_teensy import frequency_sweep as sweep
from colloquy.tests.test_teensy import sensor_recording, sketch
from colloquy.ui.graph_view import log_hz_label

from test_microphone_recording import Clock, capture_line, sine
from test_teensy import built_node

STEP = "sweep each male's speaker on female2's microphone"
FIVE_STEP = "sweep each male's speaker at five pitches on female2's microphone"


# --- the sketch ----------------------------------------------------------------


def test_any_pitch_is_firmware_13_and_covers_the_sweep():
    assert sketch.firmware_version() >= sketch.FIRST_VERSION_WITH_ANY_PITCH == 13
    low, high = sketch.sweep_hz_range()
    assert low <= min(sweep.SWEEP_HZ) and max(sweep.SWEEP_HZ) <= high
    assert high <= sketch.mic_rate_hz() / 2
    text = sketch.SKETCH_PATH.read_text(encoding="utf-8")
    assert "t <n> <hz>" in text and "t [0-5] [hz]" in text


def test_the_sweep_holds_every_voice_on_the_captures_bins():
    width = sketch.mic_rate_hz() / sketch.mic_samples()
    assert list(sweep.SWEEP_HZ) == sorted(set(sweep.SWEEP_HZ))
    for hz in sweep.SWEEP_HZ:
        assert hz % width == 0
    for voice in VOICES.values():
        assert voice["hz"] in sweep.SWEEP_HZ


def test_the_five_pitches_are_on_the_bins_and_in_the_sketch_s_range():
    width = sketch.mic_rate_hz() / sketch.mic_samples()
    low, high = sketch.sweep_hz_range()
    assert sweep.FIVE_PITCHES.hz == (510, 880, 1590, 2860, 5340)
    for hz in sweep.FIVE_PITCHES.hz:
        assert hz % width == 0 and low <= hz <= high
    assert [pitches.prefix for pitches in sweep.PITCH_SETS] == ["", "five-pitch "]


# --- the arithmetic ------------------------------------------------------------


def rows(levels, quiet=0.5):
    """Two captures on and one off per pitch, as `read` gives them."""
    found = []
    for hz, loud in levels.items():
        found += [(hz, "on", loud, 1.23, 0), (hz, "on", loud, 1.23, 0), (hz, "off", quiet, 1.23, 0)]
    return found


def test_the_response_and_its_verdict():
    found = rows({100: 1.0, 160: 40.0, 400: 80.0, 1000: 2.0, 2500: 30.0})
    assert sweep.response(found)[1] == (160, 40.0, 0.5)
    said = sweep.verdict(found, "male1")
    assert said.startswith("loudest at 400 Hz (80.0 mV)")
    assert "3 of 5 pitches heard, 160 to 2500 Hz (not 1000)" in said
    assert "His own 160 Hz: 40.0 mV, heard (80x)" in said
    assert "NOT one of" in sweep.verdict(rows({100: 1.0, 200: 1.0}))


def test_the_graph_is_drawn_on_a_log_axis_labelled_in_hz(tmp_path):
    drawn = sweep.graph(None, rows({100: 1.0, 1000: 10.0, 8000: 100.0}), "big open speaker (male1)")
    assert drawn.name == "graph of big open speaker (male1)"
    with_tone = dict(drawn.series)["with the tone (dB re 1 mV)"]
    assert with_tone[1] == (pytest.approx(3.0), pytest.approx(20.0))
    svg = drawn.svg()
    assert "kHz" in svg and "Hz" in svg and "0.0s" not in svg
    assert log_hz_label(math.log10(160), 1) == "160 Hz"
    assert log_hz_label(math.log10(6250), 1) == "6.3 kHz"
    assert sweep.graph(None, rows({100: 1.0}), "x") is None


def test_run_names_say_which_male():
    assert sweep.male_of("2026_12_18_10h_00min_00s male2 to female2") == "male2"
    assert sweep.male_of("2026_12_18_10h_00min_00s female2") is None


# --- a sweep against a fake lead -----------------------------------------------


class SweepLead:
    """teensy_check 13: `t 4 <hz>` sounds male1's slot at any pitch; `m 2`
    hears female2's microphone, loud at the pitch sounding."""

    def __init__(self, clock, firmware=13):
        self.clock = clock
        self.firmware = firmware
        self.sent = []
        self.sounding = None
        self.closed = False
        self.timeout = None

    def write(self, data):
        self.sent.append(data.decode("ascii").strip())

    def readline(self):
        last = self.sent[-1]
        if last == "?":
            return f"teensy_check firmware={self.firmware} board=teensy41\r\n".encode("ascii")
        if last == "t 0":
            self.sounding = None
            return b"tone off\r\n"
        if last.startswith("t 4 "):
            self.sounding = int(last.split()[2])
            return f"tone 4 {self.sounding}\r\n".encode("ascii")
        if last == "m 2":
            self.clock.now += 0.15
            hz = self.sounding or 1000
            samples = sine(hz, 100 if self.sounding else 1)
            return (capture_line(2, samples) + "\r\n").encode("ascii")
        return b"error commands: ?\r\n"

    def close(self):
        self.closed = True


def sweep_with(monkeypatch, tmp_path, lead, clock, pitches=sweep.THIRD_OCTAVES):
    node, _ = built_node(monkeypatch)
    monkeypatch.setattr(sensor_recording, "TEST_RESULTS", tmp_path)
    monkeypatch.setattr(sweep, "RESULTS_FOLDER", tmp_path / sweep.FOLDER_NAME)
    monkeypatch.setattr(node, "recording_refusal", lambda asker=None: None)
    monkeypatch.setattr(node, "_open", lambda: lead)
    recorder = node.sweep_of("male1", pitches)
    monkeypatch.setattr(recorder, "_clock", clock)

    def wait(seconds):
        clock.now += seconds
        return False

    recorder._wait = wait
    return node, recorder


def run(recorder):
    recorder.setup()
    for _ in range(100):
        if recorder.has_run:
            break
        recorder.loop()
    recorder.setdown()


def test_a_sweep_sounds_every_pitch_and_hears_each(tmp_path, monkeypatch):
    clock = Clock()
    lead = SweepLead(clock)
    node, recorder = sweep_with(monkeypatch, tmp_path, lead, clock)

    run(recorder)

    sounded = [sent for sent in lead.sent if sent.startswith("t 4 ")]
    assert sounded == [f"t 4 {hz}" for hz in sweep.SWEEP_HZ]
    assert lead.sent[-1] == "t 0" and lead.closed
    assert lead.sent.count("m 2") == len(sweep.SWEEP_HZ) * (sweep.ON_CAPTURES + sweep.OFF_CAPTURES)
    assert recorder._outcome.startswith(f"swept {len(sweep.SWEEP_HZ)} pitches")
    files = list((tmp_path / sweep.FOLDER_NAME).glob("*.csv"))
    assert [f.name.endswith(" male1 to female2.csv") for f in files] == [True]
    found = sweep.read(files[0])
    assert len(sweep.response(found)) == len(sweep.SWEEP_HZ)
    verdict = dict(recorder.readings())["verdict"]
    assert f"{len(sweep.SWEEP_HZ)} of {len(sweep.SWEEP_HZ)} pitches heard" in verdict
    # male2's sweep lists none of male1's.
    assert node.sweep_of("male2").last_run() is None
    assert recorder.last_run().picture("big open speaker (male1)").startswith("<svg")


def test_a_five_pitch_sweep_keeps_to_its_own_pitches_and_folder(tmp_path, monkeypatch):
    clock = Clock()
    lead = SweepLead(clock)
    node, recorder = sweep_with(monkeypatch, tmp_path, lead, clock, sweep.FIVE_PITCHES)

    run(recorder)

    sounded = [sent for sent in lead.sent if sent.startswith("t 4 ")]
    assert sounded == ["t 4 510", "t 4 880", "t 4 1590", "t 4 2860", "t 4 5340"]
    assert recorder._outcome.startswith("swept 5 pitches")
    files = list((tmp_path / sweep.FOLDER_NAME / "five pitches").glob("*.csv"))
    assert len(files) == 1 and "510, 880, 1590, 2860, 5340 Hz" in files[0].read_text(encoding="utf-8")
    assert "5 of 5 pitches heard, 510 to 5340 Hz" in dict(recorder.readings())["verdict"]
    assert list(recorder.last_run().files_for_git()) == [f"frequency sweep/five pitches/{files[0].name}"]
    assert recorder.last_run().picture("big open speaker (male1), five pitches").startswith("<svg")
    # The third-octave sweep of the same male lists none of these.
    assert node.sweep_of("male1").last_run() is None
    assert recorder.name == "five-pitch sweep male1's speaker on female2's microphone"
    assert recorder.start_link == FIVE_PITCH_PRESSES[0]


def test_an_older_board_is_refused_before_a_sound(tmp_path, monkeypatch):
    clock = Clock()
    lead = SweepLead(clock, firmware=12)
    _, recorder = sweep_with(monkeypatch, tmp_path, lead, clock)

    run(recorder)

    assert "not teensy_check 13 or later" in recorder._outcome
    assert not any(sent.startswith("t ") for sent in lead.sent)


def test_the_sweeps_share_the_lead_with_the_recorders(monkeypatch):
    node, _ = built_node(monkeypatch)
    for male in ("male1", "male2"):
        assert node.sweep_of(male) in node._recorders
        assert node.sweep_of(male, sweep.FIVE_PITCHES) in node._recorders
    assert set(ALL_SWEEP_PRESSES) <= set(Teensy.GUIDE_PRESSES)
    assert set(FIVE_PITCH_PRESSES[::3]) <= set(node.offered_presses())
    assert set(SWEEP_PRESSES[::3] + SWEEP_PRESSES[2::3]) <= set(node.offered_presses())
    monkeypatch.setattr(type(node.sweep_of("male2")), "is_started", property(lambda self: True))
    assert node.offered_presses() == ("stop the sweep of male1's speaker on female2's microphone",)


# --- which speaker is whose -----------------------------------------------------


def test_the_speakers_record_round_trips_and_the_later_wins():
    early = speakers.Said("male1", "2026-12-18T10:00:00")
    late = speakers.Said("male2", "2026-12-18T11:00:00")
    assert speakers.parse(speakers.dump(late)) == late
    assert '"small enclosed speaker": "male1"' in speakers.dump(late)
    assert speakers.latest(early, None, late) == late
    assert speakers.latest(None, None) is None
    for bad in (None, "", "[", "[]", '{"big open speaker": "female1", "said at": "x"}'):
        assert speakers.parse(bad) is None
    assert speakers.kind_of(late, "male1") == speakers.SMALL
    assert speaker_title(None, "male1") == "male1's speaker (which one not said yet)"
    assert speaker_title(late, "male2") == "big open speaker (male2)"


class FakeBranch:
    def __init__(self, local=None, remote=None, busy=False):
        self.files = (local, remote)
        self.added = []
        self.busy = busy
        self.report = None

    def read(self, path):
        assert path == speakers.FILE_NAME
        return self.files

    def add(self, files, summary):
        if self.busy:
            return "refused: still adding the previous run - wait for it"
        self.added.append((files, summary))
        return f"adding {summary} to test-results..."


class FakeTeensy:
    def __init__(self, branch, runs=None):
        self.results_branch = branch
        self.runs = runs or {}
        self.pressed = []

    def offered_presses(self):
        return SWEEP_PRESSES[::3] + SWEEP_PRESSES[2::3]

    def readings(self):
        return [("can talk", "yes"), ("led", "x"),
                ("sweep of male1's speaker on female2's microphone: verdict", "loud")]

    def press(self, name):
        self.pressed.append(name)
        return "started"

    def sweep_of(self, male, pitches=sweep.THIRD_OCTAVES):
        class Sweep:
            def last_run(inner):
                return self.runs.get((male, pitches.prefix), self.runs.get(male) if not pitches.prefix else None)
        return Sweep()


class FakeRun:
    name = "2026_12_18_10h_00min_00s"

    def picture(self, title):
        return f"<svg>{title}</svg>"


def test_saying_which_speaker_is_whose_goes_to_git():
    branch = FakeBranch()
    node = MaleSpeakers(owner=None, teensy=FakeTeensy(branch))
    assert "not said yet" in dict(node.readings())["speakers"]

    said = node[say_link("male2")]()

    assert "big open speaker (male2)" in said and "small enclosed speaker (male1)" in said
    (files, _), = branch.added
    assert speakers.parse(files[speakers.FILE_NAME]).big == "male2"
    assert dict(node.readings())["speakers"].startswith("male1: small enclosed speaker, male2: big open")


def test_the_record_on_git_is_read_and_a_busy_branch_refuses():
    remote = speakers.dump(speakers.Said("male1", "2026-12-18T09:00:00"))
    node = MaleSpeakers(owner=None, teensy=FakeTeensy(FakeBranch(remote=remote, busy=True)))
    assert dict(node.readings())["speakers"].startswith("male1: big open speaker")
    with pytest.raises(Refused, match="still adding"):
        node[say_link("male2")]()


def test_two_graphs_titled_by_speaker_the_big_one_first():
    remote = speakers.dump(speakers.Said("male2", "2026-12-18T09:00:00"))
    teensy = FakeTeensy(FakeBranch(remote=remote), runs={"male1": FakeRun(), "male2": FakeRun()})
    node = MaleSpeakers(owner=None, teensy=teensy)

    labels = [label for label, _ in node.pictures()]

    assert labels == [
        "big open speaker (male2), sweep 2026_12_18_10h_00min_00s",
        "small enclosed speaker (male1), sweep 2026_12_18_10h_00min_00s",
    ]


def test_a_step_draws_only_the_sweeps_it_presses():
    remote = speakers.dump(speakers.Said("male2", "2026-12-18T09:00:00"))
    runs = {"male1": FakeRun(), ("male1", "five-pitch "): FakeRun(), ("male2", "five-pitch "): FakeRun()}
    node = MaleSpeakers(owner=None, teensy=FakeTeensy(FakeBranch(remote=remote), runs=runs))

    assert [label for label, _ in node.pictures(FIVE_PITCH_PRESSES)] == [
        "big open speaker (male2), five pitches, five-pitch sweep 2026_12_18_10h_00min_00s",
        "small enclosed speaker (male1), five pitches, five-pitch sweep 2026_12_18_10h_00min_00s",
    ]
    assert [label for label, _ in node.pictures(SWEEP_PRESSES)] == [
        "small enclosed speaker (male1), sweep 2026_12_18_10h_00min_00s",
    ]
    assert len(node.pictures()) == 3


def test_its_presses_and_readings():
    teensy = FakeTeensy(FakeBranch())
    node = MaleSpeakers(owner=None, teensy=teensy)
    assert node.name == "test male speakers" and node.is_started is False
    assert node.offered_presses() == (
        light_link("male1"), light_link("male2"), LIGHTS_OFF, *SAY_PRESSES,
        SWEEP_PRESSES[0], SWEEP_PRESSES[2], SWEEP_PRESSES[3], SWEEP_PRESSES[5],
    )
    assert node.press(SWEEP_PRESSES[0]) == "started" and teensy.pressed == [SWEEP_PRESSES[0]]
    labels = [label for label, _ in node.readings()]
    assert labels == ["lights", "speakers", "can talk",
                      "sweep of male1's speaker on female2's microphone: verdict"]


# --- the step ------------------------------------------------------------------


def test_the_step_follows_the_male_voices_and_carries_the_test():
    step = steps.STEPS[steps.KEYS.index(STEP)]
    assert steps.KEYS.index(STEP) == steps.KEYS.index("hear each male on female2's microphone") + 1
    assert step.tool == "test male speakers"
    assert set(TOOL_PRESSES[step.tool]) == {
        light_link("male1"), light_link("male2"), LIGHTS_OFF, *SAY_PRESSES, *ALL_SWEEP_PRESSES,
    }
    assert set(step.presses) == {
        light_link("male1"), light_link("male2"), LIGHTS_OFF, *SAY_PRESSES, *SWEEP_PRESSES,
    }
    for press in (*SAY_PRESSES, light_link("male1"), *SWEEP_PRESSES[::3], *SWEEP_PRESSES[2::3]):
        assert press in step.text
    assert "13 or later" in step.text and "by hand" in step.text and "torque enabled" in step.text


def test_the_five_pitch_step_follows_the_sweep_and_presses_only_its_own():
    step = steps.STEPS[steps.KEYS.index(FIVE_STEP)]
    assert steps.KEYS.index(FIVE_STEP) == steps.KEYS.index(STEP) + 1 == 42
    assert step.tool == "test male speakers"
    assert set(step.presses) == {
        light_link("male1"), light_link("male2"), LIGHTS_OFF, *SAY_PRESSES, *FIVE_PITCH_PRESSES,
    }
    assert set(step.presses) <= set(TOOL_PRESSES[step.tool])
    for press in (*SAY_PRESSES, light_link("male1"), *FIVE_PITCH_PRESSES[::3], *FIVE_PITCH_PRESSES[2::3]):
        assert press in step.text
    assert "510, 880, 1590, 2860 and 5340 Hz" in step.text
    assert "13 or later" in step.text and "by hand" in step.text and "torque enabled" in step.text
