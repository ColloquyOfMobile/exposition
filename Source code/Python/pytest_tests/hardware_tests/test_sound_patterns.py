"""`test sound patterns`: male1 sings his patterns (teensy_check 14's `n
<n> <hz> <bits>`), female2's microphone reads them (`m 2 <count>`, the
shared `pattern_matching.match`), she is lit while she reads one; and the
sol2 step carrying it.

Per conftest: nothing is started and no port is opened. The run's
setup/loop/setdown are called by hand against a fake Teensy that sings on
a fake clock.
"""
from math import pi, sin
from pathlib import Path

import pytest

from colloquy import light_pattern_timing as timing
from colloquy import pattern_matching
from colloquy.drivers.female.search.read_pattern import ReadPattern
from colloquy.tests.installation_sol2 import TOOL_PRESSES, steps
from colloquy.tests.test_male_voices import LIGHTS_OFF, light_link
from colloquy.tests.test_sound_patterns import PATTERN_PRESSES
from colloquy.tests.test_sound_patterns import TestSoundPatterns as SoundPatterns
from colloquy.tests.test_teensy import TestTeensy as Teensy
from colloquy.tests.test_teensy import pattern_hearing as hearing
from colloquy.tests.test_teensy import sensor_recording, sketch
from colloquy.tests.test_teensy.frequency_sweep import FIVE_PITCHES

from test_microphone_recording import Clock
from test_teensy import built_node

STEP = "female2 reads male1's patterns by sound"
RATE = 20000


# --- the sketch ----------------------------------------------------------------


def test_the_sketch_sings_on_tjs_clock():
    assert sketch.firmware_version() >= sketch.FIRST_VERSION_WITH_PATTERNS == 14
    assert sketch.pattern_bit_seconds() == pytest.approx(timing.BIT_DURATION)
    assert sketch.pattern_cycle_seconds() == pytest.approx(timing.CYCLE_DURATION)
    assert sketch.pattern_max_bits() >= timing.BITS
    assert sketch.pattern_hold_seconds() > hearing.PLAN.__len__() * timing.CYCLE_DURATION
    low, high = sketch.sweep_hz_range()
    assert low <= hearing.PATTERN_HZ <= high
    text = sketch.SKETCH_PATH.read_text(encoding="utf-8")
    assert "n [0-5] [hz] [bits]" in text and "m [1-5] [count]" in text
    assert 2 <= hearing.LISTEN_SAMPLES <= sketch.mic_samples()


def test_the_pitch_is_one_of_the_five_and_sits_on_a_captures_bin():
    assert hearing.PATTERN_HZ in FIVE_PITCHES.hz
    cycles = hearing.PATTERN_HZ * hearing.LISTEN_SAMPLES / sketch.mic_rate_hz()
    assert cycles == int(cycles)
    # Several captures a bit, each well under one.
    assert hearing.LISTEN_SAMPLES / sketch.mic_rate_hz() < timing.BIT_DURATION / 4


# --- the arithmetic ------------------------------------------------------------


def test_the_plan_bits_and_words():
    assert hearing.PLAN[:2] == (None, None)
    assert hearing.PLAN[2:].count(("O",)) == hearing.CYCLES_EACH
    assert hearing.bits_of("male1", ("O",)) == "1100000111"
    assert hearing.drive_words(("O", "P")) == "O+P" and hearing.drive_words(None) == "silence"
    assert hearing.heard_words(("male1", ("P",))) == "male1 P" and hearing.heard_words(None) == "nothing"
    assert set(hearing.patterns()) == {"male1", "male2"}
    assert all(drive for drives in hearing.patterns().values() for drive in drives)


def test_each_cycle_is_judged():
    assert hearing.episode_verdict("male1", ("O",), ("male1", ("O",))) == hearing.RIGHT
    assert hearing.episode_verdict("male1", ("O",), ("male2", ("O",))) == hearing.WRONG
    assert hearing.episode_verdict("male1", ("O",), None) == hearing.MISSED
    assert hearing.episode_verdict("male1", None, None) == hearing.QUIET
    assert hearing.episode_verdict("male1", None, ("male1", ("O",))) == hearing.FALSE


