"""`test teensy`: the sketch it flashes, the checks it makes, and the
Teensy rows in the USB table.

Per conftest: nothing is started and no port is opened. The sketch is read
for real; the node's methods are called unbound against doubles.
"""
from threading import Event
from time import monotonic
from types import SimpleNamespace

import pytest

from colloquy.refusal import Refused

from colloquy.drivers.arduino import boards
from colloquy.tests.test_teensy import TeensyFlasher, checks, sketch
from colloquy.tests.test_teensy import TestTeensy as TeensyTest


# --- the sketch ----------------------------------------------------------


def test_the_sketch_is_read_out_of_the_ino():
    assert sketch.SKETCH_PATH.is_file()
    assert sketch.firmware_version() == 11
    assert sketch.board_name() == "teensy41"
    assert sketch.blink_fast_seconds() == 5
    assert sketch.chase_seconds() == 7


def test_the_tone_pins_are_the_adapters_copper():
    """Slot n's pin in the sketch is the pin the adapter routes, through its
    translator, to body n's tone net - and so to the backplane's TONE n LED."""
    from colloquy.hardware.electronics import shields_pinout

    _, outputs = shields_pinout.connections()
    copper = {row["signal"]: int(row["teensy"]) for row in outputs if row["kind"] == "tone"}

    assert sketch.tone_pins() == tuple(
        copper[body + "/tone"] for body in shields_pinout.BODIES
    )


def test_the_pixel_and_sensor_pins_are_the_adapters_copper():
    """`p <n>` drives body n's NeoPixel line and `s` answers in the order
    of SENSOR_NAMES: both held to the adapter's routing."""
    from colloquy.hardware.electronics import shields_pinout

    inputs, outputs = shields_pinout.connections()
    pixels = {row["signal"]: int(row["teensy"]) for row in outputs if row["kind"] == "pixel"}
    photos = {
        row["signal"]: int(row["teensy"].split(" / ")[0])
        for row in inputs
        if row["kind"] == "photo"
    }

    assert sketch.pixel_pins() == tuple(
        pixels[body + "/neopixel"] for body in shields_pinout.BODIES
    )
    assert sketch.sensor_pins() == tuple(
        photos[name.replace(" ", "/photosensor/") if " " in name else name + "/photosensor"]
        for name in sketch.SENSOR_NAMES
    )
    assert len(sketch.pixel_counts()) == len(sketch.pixel_pins())


def test_the_bar_ring_pins_are_the_adapters_copper():
    """`p m` lights each male's up-ring on the bar by its net, male1's
    first; 24 pixels each, as colloquy_of_mobiles.ino builds them."""
    from colloquy.hardware.electronics import shields_pinout

    _, outputs = shields_pinout.connections()
    pixels = {row["signal"]: int(row["teensy"]) for row in outputs if row["kind"] == "pixel"}

    assert sketch.bar_ring_pins() == tuple(
        pixels[body + "/bar neopixel"] for body in shields_pinout.BODIES[3:]
    )
    assert sketch.bar_ring_counts() == (24, 24)


def test_the_males_are_lit_and_darkened_together():
    sent = []

    def send(command, expected):
        sent.append((command, expected))

    teensy = SimpleNamespace(_send=send)
    TeensyTest.light_the_males(teensy, True)
    TeensyTest.light_the_males(teensy, False)

    assert sent == [("p m", "pixels males"), ("p 0", "pixels off")]


def test_a_sensor_reply_is_parsed_and_scaled_back_through_the_divider():
    counts = sketch.parse_sensors("sensors " + " ".join(["1023"] * 11))

    assert counts == (1023,) * 11
    # Full scale at the pin is 3.3 V, so 5.5 V at the sensor.
    assert round(sketch.sensor_volts(1023), 2) == 5.5
    assert sketch.parse_sensors("sensors 1 2") is None
    assert sketch.parse_sensors("error commands: ?") is None


