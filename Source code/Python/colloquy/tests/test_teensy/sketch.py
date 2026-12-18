# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_teensy/sketch.py

"""What `teensy_check` is, read out of `teensy_check.ino`, and what its
replies say. No node, no port.

The same arrangement as `sampler_sketch.py`: the version this repo would
flash is read from the sketch rather than restated, so the two cannot
drift without the page saying so.
"""
import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

# colloquy/tests/test_teensy/ -> ... -> Source code/
SKETCH_FOLDER = Path(__file__).resolve().parents[4] / "Arduino" / "teensy_check"
SKETCH_PATH = SKETCH_FOLDER / "teensy_check.ino"

# arduino-cli's name for the board, from PJRC's Teensyduino core.
FQBN = "teensy:avr:teensy41"

# What every status line starts with: the sketch naming itself.
STATUS_PREFIX = "teensy_check"


@lru_cache(maxsize=None)
def _define(name):
    """One `#define NAME <token>` out of the sketch, as written."""
    text = SKETCH_PATH.read_text(encoding="utf-8")
    match = re.search(rf"^#define\s+{name}\s+(\S+)", text, re.MULTILINE)
    if match is None:
        raise RuntimeError(f"No #define {name} in {SKETCH_PATH}")
    return match.group(1)


def firmware_version():
    return int(_define("FIRMWARE_VERSION"))


def board_name():
    return _define("BOARD_NAME").strip('"')


def blink_fast_seconds():
    """How long `b` makes the LED flicker for."""
    return int(_define("BLINK_FAST_MS")) / 1000


def _seconds(name):
    return int(_define(name)) / 1000


def tone_step_seconds():
    """How long `l` lights each TONE LED alone."""
    return _seconds("TONE_STEP_MS")


def tone_all_seconds():
    """How long `l` then lights all five together."""
    return _seconds("TONE_ALL_MS")


def tone_hold_seconds():
    """How long `l <n>` keeps one TONE LED lit."""
    return _seconds("TONE_HOLD_MS")


@lru_cache(maxsize=None)
def tone_pins():
    """The Teensy pin of each voice slot, slot 1 first, as the sketch
    drives them (`TONE_PINS[] = {...}`)."""
    text = SKETCH_PATH.read_text(encoding="utf-8")
    match = re.search(r"TONE_PINS\[\]\s*=\s*\{([^}]*)\}", text)
    if match is None:
        raise RuntimeError(f"No TONE_PINS[] in {SKETCH_PATH}")
    return tuple(int(pin) for pin in match.group(1).split(","))


def speaker_hz():
    """The pitch `t <n>` sounds on each slot, slot 1 first."""
    return _array("SPEAKER_HZ")


def speaker_seconds():
    """How long `t <n>` sounds before it goes silent by itself."""
    return _seconds("SPEAKER_MS")


def sweep_hz_range():
    """(lowest, highest): the pitches `t <n> <hz>` takes (firmware 13)."""
    return int(_define("SWEEP_MIN_HZ")), int(_define("SWEEP_MAX_HZ"))


# `t <n> <hz>`, any pitch, exists from teensy_check 13.
FIRST_VERSION_WITH_ANY_PITCH = 13

# `n <n> <hz> <bits>`, a pattern sung, and `m <n> <count>`, a shorter
# capture, exist from teensy_check 14.
FIRST_VERSION_WITH_PATTERNS = 14


def pattern_bit_seconds():
    """How long `n` holds each bit of its pattern."""
    return _seconds("PATTERN_BIT_MS")


def pattern_cycle_seconds():
    """How often `n` starts its pattern again: the burst, then silence."""
    return _seconds("PATTERN_CYCLE_MS")


def pattern_hold_seconds():
    """How long `n` sings before it goes silent by itself."""
    return _seconds("PATTERN_HOLD_MS")


def pattern_max_bits():
    return int(_define("PATTERN_MAX_BITS"))


def chase_seconds():
    """How long a whole `l` lasts: each slot alone, then all together."""
    return tone_step_seconds() * len(tone_pins()) + tone_all_seconds()


@lru_cache(maxsize=None)
def _array(name):
    """One `static const <type> NAME[] = {...};` out of the sketch."""
    text = SKETCH_PATH.read_text(encoding="utf-8")
    match = re.search(rf"{name}\[\]\s*=\s*\{{([^}}]*)\}}", text)
    if match is None:
        raise RuntimeError(f"No {name}[] in {SKETCH_PATH}")
    return tuple(int(value) for value in match.group(1).split(","))


def pixel_pins():
    """The Teensy pin of each body's NeoPixel line, body order (`p <n>`)."""
    return _array("PIXEL_PINS")