def test_the_threshold_is_a_multiple_of_her_silence_never_of_nothing():
    assert hearing.threshold_mv([0.4, 0.5, 0.6]) == pytest.approx(8 * 0.5)
    assert hearing.threshold_mv([0.0, 0.01]) == pytest.approx(8 * hearing.MIN_FLOOR_MV)
    assert hearing.threshold_mv([]) == pytest.approx(8 * hearing.MIN_FLOOR_MV)


def test_a_1_is_half_the_loudest_of_the_last_cycle_never_under_the_floor():
    assert hearing.bit_threshold_mv(3.0, [1.0, 300.0, 80.0]) == pytest.approx(150.0)
    assert hearing.bit_threshold_mv(3.0, [1.0, 2.0]) == pytest.approx(3.0)
    assert hearing.bit_threshold_mv(3.0, []) == pytest.approx(3.0)


def test_a_ringing_note_is_cut_on_the_first_capture_after_it():
    # 2026-12-18 13:19, cycle 4: the end of a note, one capture apart.
    ear = hearing.Ear(floor=3.0)
    bits = [ear.hear(i * 0.066, level)[0] for i, level in enumerate((268, 261, 80, 48, 13, 6, 1))]
    assert bits == [1, 1, 0, 0, 0, 0, 0]


def test_a_burst_s_start_after_the_silence_is_no_pattern_as_sent():
    """The first runs' fault: 0.75 s into a burst, its first note and the
    ring after it make four 1s after the silence - O rotated, one bit off."""
    patterns = hearing.patterns()
    start = [(i * 0.05, 0) for i in range(24)] + [(1.2 + i * 0.05, 1) for i in range(16)]
    assert pattern_matching.match(start, patterns) == ("male1", ("O",))
    assert pattern_matching.match(start, patterns, rotations=False) is None


RUNS = Path(__file__).parent / "sound_pattern_runs"


@pytest.mark.parametrize("name", ["2026_12_18_13h_19min_44s", "2026_12_18_13h_21min_02s"])
def test_the_first_two_real_runs_read_right_by_the_rule_now(name):
    """Both read O for every pattern when sung (3 of 9 right); their levels,
    judged again, read every burst."""
    run = hearing.read(RUNS / f"{name} male1 to female2.csv")
    assert hearing.verdict(run.episodes).startswith("3 of 9 patterns read right, 6 WRONG")
    assert all(at is None for *_, at in run.rows)  # no threshold column then
    again = hearing.replay(run, "male1")
    assert [e.verdict for e in again] == ["quiet"] + ["right"] * 9
    assert hearing.verdict(again) == "9 of 9 patterns read right; nothing read in silence"


def test_a_saved_run_s_page_says_how_the_rule_now_reads_it(tmp_path):
    source = RUNS / "2026_12_18_13h_19min_44s male1 to female2.csv"
    copy = tmp_path / source.name
    copy.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    run = hearing.PatternRun(owner=None, csv_path=copy)
    assert run.read_again() == "9 of 9 patterns read right; nothing read in silence"


def test_read_pattern_reads_by_the_same_rule(stub_factory):
    from types import SimpleNamespace

    owner = stub_factory(colloquy=SimpleNamespace(readable_light_patterns=hearing.patterns()), owners=[])
    reader = ReadPattern(owner=owner)
    bits = hearing.patterns()["male2"][("P",)]
    step = timing.BIT_DURATION
    reader.sample_buffer.extend(
        (i * step + step * (j + 1) / 7, bit) for i, bit in enumerate(bits) for j in range(6)
    )
    assert reader._try_match() == ("male2", ("P",))


# --- a run against a fake Teensy ----------------------------------------------