def test_a_status_line_is_parsed():
    line = (
        "teensy_check firmware=1 board=teensy41 f_cpu=600000000 "
        "uptime_ms=1234 temp_c=41.3 led=heartbeat"
    )
    fields = sketch.parse_status(line)

    assert fields["firmware"] == "1"
    assert sketch.number(fields, "temp_c") == 41.3
    assert sketch.number(fields, "missing") is None


def test_anything_else_is_not_a_status_line():
    assert sketch.parse_status("") is None
    assert sketch.parse_status("microphone_sampler firmware=2") is None
    assert sketch.parse_status("error commands: ? | e <text> | b") is None


# --- the checks ----------------------------------------------------------


def test_a_board_running_something_else_fails_the_first_check():
    check = checks.answers(None, 1, "teensy41")

    assert not check.passed
    assert "flash" in check.said


def test_an_old_version_fails_and_says_which():
    check = checks.answers({"firmware": "0", "board": "teensy41"}, 1, "teensy41")

    assert not check.passed
    assert "firmware 0" in check.said


def test_a_lost_echo_fails():
    assert not checks.echo(100, 99, [1.0] * 100).passed
    assert checks.echo(100, 100, [1.0] * 100).passed


def test_a_clock_that_runs_fast_fails():
    assert checks.clock_keeps_time(1000, 1005).passed
    assert not checks.clock_keeps_time(1500, 1000).passed


def test_a_nonsense_temperature_fails():
    assert checks.temperature(45.0).passed
    assert not checks.temperature(-200.0).passed
    assert not checks.temperature(None).passed


def test_an_unusual_clock_speed_is_noted_not_failed():
    check = checks.clock_speed(816e6)

    assert check.passed
    assert "not the 600 MHz default" in check.said


# --- the run, against a pretend Teensy -----------------------------------


class FakeTeensyPort:
    """Answers the way teensy_check does, a line per line."""

    def __init__(self, firmware=sketch.firmware_version(), corrupt_echo=False):
        self.firmware = firmware
        self.corrupt_echo = corrupt_echo
        self.replies = []
        self.sent = []

    def write(self, data):
        command = data.decode().strip()
        self.sent.append(command)
        if command == "?":
            self.replies.append(
                f"teensy_check firmware={self.firmware} board=teensy41 "
                f"f_cpu=600000000 uptime_ms={int(monotonic() * 1000)} temp_c=42.0 led=heartbeat"
            )
        elif command.startswith("e "):
            self.replies.append(command + ("x" if self.corrupt_echo else ""))
        elif command == "b":
            self.replies.append("blink fast")
        elif command == "l":
            self.replies.append("tone leds")
        elif command.startswith("p "):
            number = command[2:]
            if " " in number:
                self.replies.append(f"pixel {number}")
            else:
                self.replies.append("pixels off" if number == "0" else f"pixels {number}")
        elif command.startswith("d "):
            self.replies.append(f"data {command[2:]} high")
        elif command == "s":
            self.replies.append("sensors " + " ".join(str(100 + i) for i in range(11)))

    def readline(self):
        return (self.replies.pop(0) + "\r\n").encode() if self.replies else b""


def runner():
    fake = SimpleNamespace(
        _stop_event=Event(),
        _ask=TeensyTest._ask,
        _status=None,
        _status_line=None,
        _checks=[],
        _outcome=None,
        _blinked_at=None,
        _tones_at=None,
    )
    fake._read_status = lambda handler: TeensyTest._read_status(fake, handler)
    return fake


def test_a_good_teensy_passes_and_is_left_blinking():
    fake = runner()
    port = FakeTeensyPort()

    TeensyTest._run_checks(fake, port)

    assert [check.name for check in fake._checks] == [
        "answers",
        "cpu clock",
        "die temperature",
        "usb echo",
        "clock keeps time",
    ]
    assert all(check.passed for check in fake._checks), fake._checks
    assert port.sent[-2:] == ["b", "l"]
    assert fake._blinked_at is not None
    assert fake._tones_at is not None