def pixel_counts():
    """How many pixels `p <n>` writes on each body's line."""
    return _array("PIXEL_COUNTS")


def bar_ring_pins():
    """The Teensy pin of each male's up-ring on the bar, male1's net first
    (`p m` lights them with both males' body lines)."""
    return _array("BAR_RING_PINS")


def bar_ring_counts():
    return _array("BAR_RING_COUNTS")


def pixel_hold_seconds():
    """How long `p <n>` keeps a body's NeoPixels lit."""
    return _seconds("PIXEL_HOLD_MS")


def pair_hold_seconds():
    """How long `p a <f> <m>` keeps a female and a male lit."""
    return _seconds("PAIR_HOLD_MS")


def data_hold_seconds():
    """How long `d <n>` holds a body's data line high, for a meter."""
    return _seconds("DATA_HOLD_MS")


def sensor_pins():
    """The photosensor pins `s` reads, in the order it answers."""
    return _array("SENSOR_PINS")


# What `s` answers in: 10-bit counts of the Teensy's 3.3 V reference.
SENSOR_FULL_SCALE = 1023
SENSOR_REFERENCE_VOLTS = 3.3
# Every photosensor input is divided before the pin: 100 K series, 150 K
# to GND (SHIELDS.md, the BOM row "photosensor dividers x11"), so the
# sensor's own output is the pin's voltage times 250/150.
DIVIDER_RATIO = 150 / (100 + 150)


# What each of `sensor_pins()` is, in the same order: the net names of
# `shields_pinout`, held to them by the test.
SENSOR_NAMES = (
    "female1", "female2", "female3",
    "male1 A", "male1 B", "male1 C", "male1 D",
    "male2 A", "male2 B", "male2 C", "male2 D",
)


def parse_sensors(line):
    """An `s` reply -> one count per `sensor_pins()`, or None."""
    words = (line or "").split()
    if not words or words[0] != "sensors" or len(words) != len(sensor_pins()) + 1:
        return None
    try:
        return tuple(int(word) for word in words[1:])
    except ValueError:
        return None


def sensor_volts(count):
    """A count -> the sensor's own output, in volts, before the divider."""
    return count / SENSOR_FULL_SCALE * SENSOR_REFERENCE_VOLTS / DIVIDER_RATIO


def mic_pins():
    """The Teensy pin of each body's raw microphone (`m <n>`), body order."""
    return _array("MIC_PINS")


def mic_rate_hz():
    """The rate `m <n>` paces its reads at, as asked of the sketch. The
    reply's own timing is what a recording uses (`parse_capture`)."""
    return int(_define("MIC_RATE_HZ"))


def mic_samples():
    """How many reads one `m <n>` sends back."""
    return int(_define("MIC_SAMPLES"))


# `m <n>` exists from teensy_check 12.
FIRST_VERSION_WITH_MICROPHONES = 12


class Capture(NamedTuple):
    """One `m <n>` reply: which body, the reads, and their real rate."""
    body_number: int
    samples: tuple
    # From the sketch's own clock: (count - 1) reads over the microseconds
    # between the first and the last.
    sample_rate: float


def parse_capture(line, body_number=None):
    """An `m <n>` reply -> a `Capture`, or None for anything else (an
    older sketch's error line, a cut-off reply, another body's)."""
    words = (line or "").split()
    if len(words) < 5 or words[0] != "mic":
        return None
    try:
        number, count, micros = int(words[1]), int(words[2]), int(words[3])
        samples = tuple(int(word) for word in words[4:])
    except ValueError:
        return None
    if count < 2 or len(samples) != count or micros <= 0:
        return None
    if body_number is not None and number != body_number:
        return None
    return Capture(number, samples, (count - 1) * 1e6 / micros)


def count_volts(count):
    """A raw count of a mic pin -> volts at the pin (no divider there)."""
    return count / SENSOR_FULL_SCALE * SENSOR_REFERENCE_VOLTS


def describe():
    """One line for the page: what would be on the board if flashed now."""
    return f"teensy_check firmware {firmware_version()} for a Teensy 4.1"


def parse_status(line):
    """A `?` reply -> its fields as a dict of strings, or None.

    None for anything that is not this sketch's status line - which is
    the finding, not an error: another sketch, or nothing, is on the board.
    """
    if not line or not line.startswith(STATUS_PREFIX + " "):
        return None
    fields = {}
    for piece in line.split()[1:]:
        name, sep, value = piece.partition("=")
        if sep:
            fields[name] = value
    return fields


def number(fields, name):
    """One numeric field out of `parse_status`'s dict, or None."""
    try:
        return float(fields[name])
    except (KeyError, TypeError, ValueError):
        return None