class SingingLead:
    """teensy_check 14 on a fake clock: `n 4 <hz> <bits>` sings from now on
    TJ's clock; `m 2 <count>` hears 880 Hz loud while a 1 sounds, faint
    otherwise; each capture costs `cost` seconds."""

    def __init__(self, clock, firmware=14, cost=0.035, deaf=False):
        self.clock = clock
        self.firmware = firmware
        self.cost = cost
        self.deaf = deaf
        self.sent = []
        self.pattern = None        # (bits, since)
        self.closed = False
        self.timeout = None

    def write(self, data):
        self.sent.append(data.decode("ascii").strip())

    def _sounding(self, at):
        if self.pattern is None or self.deaf:
            return False
        bits, since = self.pattern
        into = (at - since) % timing.CYCLE_DURATION
        bit = int(into // timing.BIT_DURATION)
        return bit < len(bits) and bits[bit] == "1"

    def readline(self):
        last = self.sent[-1]
        words = last.split()
        if last == "?":
            return f"teensy_check firmware={self.firmware} board=teensy41\r\n".encode("ascii")
        if last == "n 0":
            self.pattern = None
            return b"pattern off\r\n"
        if words[0] == "n" and len(words) == 4:
            self.pattern = (words[3], self.clock.now)
            return f"pattern {words[1]} {words[2]} {words[3]}\r\n".encode("ascii")
        if words[0] == "p":
            return (b"pixels off" if last == "p 0" else f"pixels {words[1]}".encode("ascii")) + b"\r\n"
        if words[0] == "m" and len(words) == 3:
            count = int(words[2])
            middle = self.clock.now + self.cost / 2
            amplitude = 70 if self._sounding(middle) else 0.1
            self.clock.now += self.cost
            samples = [round(381 + amplitude * sin(2 * pi * 880 * n / RATE) + (n % 3 - 1) * 0.4)
                       for n in range(count)]
            line = f"mic 2 {count} {(count - 1) * 50} " + " ".join(map(str, samples))
            return (line + "\r\n").encode("ascii")
        return b"error commands: ?\r\n"

    def close(self):
        self.closed = True


def run_with(monkeypatch, tmp_path, lead, clock, male="male1"):
    node, _ = built_node(monkeypatch)
    monkeypatch.setattr(sensor_recording, "TEST_RESULTS", tmp_path)
    monkeypatch.setattr(hearing, "RESULTS_FOLDER", tmp_path / hearing.FOLDER_NAME)
    monkeypatch.setattr(node, "recording_refusal", lambda asker=None: None)
    monkeypatch.setattr(node, "_open", lambda: lead)
    recorder = node.patterns_of(male)
    monkeypatch.setattr(recorder, "_clock", clock)
    recorder.setup()
    for _ in range(5000):
        if recorder.has_run:
            break
        recorder.loop()
    recorder.setdown()
    return node, recorder


def test_male1_s_patterns_are_read_and_she_lights(tmp_path, monkeypatch):
    clock = Clock()
    lead = SingingLead(clock)

    node, recorder = run_with(monkeypatch, tmp_path, lead, clock)

    sung = [sent for sent in lead.sent if sent.startswith("n ")]
    assert sung[:2] == ["n 0", "n 0"]
    assert sung[2] == "n 4 880 1100000111" and sung[-2] == "n 4 880 1100010101" and sung[-1] == "n 0"
    assert len(sung) == len(hearing.PLAN) + 1
    # Dark first, lit on each reading, dark at the end.
    lights = [sent for sent in lead.sent if sent.startswith("p ")]
    assert lights[0] == "p 0" and lights[-1] == "p 0"
    assert lights.count("p 2") == 3 * hearing.CYCLES_EACH
    assert lead.closed
    assert recorder._outcome == "9 of 9 patterns read right; nothing read in silence"
    files = list((tmp_path / hearing.FOLDER_NAME).glob("*.csv"))
    assert [f.name.endswith(" male1 to female2.csv") for f in files] == [True]
    run = hearing.read(files[0])
    assert [e.verdict for e in run.episodes] == ["quiet"] + ["right"] * 9
    assert run.episodes[-1] == hearing.Episode(11, "O+P", "male1 O+P", "right")
    assert run.threshold == pytest.approx(8 * hearing.MIN_FLOOR_MV)
    assert any(label == "read male1 P" for _, label in run.marks)
    assert "9 of 9 patterns read right" in dict(recorder.readings())["verdict"]
    assert recorder.last_run().picture("male1's patterns").startswith("<svg")
    assert list(recorder.last_run().files_for_git()) == [f"sound patterns/{files[0].name}"]
    assert node.patterns_of("male2").last_run() is None


def test_a_male_she_cannot_hear_is_missed_and_she_stays_dark(tmp_path, monkeypatch):
    clock = Clock()
    lead = SingingLead(clock, deaf=True)

    _, recorder = run_with(monkeypatch, tmp_path, lead, clock)

    assert "p 2" not in lead.sent
    assert recorder._outcome.startswith("0 of 9 patterns read right, 9 MISSED (O, O, O, P")


def test_an_older_board_is_refused_before_a_note(tmp_path, monkeypatch):
    clock = Clock()
    lead = SingingLead(clock, firmware=13)

    _, recorder = run_with(monkeypatch, tmp_path, lead, clock)

    assert "not teensy_check 14 or later" in recorder._outcome
    assert not any(sent.startswith(("n ", "m ")) for sent in lead.sent)


def test_the_runs_share_the_lead_with_the_recorders(monkeypatch):
    node, _ = built_node(monkeypatch)
    for male in hearing.PATTERN_MALES:
        assert node.patterns_of(male) in node._recorders
    assert set(PATTERN_PRESSES) <= set(Teensy.GUIDE_PRESSES)
    assert set(PATTERN_PRESSES[::3] + PATTERN_PRESSES[2::3]) <= set(node.offered_presses())
    monkeypatch.setattr(type(node.patterns_of("male1")), "is_started", property(lambda self: True))
    assert node.offered_presses() == (PATTERN_PRESSES[1],)


# --- the guide's node ------------------------------------------------------------


class FakeTeensy:
    def __init__(self, running=False):
        self.pressed = []
        self.running = running

    def offered_presses(self):
        if self.running:
            return (PATTERN_PRESSES[1],)
        return PATTERN_PRESSES[::3] + PATTERN_PRESSES[2::3]

    def readings(self):
        return [("can talk", "yes"), ("led", "x"), ("patterns of male1 to female2: verdict", "9 of 9")]

    def press(self, name):
        self.pressed.append(name)
        return "started"

    def light_the_pair(self, female, male, lit):
        return None

    def patterns_of(self, male):
        class Runs:
            def last_run(inner):
                return None
        return Runs()


def test_its_presses_and_readings():
    teensy = FakeTeensy()
    node = SoundPatterns(owner=None, teensy=teensy)
    assert node.name == "test sound patterns" and node.is_started is False
    assert node.offered_presses() == (
        light_link("male1"), light_link("male2"), LIGHTS_OFF,
        PATTERN_PRESSES[0], PATTERN_PRESSES[2], PATTERN_PRESSES[3], PATTERN_PRESSES[5],
    )
    node[light_link("male1")]()
    assert node.press(PATTERN_PRESSES[0]) == "started" and teensy.pressed == [PATTERN_PRESSES[0]]
    assert node._lit is None
    assert [label for label, _ in node.readings()] == [
        "lights", "can talk", "patterns of male1 to female2: verdict",
    ]
    assert SoundPatterns(owner=None, teensy=FakeTeensy(running=True)).offered_presses() == (PATTERN_PRESSES[1],)


# --- the step ------------------------------------------------------------------


def test_the_step_is_44_after_the_five_pitch_sweeps():
    index = steps.KEYS.index(STEP)
    assert index + 1 == 44
    assert steps.KEYS[index - 1] == "sweep each male's speaker at five pitches on female2's microphone"
    step = steps.STEPS[index]
    assert step.tool == "test sound patterns"
    assert set(step.presses) <= set(TOOL_PRESSES[step.tool])
    assert set(step.presses) == {light_link("male1"), LIGHTS_OFF, *PATTERN_PRESSES[:3]}
    for press in (light_link("male1"), PATTERN_PRESSES[0], PATTERN_PRESSES[2]):
        assert press in step.text
    assert f"{hearing.PATTERN_HZ} Hz" in step.text
    assert "14 or later" in step.text and "by hand" in step.text and "torque enabled" in step.text