def test_a_board_that_does_not_answer_stops_after_the_first_check():
    fake = runner()
    port = FakeTeensyPort(firmware=0)

    TeensyTest._run_checks(fake, port)

    assert len(fake._checks) == 1
    assert fake._outcome.startswith("FAILED")
    assert "b" not in port.sent
    assert "l" not in port.sent


def test_a_corrupted_echo_is_caught():
    fake = runner()

    TeensyTest._run_checks(fake, FakeTeensyPort(corrupt_echo=True))

    echo = next(c for c in fake._checks if c.name == "usb echo")
    assert not echo.passed


# --- the USB table and the flasher ---------------------------------------


def port_info(vid, pid, device="COM9"):
    return SimpleNamespace(device=device, vid=vid, pid=pid, description="x", serial_number=None)


def test_a_teensy_is_named_and_kept_off_the_arduino_picker():
    board = boards.identify(port_info(0x16C0, 0x0483))

    assert board.is_teensy
    assert not board.is_arduino
    assert "Teensy" in board.name


def test_a_mega_is_not_a_teensy():
    assert not boards.identify(port_info(0x2341, 0x0042)).is_teensy


def test_the_flasher_wants_a_teensy_and_nothing_else():
    teensy = boards.identify(port_info(0x16C0, 0x0483))
    mega = boards.identify(port_info(0x2341, 0x0042))
    u2d2 = boards.identify(port_info(0x0403, 0x6014))

    assert TeensyFlasher._wrong_kind_of_board(None, teensy) is None
    assert "not a Teensy" in TeensyFlasher._wrong_kind_of_board(None, mega)
    assert "not a Teensy" in TeensyFlasher._wrong_kind_of_board(None, u2d2)


def test_the_flasher_compiles_for_the_teensy_core():
    assert TeensyFlasher.fqbn.fget(None) == "teensy:avr:teensy41"
    assert TeensyFlasher.sketch_folder.fget(None) == sketch.SKETCH_FOLDER


# --- the page ------------------------------------------------------------


def built_node(monkeypatch, ports=()):
    from pathlib import Path

    monkeypatch.setattr(boards, "detect", lambda ports_=None: list(ports))
    params = {"teensy": {"communication port": None, "first run done": {}}, "arduino": {"arduino-cli": None}}
    owner = SimpleNamespace(
        colloquy=SimpleNamespace(params=params),
        params=params,
        owners=[],
        name="manual tests",
        path=Path("tests/manual tests"),
        is_simulated=True,
    )
    return TeensyTest(owner=owner), params


def test_the_page_renders_with_nothing_plugged_in(monkeypatch):
    node, _ = built_node(monkeypatch)

    states = node._snapshot_if_opened(())

    assert "no port chosen" in states["can talk"]["value"]
    assert states["led"]["value"] == "not checked yet"
    assert states["tone leds"]["value"] == "not checked yet"
    assert "MEGA 5V lit" in states["backplane power leds"]["value"]
    assert "the LED blinked" not in node.snapshot_children
    assert "hold TONE 1" not in node.snapshot_children
    with pytest.raises(Refused, match="no port chosen") as raised:
        node.ask_the_board()
    assert [step.label for step in raised.value.steps if step.href] == ["com port"]
    with pytest.raises(Refused, match="refused: no port chosen"):
        node.light_the_tone_leds()


def test_after_the_chase_the_person_answers_and_can_hold_a_slot(monkeypatch):
    node, _ = built_node(monkeypatch)
    sent = []

    def send(command, expected):
        sent.append(command)
        return None

    node._send = send

    assert "TONE 1 to TONE 5" in node.light_the_tone_leds()
    children = node.snapshot_children
    for key in ("the tone LEDs lit 1 to 5", "a tone LED stayed dark", "hold TONE 5"):
        assert key in children

    assert "U1 drives TONE 1-4" in node["a tone LED stayed dark"]()
    assert "Teensy pin 28" in node["hold TONE 5"]()
    assert sent == ["l", "l 5"]
    states = node._snapshot_if_opened(())
    assert "TONE 5 alone" in states["held"]["value"]


def test_the_speaker_pitches_are_the_audio_tables():
    """`t <n>` sounds body n's own pitch: the one its ear listens for."""
    from colloquy.drivers.audio import BODIES, VOICES

    assert sketch.speaker_hz() == tuple(VOICES[body]["hz"] for body in BODIES)
    assert len(sketch.speaker_hz()) == len(sketch.tone_pins())
    assert sketch.speaker_seconds() == 3


def test_each_body_has_a_press_that_plays_its_speaker(monkeypatch):
    from colloquy.drivers.audio import BODIES
    from colloquy.tests.test_teensy import speaker_link

    node, _ = built_node(monkeypatch)
    sent = []
    node._send = lambda command, expected: sent.append((command, expected))

    for body in BODIES:
        assert speaker_link(body) in node.snapshot_children
        assert speaker_link(body) in node.GUIDE_PRESSES
        assert speaker_link(body) in node.offered_presses()

    said = node[speaker_link("male1")]()

    assert sent == [("t 4", "tone 4 160")]
    assert "male1 playing now, 160 Hz" in said
    assert "male1 playing now" in node._snapshot_if_opened(())["speaker"]["value"]


def test_the_picker_offers_no_stand_in(monkeypatch):
    teensy = boards.identify(port_info(0x16C0, 0x0483, device="COM5"))
    node, params = built_node(monkeypatch, ports=[teensy])

    assert node.com_port.ports == ["COM5"]
    node.com_port.set(com_port="COM5")

    assert params["teensy"]["communication port"] == "COM5"
    assert node._why_not_open() is None


# --- before the first run ------------------------------------------------

from colloquy.tests.test_teensy import first_run  # noqa: E402


def step_readings(node):
    states = node._snapshot_if_opened(())
    return {
        key: value["value"]
        for key, value in states.items()
        if key.startswith("before the first run")
    }


def test_every_step_is_shown_with_its_done_link_until_pressed(monkeypatch):
    node, _ = built_node(monkeypatch)

    assert len(step_readings(node)) == len(first_run.STEPS)
    for key in first_run.KEYS:
        assert first_run.done_link(key) in node.snapshot_children
    assert "show the first-run steps again" not in node.snapshot_children


def test_a_step_marked_done_stays_a_moment_then_hides(monkeypatch):
    node, params = built_node(monkeypatch)
    key = first_run.KEYS[0]

    node[first_run.done_link(key)]()

    assert key in params["teensy"]["first run done"]
    shown = step_readings(node)
    assert any("hides in" in text for text in shown.values())
    assert first_run.done_link(key) not in node.snapshot_children

    # Pressed long enough ago: gone, and the way back is offered.
    params["teensy"]["first run done"][key] -= first_run.HIDE_AFTER + 1
    assert len(step_readings(node)) == len(first_run.STEPS) - 1
    assert "show the first-run steps again" in node.snapshot_children

    node["show the first-run steps again"]()
    assert len(step_readings(node)) == len(first_run.STEPS)


def test_hand_edited_nonsense_counts_as_not_done(monkeypatch):
    node, params = built_node(monkeypatch)
    params["teensy"]["first run done"] = {first_run.KEYS[0]: "yesterday"}

    assert len(step_readings(node)) == len(first_run.STEPS)
    params["teensy"]["first run done"] = "garbage"
    assert len(step_readings(node)) == len(first_run.STEPS)


# --- a body's ring and light sensor ---------------------------------------


def talking_node(monkeypatch, port):
    node, _ = built_node(monkeypatch)
    node._refusal = lambda: None
    node._open = lambda: SimpleNamespace(
        write=port.write, readline=port.readline, close=lambda: None
    )
    return node


def test_a_ring_is_lit_and_the_person_answers(monkeypatch):
    port = FakeTeensyPort()
    node = talking_node(monkeypatch, port)

    assert "the NeoPixels lit" not in node.snapshot_children
    said = node["light female1's NeoPixels"]()

    assert port.sent == ["p 1"]
    assert "female1" in said and "50" in said
    assert "the NeoPixels lit" in node.snapshot_children
    assert "Teensy pin 7" in node["the NeoPixels stayed dark"]()
    assert "every data line low" in node["NeoPixels off"]()
    assert port.sent == ["p 1", "p 0"]


def test_two_sensor_reads_show_each_sensor_and_its_change(monkeypatch):
    port = FakeTeensyPort()
    node = talking_node(monkeypatch, port)

    states = node._snapshot_if_opened(())
    assert states["light sensors"]["value"] == "not read yet"

    node["read the light sensors"]()
    node["read the light sensors"]()

    states = node._snapshot_if_opened(())
    assert "count 100" in states["light sensor female1"]["value"]
    assert "+0.00 V since the read before" in states["light sensor male2 D"]["value"]


def test_an_older_sketch_is_told_to_be_flashed(monkeypatch):
    port = FakeTeensyPort(firmware=2)
    port.write = lambda data: port.replies.append("error commands: ? | e <text> | b | l [0-5]")
    node = talking_node(monkeypatch, port)

    with pytest.raises(Refused, match="flash firmware"):
        node["read the light sensors"]()
    with pytest.raises(Refused, match="flash firmware") as raised:
        node["light female2's NeoPixels"]()
    linked = [step.label for step in raised.value.steps if step.href]
    assert linked[0] == "flash the board on tests > manual tests > test teensy > flash firmware"


def test_a_refused_press_is_shown_on_the_page(monkeypatch):
    """2026-11-30, the note on 'check female1': a tree command's answer is
    thrown away, so a press refused by an older sketch looked like a press
    that did nothing."""
    port = FakeTeensyPort(firmware=2)
    port.write = lambda data: port.replies.append("error commands: ? | e <text> | b | l [0-5]")
    node = talking_node(monkeypatch, port)

    with pytest.raises(Refused):
        node["light female1's NeoPixels"]()

    shown = node._snapshot_if_opened(())["last press"]["value"]
    assert shown.startswith("light female1's NeoPixels (")
    assert "flash firmware" in shown


def test_a_data_line_is_held_high_for_a_meter(monkeypatch):
    port = FakeTeensyPort()
    node = talking_node(monkeypatch, port)

    said = node["hold female1's data line high"]()

    assert port.sent == ["d 1"]
    assert "Teensy pin 7 about 3.3 V" in said
    states = node._snapshot_if_opened(())
    assert "DIN" in states["data line"]["value"]


def test_the_next_pixel_is_lit_alone_one_further_at_each_press(monkeypatch):
    """2026-11-30, the note on 'check female2': her first pixel right, the
    second wrong. Walking the line one pixel at a time finds where it
    breaks."""
    port = FakeTeensyPort()
    node = talking_node(monkeypatch, port)

    first = node["light the next pixel of female2 alone"]()
    node["light the next pixel of female2 alone"]()

    assert port.sent == ["p 2 1", "p 2 2"]
    assert "data reaches the strip" in first
    shown = node._snapshot_if_opened(())["pixel alone"]["value"]
    assert shown.startswith("pixel 2 of female2 alone")
    assert "between pixel 1 and pixel 2" in shown

    node["NeoPixels off"]()
    node["light the next pixel of female2 alone"]()
    assert port.sent[-1] == "p 2 1"


def test_a_sensor_that_did_not_move_is_flagged(monkeypatch):
    port = FakeTeensyPort()
    node = talking_node(monkeypatch, port)

    node["read the light sensors"]()
    node["read the light sensors"]()

    shown = node._snapshot_if_opened(())["light sensor female1"]["value"]
    assert shown.endswith("- unchanged")
