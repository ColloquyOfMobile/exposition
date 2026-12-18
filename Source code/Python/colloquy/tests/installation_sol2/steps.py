# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/installation_sol2/steps.py

"""The installation of PCB solution 2, step by step. Pure: text only.

**Solution 2 (sol2)** is the shields backplane with the Teensy 4.1 adapter
in its computing slot and the analyser slot empty: `shields` section 0's
step 2 and section 10's bring-up, done in the room. What it leaves out on
purpose is anything that needs **firmware 5** (the Teensy's port of the
installation's firmware), which is not written yet: NeoPixels, photo-
sensors, voices and hearing cannot be driven by the piece until it is.
A newly plugged body's NeoPixels and light sensor are still checked, one at a
time, by `teensy_check` (firmware 3: `p <n>`, `s`). The last step says
what waits, so the guide never looks finished early.

Every number is a document's, named where it is used: `shields` (SHIELDS.md
under `hardware > electronics`), the backplane's copper (`circuit.json`),
the body boards' READMEs, `params["audio"]["amplifier max supply volts"]`.
A step that needs a measurement nobody has a source for says to measure
and write it down, not what it should be.

The **key** of a step is what the record stores, so it is never reworded;
the title and the text may be. Order is the tuple's order.
"""
from typing import NamedTuple
from urllib.parse import quote

from colloquy.drivers import audio


class Step(NamedTuple):
    key: str
    phase: str
    text: str  # markdown
    before_picture: str = ""
    # A test beside the guide (by its name in `manual tests`) whose
    # presses and readings the step's page carries, so the check it asks
    # for is done from the step itself.
    tool: str = ""
    # Which of the tool's guide presses this step carries; empty for all.
    presses: tuple = ()


def page(path, text=None):
    """A markdown link to a node of the tree, by its path under /app."""
    return f"[{text or path.split('/')[-1]}](/app/{quote(path)})"


TEST_TEENSY = page("tests/manual tests/test teensy")
CONFIGURATION = page("hardware/main pcb/configuration", "hardware > main pcb > configuration")
MOTORS = page("hardware/motors", "hardware > motors")
SHIELDS = page("hardware/electronics/shields", "shields")

# The power row, as its silkscreen names it. `shields` 6b calls the third
# pin `MEGA 5V`; the board prints `USB`, and prints "MEGA 5V (COMPUTING
# USB)" in the middle of the board beside TP32, a bare pad next to JP1
# (2026-11-24: probed there, it read as a short to GND).
POWER_ROW = (
    "The power test pins are the row top right, under the three green "
    "LEDs, printed **`5V`, `12V`, `USB`, `GND`**: `USB` is MEGA 5V, the "
    "computing shield's own 5 V. **Not** the `MEGA 5V (COMPUTING USB)` "
    "label in the middle of the board: that names `TP32`, a bare pad, and "
    "4 mm from it is `JP1`, the AGND-GND bond, which is GND - a probe on it "
    "reads a short."
)

NEVER_12V_ON_J2 = (
    "**Never 12 V into `J2` or `J6`.** The backplane's `+5V` feeds every NeoPixel, "
    "every body's amplifier and every microphone. The amplifier module is "
    "recorded at **5.0 V maximum** (`params[\"audio\"][\"amplifier max supply "
    "volts\"]`) and a GF1002 has already been destroyed by a supply above it."
)

# J6, the screw terminal's landing (`J2`'s twin, in parallel with it: the
# board's only other way in for the rack's 5 V). It has no silkscreen at
# all, so the guide names its holes: rows top then bottom as the front is
# seen, columns from the power row's side to the board's right edge. Held
# to the copper by a test (`backplane-front.json`'s `holes`).
J6_ROWS = (
    ("+5V", "+5V", "GND"),
    ("+5V", "GND", "GND"),
)

POWER_OFF = (
    "Everything unpowered first: the rack supply out of `J2` (or out of "
    "the jack adapter on `J6`'s lead), the Teensy's "
    "USB lead out, the servo supply off. `shields` section 10: change "
    "anything only with both off, and power both back up together."
)

# female3's cable does not come from the rack: `A-J3` goes up to `center`
# on the bar, which hands her her own cable. `center`'s connectors as
# (ref, label on the board), held to its copper by a test, which also checks
# she needs nothing from `B-J4`.
CENTER_FROM_A = ("J3", "to electronic box A")
CENTER_TO_FEMALE3 = ("J1", "to female static")
CENTER_LATER = (("J6", "to electronic box B"), ("J4", "to male 1"), ("J7", "to male 2"))
CENTER_SERVO_TAP = ("J2", "dxl center")


def _through_center(body, connector):
    later = ", ".join(f"`{ref}` ({label})" for ref, label in CENTER_LATER)
    return (
        f"**{body}'s signals go through `center`**, the board on the bar "
        "(`cad boards` has its picture). Three cables, all of them:\n\n"
        f"1. the rack's `{connector}` to `center` `{CENTER_FROM_A[0]}` "
        f"({CENTER_FROM_A[1]});\n"
        f"2. `center` `{CENTER_TO_FEMALE3[0]}` ({CENTER_TO_FEMALE3[1]}) to "
        f"{body}'s `female static` `J1`, at her joint;\n"
        f"3. her `female static` `J3` down to her `female base`.\n\n"
        "**The rack's two cables swap sides.** On the backplane `A-J3` is "
        "the left of the two on the bottom edge, `B-J4` the right. On "
        "`center`, with its `Center` silkscreen the right way up, "
        f"`{CENTER_FROM_A[0]}` (A) is the right one of the two on the "
        f"bottom edge and `{CENTER_LATER[0][0]}` (B) the left. Both are "
        "DSUB-15 sockets and either cable fits either, so follow the cable "
        "from `A-J3` by hand to the bar (or tag it at the rack first).\n\n"
        f"Leave `center`'s {later} unplugged: {body} uses nothing on `B-J4`, and the "
        "males come later. `center` also taps the bar's servo "
        f"(`{CENTER_SERVO_TAP[0]}`, {CENTER_SERVO_TAP[1]}): from now on it "
        "has 12 V and the bus whenever the servo supply is on, torque off "
        "until something turns it on.\n\n"
    )


def _plug_in_female(body, connector):
    via_center = connector == "A-J3"
    return Step(
        f"plug in {body}",
        "the bodies",
        f"{POWER_OFF}\n\n"
        + (
            _through_center(body, connector) if via_center
            else f"Plug {body}'s harness in (`{connector}` on the backplane). "
        )
        + "Her body board is the female base v2: the GF1002 amplifier sits in "
        "its socket on 5 V only, the servo on 12 V.\n\n"
        "Power up and, for the first minute:\n\n"
        "- `5V` test pin still 4.75-5.25 V (write it in the note: each body "
        "adds load).\n"
        "- Nothing warm: touch the amplifier module and the servo after a "
        "minute. A smell or a hot part: everything off.\n"
        "- Its NeoPixels **stay dark**: `teensy_check` writes every line "
        "dark when it starts, and the line's 100 K pull-down holds it low "
        "otherwise.\n\n"
        "Then the next step checks what it does: servo, NeoPixels, light "
        "sensor.",
    )


# What the Teensy check offers a body's check step: its NeoPixels, its data
# line held for a meter, and the light sensors. Names as `test teensy` gives
# them (held by a test).
def _body_presses(body):
    return (
        f"light {body}'s NeoPixels",
        "NeoPixels off",
        "the NeoPixels lit",
        "the NeoPixels stayed dark",
        f"hold {body}'s data line high",
        f"light the next pixel of {body} alone",
        "read the light sensors",
    )


def _check_female(body, connector):
    u2d2 = page(f"drivers/u2d2/{body}", f"drivers > u2d2 > {body}")
    own = page(f"drivers/{body}", f"drivers > {body}")
    return Step(
        f"check {body}",
        "the bodies",
        f"Everything {body} does, on {body} alone, before the next body is "
        "plugged in. The power stays on from the step before.\n\n"
        f"**Her servo.** On {u2d2}: `init hardware` answers without an "
        "error (it sets extended position mode and turns the torque on), "
        "and `temperature` and `position` each read a number. If it says "
        "the servo bus was never opened: pick the U2D2's lead (the FTDI "
        f"device) under `com port` on {page('drivers/u2d2', 'drivers > u2d2')}, "
        "or press `the motors are back` on "
        f"{MOTORS} if the chain is noted unplugged; either opens the bus "
        "without a restart. Then on "
        f"{own}, before anything moves: her `angle` against where she "
        "really stands in the room. Her turn count was lost with her "
        "power, so if they disagree: `torque enabled` to 0 on "
        f"{u2d2}, turn her to her origin by hand, press `set current "
        f"position as dxl origin` on {own}, then `init hardware` again. "
        "Only then a small move: `angle` to 10, she turns 10 degrees and "
        "stops; back to 0.\n\n"
        f"**Her NeoPixels** - a strip, not a ring: head, body and feet on "
        f"one line of 50. Press `test teensy: light {body}'s NeoPixels` "
        "below: every pixel dim white for 10 s, then dark. Then `test "
        "teensy: the NeoPixels lit` or `test teensy: the NeoPixels stayed "
        "dark`, which says where to look. Every press's answer shows as "
        "`test teensy: last press` - read it if nothing happens.\n\n"
        "**If they stay dark**, or only the first pixel lights (often "
        "green: noise, not data), meter the line: press `test teensy: "
        f"hold {body}'s data line high` and follow `test teensy: data "
        "line` from the Teensy to the strip's DIN; at the backplane that "
        f"is `{connector}` pin {DSUB_NEOPIXEL_PIN} against pin "
        f"{DSUB_GND_PIN} (GND). The first point at 0 V is past the break. "
        "Write where it stopped in the note.\n\n"
        "**If the first pixel is right and the next ones are not** "
        "(2026-11-30, female2: first white, second green, the rest dark) "
        "the data reaches the strip, so the line is not the fault. Press "
        f"`test teensy: light the next pixel of {body} alone` again and "
        "again: pixel 1, 2, 3 ... each alone, dim white. The first one "
        "that is not white and alone is where the chain breaks - read "
        "`test teensy: pixel alone`. Still dark after that: write "
        "it down and mark this step done anyway - "
        f"`{COMPARE_FEMALES}` locates the fault against another female.\n\n"
        "**Her light sensor.** Press `test teensy: read the light sensors` "
        "with the room as it is, then cup a hand over her sensor and press "
        f"it again: `test teensy: light sensor {body}` changes clearly, "
        "and no other sensor moves more than it did between two reads "
        "with nothing changed. Nobody has measured what a covered sensor "
        "reads yet: write both readings in the note.\n\n"
        "**If her count does not move** (`- unchanged` after it; "
        "2026-11-30: female1 and female2 both sat at 16 counts, about "
        "0.09 V at the sensor): meter at the backplane, harness in, "
        f"`{connector}` pin {DSUB_PHOTOSENSOR_PIN} to pin {DSUB_GND_PIN}, "
        "lit and then covered, and pin "
        f"{DSUB_5V_PIN} to pin {DSUB_GND_PIN}, the sensor's supply:\n\n"
        f"- pin {DSUB_PHOTOSENSOR_PIN} moves: the sensor works, and the "
        "fault is between the connector and the Teensy (the adapter's 100 K "
        "/ 150 K divider, the Teensy pin);\n"
        f"- pin {DSUB_5V_PIN} not about 5 V: the sensor has no supply - the "
        "harness or the body board;\n"
        f"- pin {DSUB_5V_PIN} at 5 V and pin {DSUB_PHOTOSENSOR_PIN} near 0 V "
        "either way: the sensor's output is held down. The backplane has "
        "a 10 K footprint from each photosensor line to AGND (`RP1`-"
        "`RP11`), not fitted since 2026-12-03: fitted, it held female1 at "
        "4 counts where the old Mega read about 300. If hers is fitted, "
        "take it off and read again: moving now means it was the 10 K "
        "(write what it reads lit and covered); still 0 V means the "
        "sensor itself.\n\n"
        "The NeoPixels, the data line, the pixel-by-pixel press and the "
        "sensor need `teensy_check` firmware 6; if "
        f"`test teensy: firmware` says otherwise, `flash firmware` on "
        f"{TEST_TEENSY}.",
        tool="test teensy",
        presses=_body_presses(body),
    )


# The females' backplane connectors. J5 and J1 are DSUB-15s with the same
# pin roles, so one female's harness works in the other's: NeoPixel data on
# pin 13, photosensor on 5, +5V on 15, GND on 0 and 8 (held to the copper by
# a test).
FEMALE_CONNECTORS = (("female1", "J5"), ("female2", "J1"), ("female3", "A-J3"))
DSUB_NEOPIXEL_PIN = 13
DSUB_PHOTOSENSOR_PIN = 5
DSUB_5V_PIN = 15
DSUB_GND_PIN = 8
# The microphone's line (through RM 4.7 K to mic direct and the Teensy),
# and +12V, the pin between it and GND.
DSUB_MICROPHONE_PIN = 6
DSUB_12V_PIN = 7
COMPARE_FEMALES = "compare female1 and female2"


# --- on the bench ------------------------------------------------------
# 2026-11-30: female1's and female2's strips lit at most their first pixel
# and both light sensors sat at 16 counts, in the room. The backplane goes
# to the bench, where nothing but it, the adapter and the Teensy is on the
# lines, and comes back once the bench has said whether it is at fault.

# The adapter's U2 (SN74LV4T125, powered from the Teensy's USB 5 V on pin
# 14): which channel carries each female's NeoPixel line, as (in, out).
# Held to the adapter's copper by a test.
U2_NEOPIXEL_CHANNELS = {"female1": (5, 6), "female2": (9, 8)}
U2_SUPPLY_PIN = 14

# What a 10 K source reads into the adapter's 100 K + 150 K divider alone
# (RP1-RP11 not fitted), from the 5 V it is fed with: 250 K / 260 K.
_DIVIDER = 100 + 150
THROUGH_10K_SHARE = _DIVIDER / (10 + _DIVIDER)
# The same with a 10 K load still fitted on the line: 9.6 K / 19.6 K.
_WITH_LOAD = 1 / (1 / 10 + 1 / _DIVIDER)
LOADED_SHARE = _WITH_LOAD / (10 + _WITH_LOAD)

BENCH = "on the bench"
BACK_IN_THE_RACK = "back in the rack"

# The female base board's JST EH sockets the bench step plugs into, and
# their pins by role. Held to `harness.read("female base")` by a test.
FEMALE_BASE_NEOPIXEL_JST = "J5"
FEMALE_BASE_PHOTOSENSOR_JST = "J4"
FEMALE_BASE_JST_PINS = {"GND": 1, "5V": 2, "signal": 3}
HARNESS_ON_THE_BENCH = "bench: a female's harness and base board"
WIDER_PULSE = "bench: the wider NeoPixel pulse"


def _bench_presses(*names):
    presses = []
    for body, _ in FEMALE_CONNECTORS[:2]:
        for name in names:
            presses.append(name.format(body=body))
    return tuple(dict.fromkeys(presses))


def _harness_on_the_bench(body, connector):
    """2026-11-30 on the bench: a known RGBW strip on `J5` lit every pixel
    white and two chained RGB rings decoded every byte, so female1's line
    is good from the Teensy to her connector and the room's dark strip is
    past it. The harness comes to the bench, one board at a time."""
    pins = FEMALE_BASE_JST_PINS
    jst = (
        f"pin {pins['GND']} GND, pin {pins['5V']} 5 V, pin {pins['signal']}"
    )
    return Step(
        HARNESS_ON_THE_BENCH,
        BENCH,
        f"Only once 'bench: a strip on the connector' lit every pixel on "
        f"`{connector}`: the backplane is cleared, so the fault is in "
        f"{body}'s harness - her cable to `female static` (at her joint), "
        "the cable through the joint to `female base` (inside her), the "
        "base board - or her own strip. Unmount `female base` from inside "
        "her, bring the boards and cables to the bench and add them one at "
        "a time, the known-good strip always at the far end; the first "
        "piece after which it stops lighting is the fault. Whatever passed "
        "on the connector passes here: an RGB ring's off, green, red, blue "
        "is as good as an RGBW strip's white.\n\n"
        "Between each change: the bench supply off and the Teensy's USB "
        "out, both back together.\n\n"
        f"1. Her cable from `{connector}` to `female static`'s `J1`, its "
        "`J3` metered: pin 15 to pin 8 about 5 V; then `test teensy: hold "
        f"{body}'s data line high` and pin 13 about 5 V.\n"
        "2. The cable through the joint, `female static` `J3` to `female "
        f"base` `J7`. On `female base`'s NeoPixel socket "
        f"`{FEMALE_BASE_NEOPIXEL_JST}` (JST EH: {jst} data in) the same "
        "two readings. The joint's cable is the one that has been twisted "
        "for years: flex it while the meter is on.\n"
        f"3. The known-good strip on `{FEMALE_BASE_NEOPIXEL_JST}` (its "
        f"GND, 5 V and DIN on pins {pins['GND']}, {pins['5V']}, "
        f"{pins['signal']}): `test teensy: light {body}'s NeoPixels`. "
        "Every pixel lit: the harness is good, and her strip is the fault.\n"
        f"4. Her own strip on `{FEMALE_BASE_NEOPIXEL_JST}`: `light "
        f"{body}'s NeoPixels`, then `light the next pixel of {body} alone` "
        "pixel by pixel; the first one that does not light alone is where "
        "her strip breaks (an unlit pixel looks white: look for light). If "
        "it lights every pixel here, the fault was a contact in the room "
        "and the cables were reseated.\n\n"
        f"Her light sensor on `{FEMALE_BASE_PHOTOSENSOR_JST}` (JST EH: {jst} "
        "sensor out): pin 2 about 5 V, then `test teensy: read the light "
        "sensors` with a hand over the sensor and without - it should move.\n\n"
        "Write where it stopped in the note.",
        tool="test teensy",
        presses=(
            f"hold {body}'s data line high",
            f"light {body}'s NeoPixels",
            f"light the next pixel of {body} alone",
            "the NeoPixels lit",
            "the NeoPixels stayed dark",
            "NeoPixels off",
            "read the light sensors",
        ),
    )


def _wider_pulse(body, connector):
    """2026-12-01 on the bench: past about 1.5 m of cable a strip lit its
    first pixel only, from the Teensy, where the Mega had driven the same
    harness for years. `teensy_check` 6 holds a NeoPixel "0" high 350 ns
    instead of the library's 250 ns; this step says whether that is enough."""
    return Step(
        WIDER_PULSE,
        BENCH,
        "What 'bench: a female's harness and base board' found: a strip "
        "lights every pixel on a short lead and only its first past about "
        "1.5 m. Both firmwares send 800 kHz, but the Teensy's library holds "
        'a "0" high for 250 ns (the Mega: 312 ns), and the backplane puts '
        "330 R in series with the line (the old box had none): the cable's "
        "capacitance rounds the short pulse away. `teensy_check` 6 sends "
        "350 ns for a 0 and 700 ns for a 1, mid-spec for SK6812 and "
        "WS2812B alike.\n\n"
        f"{POWER_OFF}\n\n"
        f"1. On {TEST_TEENSY}: `flash firmware`, then `ask the board`: it "
        "must say `firmware=14` (6 was the first to send these pulses; "
        "every later one keeps them).\n"
        f"2. The failing setup again: backplane `{connector}` → the long "
        f"lead (the one that failed) → `female base` `J7`, a strip on its "
        f"`{FEMALE_BASE_NEOPIXEL_JST}`. `test teensy: light {body}'s "
        f"NeoPixels`, then `light the next pixel of {body} alone` along "
        "the strip.\n"
        "3. If it lights: the longest lead to hand, and then her own "
        "harness as in the room (her cable, `female static`, the joint's "
        "cable).\n\n"
        "- **Every pixel, on the longest lead**: the pulse was the fault. "
        "Write the longest length that passed; the installation's "
        "firmware 5 must send the same pulses.\n"
        "- **Still the first pixel only**: next `T0H_NS 400` in "
        "`teensy_check.ino` (the WS2812B's nominal, still inside the "
        "SK6812's range); then the hardware: `RN1` (330 R, female1's line) "
        "bridged with a wire to see whether the series resistor is what "
        "slows the edges.\n\n"
        "Write the lead lengths and what each lit in the note.",
        tool="test teensy",
        presses=(
            "ask the board",
            f"light {body}'s NeoPixels",
            f"light the next pixel of {body} alone",
            "the NeoPixels lit",
            "the NeoPixels stayed dark",
            "NeoPixels off",
        ),
    )


RECORD_SENSORS = "record the light sensors while flashing a light"
RECORDINGS = page(
    "tests/manual tests/test teensy/record the light sensors/recordings",
    "recordings",
)


def _record_sensors(first, second):
    """2026-11-30, 'check female2': female1's and female2's light sensors
    both read count 16 whatever the light. One read cannot tell a dead
    sensor from one that barely moves; three minutes of reads can, and
    the file is kept for working through afterwards."""
    return Step(
        RECORD_SENSORS,
        BENCH,
        f"'check {second}' found {first}'s and {second}'s light sensors "
        "stuck at count 16 (of 1023, about 0.09 V at the sensor through the "
        "backplane's divider). This records every light sensor for three "
        "minutes, about ninety reads a second, while you flash a light at "
        f"one: **{first} first**, then {second}. Wherever the backplane is "
        "now, on the bench or back in the rack: the body's harness must "
        "reach its connector.\n\n"
        f"1. `test teensy: ask the board`: it must say `teensy_check` "
        "(3 or later answers `s`).\n"
        f"2. Stand at {first} with a torch or a phone light. Press `test "
        "teensy: start recording the light sensors`.\n"
        "3. For the three minutes: dark for about ten seconds, then the "
        "light straight at her sensor for about five, again and again. "
        "Once, cover the sensor with your hand. Once, hold the light right "
        "against it. Roughly when you did what, in the note.\n"
        "4. It stops by itself (`test teensy: stop recording the light "
        f"sensors` stops sooner, keeping what was read). The file is under "
        f"{RECORDINGS}: open it for each sensor's range, its graphs (each "
        "body's sensors together, and each sensor alone, to page and zoom) "
        "and its download. The last run's graphs are also drawn here, "
        "under the readings, once it has stopped.\n"
        f"5. The same for {second}.\n\n"
        "- **Her count moves with the light**: the sensor and its line "
        "work; 16 was the level it sits at, and the file says how far a "
        "light takes it.\n"
        "- **Flat at 16 the whole run** (the page says `flat`): no light "
        "reaches the input. Then 'bench: the photosensor inputs': meter "
        "the sensor's 5 V and signal at her base board, and the divider "
        "at the Teensy pin.\n"
        "- **Low, and barely moving** (2026-12-03, female1: 4 counts at "
        "rest, 50 at most, where the old Mega read about 300 and 430): "
        "the backplane's 10 K loads `RP1`-`RP11` hold the sensors' output "
        f"down. The next step, '{TAKE_OFF_FIRST_LOAD}', takes {first}'s "
        "off.\n\n"
        "Write each file's name and what it showed in the note.",
        tool="test teensy",
        presses=(
            "ask the board",
            "start recording the light sensors",
            "stop recording the light sensors",
            "read the light sensors",
        ),
    )


# --- the photosensor loads -------------------------------------------------
# 2026-12-03, 'record the light sensors while flashing a light': through
# the backplane's 10 K from each photosensor line to AGND the Teensy read
# female1 at 4 counts at rest and 50 at most, where the old Mega read about
# 300 and 430. The design has them not fitted since; the board in hand
# still carries them, and they come off, female1's first.
#
# Each female's load, by reference: pad 1 on her photosensor line, pad 2 on
# AGND. They sit in two rows under the computing slot, RP1-RP6 on top and
# RP7-RP11 below, every printed name 2.7 mm above its own part - RP1's
# above and to the right - so the `RP7` printed under RP1 is the next row's.
# Held to the copper and to the plot by tests.
PHOTOSENSOR_LOADS = {"female1": "RP1", "female2": "RP2", "female3": "RP3"}
ALL_LOADS = tuple(f"RP{n}" for n in range(1, 12))
TOP_ROW = ALL_LOADS[:6]
# 2026-12-03, taking them off: a few mm of RP4's pad and track were torn
# away, so RP4 can never be fitted again on this board (it is DNP anyway).
# On the copper that front track is a 1.1 mm stub from RP4's pad 1 to a via
# at (170.2, 171.0) - and that via is where male1's sensor A line changes
# layers: In1 to `A-J3` pin 14, In2 to the computing slot's A8. Pad and
# stub alone cost nothing; a lifted via cuts sensor A from the Teensy. So
# 'mount and plug in male1' checks the line before the sensor is trusted.
DAMAGED_LOAD = "RP4"
DAMAGED_LINE = ("male1", "A", "A-J3", 14)
A_J3_5V_PIN = 9
A_J3_GND_PIN = 0
TAKE_OFF_FIRST_LOAD = "take off female1's photosensor load RP1"
TAKE_OFF_THE_OTHER_LOADS = "take off the other photosensor loads RP2-RP11"


def _damaged_line_check():
    body, sensor, connector, pin = DAMAGED_LINE
    return (
        f"\n\n**Sensor {sensor} first, before the harness goes in** "
        f"(2026-12-03: `{DAMAGED_LOAD}`'s pad and track were torn off "
        f"taking it out; its via, 1 mm away, is where {body}'s sensor "
        f"{sensor} line changes layers). Harness out, the rack on, a wire "
        f"from `{connector}` pin {pin} to pin {A_J3_5V_PIN} (+5V): `test "
        f"teensy: read the light sensors`, and `light sensor {body} "
        f"{sensor}` reads near the top of its range; the wire to pin "
        f"{A_J3_GND_PIN} (GND) instead: near 0. Both: the line is whole. "
        f"Stuck at 0 either way: the via is open - a fine wire from "
        f"`{connector}` pin {pin}'s solder joint (back of the board) to "
        f"the computing slot's `A8` restores it; write which in the note. "
        f"`{DAMAGED_LOAD}` itself stays empty for good."
    )


def _take_off_first_load(body, connector):
    ref = PHOTOSENSOR_LOADS[body]
    below = ALL_LOADS[len(TOP_ROW)]
    beside = ALL_LOADS[1]
    return Step(
        TAKE_OFF_FIRST_LOAD,
        BENCH,
        f"'{RECORD_SENSORS}' (2026-12-03): {body} read 4 counts at rest "
        "and 50 at most, where the old Mega read about 300 and 430. Each "
        "photosensor line has a 10 K to AGND on the backplane (`RP1`-"
        "`RP11`), which holds the sensor's output down; the design has "
        f"them not fitted since that day, this board still carries them. "
        f"**{body}'s alone first** (`{ref}`), so her reading says whether "
        "it was the load before the other ten come off.\n\n"
        f"{POWER_OFF}\n\n"
        f"**1. Find it.** The eleven loads are two rows of small resistors "
        "(0603) under the computing slot: `RP1`-`RP6` on top, `RP7`-`RP11` "
        f"below. `{ref}` is the **top row's left end**. Every name is "
        "printed just **above its own part** - and `RP1`'s above and to "
        f"its right: the `{below}` printed right under `{ref}` names the "
        f"part below it, not {ref}. If the adapter hides the rows, take it "
        "off as in 'unplug and take the adapter off'.\n\n"
        f"**2. Beep it before the iron.** Meter on continuity, nothing "
        f"powered: one probe on `{connector}` pin {DSUB_PHOTOSENSOR_PIN} "
        f"({body}'s photosensor), the other on `{ref}`'s **lower** pad: it "
        f"**beeps**. The same probe on `{beside}`'s and `{below}`'s lower "
        f"pads: **silent**. If `{ref}` does not beep, stop: it is not "
        f"{body}'s.\n\n"
        f"**3. Meter across it**, its two pads, and write the reading in "
        "the note: about 10 K or a little under (the adapter's divider, "
        "if on, sits beside it).\n\n"
        f"**4. Off.** Both pads hot at once (a blob of solder across the "
        "part, or two irons, or hot tweezers), lift it, and wick the pads "
        "flat. Nothing across the empty pads. Meter across them again: "
        "much higher than in 3 - write it.\n\n"
        f"**5. Her sensor.** Everything back as it was (the adapter on, "
        f"{body}'s harness reaching `{connector}`), then power up. `test "
        "teensy: read the light sensors` with the room as it is, then a "
        f"hand over her sensor, then a torch on it: `test teensy: light "
        f"sensor {body}`. Then, for the file, `test teensy: start "
        "recording the light sensors` with the torch as in the step "
        "before.\n\n"
        "- **It moves clearly now** (far above 4 lit, back down covered): "
        "it was the load. Next step: the other ten.\n"
        "- **Still low and flat**: not the load alone - 'bench: the "
        f"photosensor inputs', and meter `{connector}` pin "
        f"{DSUB_PHOTOSENSOR_PIN} to pin {DSUB_GND_PIN} lit and covered.\n\n"
        "Write the three counts (room, covered, torch) and the file's "
        "name in the note.",
        tool="test teensy",
        presses=(
            "ask the board",
            "read the light sensors",
            "start recording the light sensors",
            "stop recording the light sensors",
        ),
    )


def _take_off_the_other_loads():
    body, connector = FEMALE_CONNECTORS[1]
    pairs = f"`{PHOTOSENSOR_LOADS[body]}` to `{connector}` pin {DSUB_PHOTOSENSOR_PIN} ({body})"
    return Step(
        TAKE_OFF_THE_OTHER_LOADS,
        BENCH,
        f"Only once '{TAKE_OFF_FIRST_LOAD}' found female1's sensor moving "
        "without it: the same for the other ten, `RP2`-`RP11`, which "
        "carry female2, female3 and the males' four sensors each.\n\n"
        f"{POWER_OFF}\n\n"
        "One at a time, as for `RP1`: name printed **above** the part, "
        "across it about 10 K before, lifted, the pads wicked flat, much "
        "higher after. Top row left to right `RP2`-`RP6`, then the bottom "
        "row `RP7`-`RP11`. The one that can be beeped to its line before "
        f"the iron: {pairs}, lower pad.\n\n"
        "When all eleven are off: no part left in either row, and every "
        "pair of pads far above 10 K. Power up, `test teensy: read the light "
        "sensors` with a hand over female2's sensor and without: it moves "
        "now as female1's did. Write it in the note.",
        tool="test teensy",
        presses=("read the light sensors",),
    )


def _bench_steps():
    (first, first_j), (second, second_j) = FEMALE_CONNECTORS[:2]
    pairs = f"{first} on `{first_j}`, {second} on `{second_j}`"
    u2 = "; ".join(
        f"{body}: in pin {pin_in}, out pin {pin_out}"
        for body, (pin_in, pin_out) in U2_NEOPIXEL_CHANNELS.items()
    )
    return (
        Step(
            "take the backplane to the bench",
            BENCH,
            "The room could not say whether the strips' and sensors' "
            "faults are on the backplane or past it (the notes on 'check "
            f"{first}' and 'check {second}'). On the bench nothing but the "
            "backplane, the adapter and the Teensy is on the lines.\n\n"
            f"{POWER_OFF}\n\n"
            f"Write in the note which harness is on which connector "
            f"({pairs}), then unplug every harness, the U2D2's lead and "
            "the servo lead on `J7`. Out of the enclosure from its four "
            "mounts; the adapter and the Teensy stay on.\n\n"
            "On the bench: a 5 V supply into `J2`, or into `J6`'s screw "
            "terminal, current limit set low; nothing on `J7` (no servos). "
            f"{NEVER_12V_ON_J2}\n\n"
            "The Teensy's USB to this computer. This guide can be ticked "
            "from the bench as from the laptop.",
        ),
        Step(
            "bench: power and the Teensy",
            BENCH,
            "Power up. `5V` test pin 4.75-5.25 V, `USB` (MEGA 5V) lit, `12V` "
            "dark.\n\n"
            f"On this computer's {TEST_TEENSY}: pick the Teensy under `com "
            "port`, then `flash firmware` (`teensy_check` firmware 6: the "
            "pixel-by-pixel press, and NeoPixel pulses long enough to "
            "survive a body's cable). Then `test teensy: start` "
            "below: every check ok, and the yellow `TONE` LEDs walk 1 to 5.",
            tool="test teensy",
            presses=("start", "ask the board", "the tone LEDs lit 1 to 5", "a tone LED stayed dark"),
        ),
        Step(
            "bench: the NeoPixel outputs",
            BENCH,
            f"Each female's line, Teensy to connector, with nothing on it. "
            f"First `U2`'s supply: its pin {U2_SUPPLY_PIN} to GND about 5 V "
            "(the Teensy's USB).\n\n"
            f"Then for {first} and for {second}: press `test teensy: hold "
            "<body>'s data line high` and meter to GND - the Teensy pin "
            "about 3.3 V; on the adapter's `U2` "
            f"({u2}) the in pin about 3.3 V and the out pin about 5 V; the "
            f"connector's pin {DSUB_NEOPIXEL_PIN} about 5 V. Then `test "
            "teensy: NeoPixels off`: all of them back to 0 V - a line "
            "that stays at 5 V is shorted to `+5V`. The hold lasts 30 s.\n\n"
            f"The connector's face (pins, long row on top): pin 1 top "
            f"left, pin {DSUB_GND_PIN} (GND) top right, pin {DSUB_5V_PIN} "
            f"bottom right. Pin 7, beside GND, is `+12V`: meter GND on "
            f"pin {DSUB_GND_PIN}, never the second from the right.\n\n"
            "**With a scope**, if there is one: press `test teensy: light "
            f"{first}'s NeoPixels` and watch `{first_j}` pin "
            f"{DSUB_NEOPIXEL_PIN}: bursts of 0-5 V pulses, square edges, "
            "nothing ringing past 5 V or below 0 V. The same on "
            f"`{second_j}`. Write what each point read in the note.",
            tool="test teensy",
            presses=_bench_presses(
                "hold {body}'s data line high", "light {body}'s NeoPixels"
            ) + ("NeoPixels off",),
        ),
        Step(
            "bench: a strip on the connector",
            BENCH,
            "Any short NeoPixel strip or ring to hand: an RGBW one (the "
            "females' kind: GRBW, 800 kHz) or a plain RGB one. Three "
            "jumpers onto the connector's pins: DIN (data **in**, not "
            f"DOUT) to pin {DSUB_NEOPIXEL_PIN}, its 5 V to pin "
            f"{DSUB_5V_PIN}, its GND to pin {DSUB_GND_PIN}. Jumper colours "
            "rarely match the strip's leads: beep each jumper to its lead "
            "first, and trust the strip's silkscreen over its wire colours. "
            f"On `{first_j}`: `test teensy: light {first}'s NeoPixels`, "
            f"then `light the next pixel of {first} alone` a few times. The "
            f"same on `{second_j}` with {second}'s presses.\n\n"
            "What a pass looks like - the sketch sends each pixel 0, 0, 0 "
            "and 32 on white:\n\n"
            "- an RGBW strip: every pixel dim white;\n"
            "- an RGB ring: off, green, red, blue, repeating - it reads the "
            "four bytes three at a time, so this pattern means every pixel "
            "decoded and passed the data on;\n"
            "- an unlit pixel's package looks white too: look for light, "
            "not colour.\n\n"
            "Then:\n\n"
            "- Every pixel right on both: the backplane, the adapter and the "
            "Teensy drive a strip; the fault is in the room - the harnesses "
            "or the bodies' strips.\n"
            "- The same failure as in the room: the backplane side. The "
            "previous step's readings say where.\n\n"
            "No strip to hand: write so in the note and mark this done.",
            tool="test teensy",
            presses=_bench_presses(
                "light {body}'s NeoPixels",
                "light the next pixel of {body} alone",
                "the NeoPixels lit",
                "the NeoPixels stayed dark",
            ) + ("NeoPixels off",),
        ),
        Step(
            "bench: the photosensor inputs",
            BENCH,
            "Each female's light sensor input, with a known voltage in "
            "place of the sensor. On the connector, for "
            f"`{first_j}` and `{second_j}`:\n\n"
            f"- pin {DSUB_PHOTOSENSOR_PIN} to pin {DSUB_GND_PIN} with a wire: "
            "`test teensy: read the light sensors` - that body's sensor "
            "about 0 V;\n"
            f"- pin {DSUB_PHOTOSENSOR_PIN} to pin {DSUB_5V_PIN} with a wire: "
            "about the `5V` test pin's reading (the divider brings it to "
            "the Teensy's range and the page scales it back);\n"
            f"- pin {DSUB_PHOTOSENSOR_PIN} to pin {DSUB_5V_PIN} through a "
            f"10 K resistor: about {THROUGH_10K_SHARE:.0%} of that - only "
            "the divider loads the line.\n\n"
            "The first two right: the input reads a line correctly, and a "
            "sensor sitting near 0 V in the room was not powered or could "
            "not drive the line. The third near "
            f"{LOADED_SHARE:.0%} instead: a 10 K load `RP1`/`RP2` is still "
            "fitted on the line (they are not fitted since 2026-12-03) - "
            "take it off. Something else: the line between the "
            "connector and the Teensy - meter the divider's middle at the "
            "Teensy pin. Write all six readings in the note.",
            tool="test teensy",
            presses=("read the light sensors",),
        ),
        _harness_on_the_bench(first, first_j),
        _wider_pulse(first, first_j),
        _record_sensors(first, second),
        _take_off_first_load(first, first_j),
        _take_off_the_other_loads(),
        Step(
            BACK_IN_THE_RACK,
            BENCH,
            f"{POWER_OFF}\n\n"
            "Back into the enclosure as in 'mount the backplane', every "
            f"harness on its own connector ({pairs}, as the note on 'take "
            "the backplane to the bench' says), the U2D2's lead, the servo "
            "lead on `J7`, the Teensy's USB to the laptop. Power up as in "
            "'power up the mounted rack'.\n\n"
            "Then, with what the bench found, check the females again: on "
            f"'check {first}' and on 'check {second}' press `not done after "
            "all` - the guide takes you back to the first of them.",
        ),
    )


def _compare_females():
    (first, first_j), (second, second_j) = FEMALE_CONNECTORS[:2]
    return Step(
        COMPARE_FEMALES,
        "the bodies",
        f"Two females plugged in: whatever one does and the other does not "
        "is narrowed down by setting them side by side, then swapping "
        "their harnesses. The note on 'check female1' (2026-11-30): her "
        "strip stayed dark but for a first pixel lit green.\n\n"
        "**1. Side by side.** Press `test teensy: light "
        f"{first}'s NeoPixels`, answer, then `test teensy: light "
        f"{second}'s NeoPixels`, answer. Then the data lines: `test "
        f"teensy: hold {first}'s data line high` and meter `{first_j}` pin "
        f"{DSUB_NEOPIXEL_PIN} to pin {DSUB_GND_PIN}; the same for "
        f"{second} on `{second_j}`. And the light sensors, covering each "
        "in turn. Write the pairs in the note.\n\n"
        f"**2. Swapped.** {POWER_OFF} Then {first}'s harness into "
        f"`{second_j}` and {second}'s into `{first_j}`: the same DSUB-15, "
        "the same pin roles, and every servo keeps its id on the shared "
        "bus, so nothing else changes. Power up and light both again - "
        f"`light {first}'s NeoPixels` now drives **{second}'s** strip, and "
        "the other way round.\n\n"
        "| what lit, swapped | where the fault is |\n"
        "|---|---|\n"
        f"| {first}'s strip lights, {second}'s now dark | {first}'s "
        "channel: her Teensy pin (`test teensy: data line` names it), its "
        "translator channel on the adapter, the backplane track to "
        f"`{first_j}` pin {DSUB_NEOPIXEL_PIN} |\n"
        f"| {first}'s strip dark again, {second}'s lights | {first}'s "
        f"harness (conductor {DSUB_NEOPIXEL_PIN} end to end, its shell "
        f"seated) or her strip (5 V, GND and DIN at the body) |\n"
        "| both light | it was a contact: reseat the connector it was on, "
        "and note it |\n"
        "| both dark | the rack's 5 V at the bodies, or `teensy_check`: "
        "read `test teensy: last press` |\n\n"
        f"**3. Back.** {POWER_OFF} Then each harness back on its own "
        f"connector ({first} on `{first_j}`, {second} on `{second_j}`) - "
        "the audio and the sensors follow the connector, not the body. "
        "Write the row that matched in the note.",
        tool="test teensy",
        presses=tuple(dict.fromkeys(_body_presses(first) + _body_presses(second))),
    )


FEMALES_TOGETHER = "blink the females and turn them to origin"


def _females_together():
    """All three females plugged in and checked: their six servos (bodies
    and mirrors) given their origins where they were placed by hand, then
    all six swaying while every female's strip blinks, before the males."""
    tool = "test females together"
    return Step(
        FEMALES_TOGETHER,
        "the bodies",
        "The three females plugged in and checked, each on her own. Now "
        "all three at once, with their mirrors.\n\n"
        "**1. Their origins, by hand.** With the torque off (`torque "
        "enabled` to 0 on each one's page under "
        f"{page('drivers/u2d2', 'drivers > u2d2')}), turn each female and "
        "each mirror by hand to where it should call zero in the room. "
        f"Then press `{tool}: set the six origins here` below: each of "
        "the six (female1-3, mirror1-3) is initialised - torque on, so it "
        "holds where it was put - and its reading kept as its `dxl "
        "origin`. This is the press that first turns a mirror's torque "
        f"on. `{tool}: origins` lists the six readings; a servo marked "
        "FAILED did not answer on the bus.\n\n"
        f"**2. Together.** The strips go through the Teensy: on "
        f"{TEST_TEENSY} pick it under `com port` and, if `firmware` says "
        "older than 7, `flash firmware` (7 lights the three females at "
        f"once). Press `{tool}: start`: every female's strip blinks, all "
        "three together, half a second lit, half dark, and the six servos "
        "sway together over half their range of motion - a quarter of "
        "each one's `motion range` either side of its origin (about 15 "
        "degrees for a female, 20 for a mirror), all six reaching one end "
        "before any turns back. Watch each turn the same way either side "
        "of where it was placed and nothing foul. Then "
        f"`{tool}: stop`: the strips go dark and the six turn back to "
        "their origins.\n\n"
        "A strip that stays dark while the others blink: that female's "
        "`check` step says where to look. A Teensy refusal shows as "
        f"`{tool}: teensy`; the sway goes on without it. A servo that "
        "does not answer is left out and named in the log.\n\n"
        f"**Nothing happening?** `{tool}: log` lists every press, what it "
        "answered, each servo left out, the Teensy's replies and any error. "
        f"Press `{tool}: add the log to the note` and it goes into this "
        "step's note, pushed with the record.\n\n"
        "Write in the note the six origins and anything that did not move "
        "or light.",
        tool=tool,
    )


# The NeoPixel series resistors, one per line, in the order the copper
# stacks them: a column of 0603s lying flat right of the computing slot,
# RN1 at the top, 5 mm apart, each printed name to its right; beside them,
# standing, the 100 K pull-downs RND1-RND7 on the Teensy's side of each.
# Pad 1 (left) is the Teensy's side, pad 2 (right) the connector's. Held
# to the copper and to the plot by a test.
SERIES_RESISTORS = {
    "RN1": "female1",
    "RN2": "female2",
    "RN3": "female3",
    "RN4": "male1",
    "RN5": "male2",
    "RN6": "male1's bar ring",
    "RN7": "male2's bar ring",
}
PULL_DOWNS = tuple(ref.replace("RN", "RND") for ref in SERIES_RESISTORS)
BRIDGE_THE_SERIES_RESISTORS = "bridge the NeoPixel series resistors RN1-RN7"


def _bridge_the_series_resistors():
    """2026-12-08: the three females blink together, but not reliably - a
    stray red or green pixel. The wider pulse (teensy_check 6) was half of
    the 2026-12-01 fix; the 330 R in series with every line, which the old
    box never had, is the other half (docs/errors/2026-12-01-01.txt). They
    come off before the males, whose lines run longest, through `center`."""
    tool = "test females together"
    refs = tuple(SERIES_RESISTORS)
    order = ", ".join(f"`{ref}` {body}" for ref, body in SERIES_RESISTORS.items())
    beeps = "; ".join(
        f"`{connector}` pin {DSUB_NEOPIXEL_PIN} ({body}) to `{ref}`'s "
        "**right** pad: it beeps"
        for (body, connector), ref in zip(FEMALE_CONNECTORS[:2], refs)
    )
    first_connector = FEMALE_CONNECTORS[0][1]
    return Step(
        BRIDGE_THE_SERIES_RESISTORS,
        "the bodies",
        "'blink the females and turn them to origin' (2026-12-08): the "
        "strips blink, but not reliably - one female now and then shows "
        "a stray red or green pixel. The backplane puts **330 R in series "
        f"with every NeoPixel line** (`{refs[0]}`-`{refs[-1]}`), and with "
        "the cable's capacitance it rounds the edges a pixel reads its "
        "bits from ('bench: a female's harness and base board'). The old "
        "box drove the same cables with nothing in series. `teensy_check` "
        "6 widened the pulse; this takes the resistor away too. All seven "
        "now, before the males: their lines run longest, through "
        "`center`.\n\n"
        f"{POWER_OFF}\n\n"
        "**1. Find them.** Right of the computing slot, below the power "
        "LEDs: a column of seven small resistors (0603) **lying flat**, "
        f"5 mm apart, `{refs[0]}` at the top, `{refs[-1]}` at the bottom, "
        f"each name printed just to its right. In order: {order}. One "
        f"more column further right, **standing**: `{PULL_DOWNS[0]}`-"
        f"`{PULL_DOWNS[-1]}`, 100 K from each line to GND - **those stay**. "
        "If the adapter hides the column, take it off as in 'unplug and "
        "take the adapter off'.\n\n"
        f"**2. Beep before the iron.** Meter on continuity: {beeps}. The "
        "left pads are the Teensy's side. If they do not beep, stop: the "
        "column is not the one this says.\n\n"
        "**3. Off, and bridged, one at a time.** Both pads hot, lift it, "
        "and in its place a **0 R 0603** if one is to hand, or else a "
        "short bare wire (a resistor leg's offcut) soldered across both "
        "pads. **Never only taken off**: two empty pads cut the line and "
        "that strip goes dark. Not a blob of solder alone either: 1.6 mm "
        "is too far for one to hold.\n\n"
        "**4. Meter.** Across each bridge: it beeps. Each bridge's right "
        "pad to the next one down: **silent** (no bridge touches its "
        f"neighbour). `{first_connector}` pin {DSUB_NEOPIXEL_PIN} to pin "
        f"{DSUB_GND_PIN} (GND): **no beep** - about 100 K or more, through "
        f"`{PULL_DOWNS[0]}`.\n\n"
        "**5. The strips.** Everything back, power up as in 'power up "
        f"the mounted rack'. Press `{tool}: start` and watch all three "
        "strips blink for a few minutes: every pixel lit together, **no "
        f"stray red or green**; then `{tool}: stop`. `{tool}: add the log "
        "to the note` if anything was refused.\n\n"
        "Write in the note what each bridge is (0 R or wire), the step-4 "
        "readings, and whether the stray pixels are gone. The design "
        f"still keeps 330 R there ({SHIELDS}, the 'kept' row): what this "
        "finds decides the next backplane's value.",
        tool=tool,
        presses=("start", "stop", "add the log to the note"),
    )


MALES = ("male1", "male2")
MALES_TOGETHER = "blink the males and turn them to origin"


def _males_together():
    """2026-12-08: both males mounted and plugged in, servo and NeoPixels -
    two strips on each male static board, his body line and his up-ring on
    the bar. As the females were done together: their origins set where
    placed by hand, then both swaying while every strip of theirs blinks."""
    tool = "test males together"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    return Step(
        MALES_TOGETHER,
        "the bodies",
        "Both males mounted and plugged in, each with two NeoPixel strips: "
        "his body (his ring among it) and his up-ring on the bar. Now both "
        f"at once, as '{FEMALES_TOGETHER}' did the females.\n\n"
        "**1. Their origins, by hand.** Neither male's `dxl origin` has "
        "ever been measured (it reads 0 until it is). With the torque off "
        f"(`torque enabled` to 0 on `male1` and `male2` under {u2d2}), turn "
        "each male by hand to where he should call zero in the room. Then "
        f"press `{tool}: set the two origins here` below: each is "
        "initialised - torque on, so he holds where he was put - and his "
        f"reading kept as his `dxl origin`. `{tool}: origins` lists the two "
        "readings; one marked FAILED did not answer on the bus. If the bus "
        f"is not open, the press says what to do (the U2D2's lead under "
        f"`com port`, or `the motors are back` on {MOTORS}).\n\n"
        f"**2. Together.** The strips go through the Teensy: on {TEST_TEENSY} "
        "pick it under `com port` and, if `firmware` says older than 8, "
        "`flash firmware` (8 lights both males, body and bar ring, at "
        f"once). Press `{tool}: start`: all four strips blink together, "
        "half a second lit, half dark, and both males sway together over "
        "half their range of motion - a quarter of each one's `motion "
        "range` either side of his origin, about 15 degrees - both reaching "
        "one end before either turns back. The bar stays still. Watch each "
        "turn the same way either side of where he was placed and nothing "
        f"foul. Then `{tool}: stop`: the strips go dark and both turn back "
        "to their origins.\n\n"
        "**A strip that stays dark** while the others blink: write which "
        "(male1 or male2, body or bar ring). A body strip is checked alone "
        f"with `light <male>'s NeoPixels` on {TEST_TEENSY}. A bar ring "
        "dark, or both bar rings on the wrong males: the old installation "
        "firmware drove the two up-rings crossed and nobody has said which "
        "is right (`as built`, section 5) - which ring blinks on which male "
        "here is not that answer, since all four blink at once. A stray "
        f"red or green pixel: write it down ('{BRIDGE_THE_SERIES_RESISTORS}' "
        "took the 330 R off all seven lines for that). A Teensy refusal "
        f"shows as `{tool}: teensy`; the sway goes on without it.\n\n"
        f"**Nothing happening?** `{tool}: log` lists every press, what it "
        "answered, each servo left out, the Teensy's replies and any error. "
        f"Press `{tool}: add the log to the note` and it goes into this "
        "step's note, pushed with the record.\n\n"
        "Write in the note the two origins and anything that did not move "
        "or light.",
        tool=tool,
    )


def _speakers_through_jumpers():
    """2026-12-10: the speakers heard before the voice cards are soldered.
    An empty voice slot's pin 1 (the tone) and pin 3 (the line) sit one
    above the other, 2.54 mm apart (the backplane's copper), so a shunt
    jumper sends the tone's square straight down the body's line;
    `teensy_check` 11's `t <n>` sounds it. Pin 5, under pin 3, is +5V."""
    tool = "test teensy"
    pitches = ", ".join(f"{body} {audio.VOICES[body]['hz']} Hz" for body in audio.BODIES)
    return Step(
        "hear each speaker through a jumper",
        "the voices",
        "The first sound, before any voice card: in each empty voice slot a "
        "**jumper** takes the tone straight to the body's line, and the "
        "Teensy plays each body's pitch.\n\n"
        f"**1. The jumpers.** {POWER_OFF} Then in each of `JV1`-`JV5`, one "
        "2.54 mm shunt jumper on **pins 1 and 3**: the column with all three "
        "pins, the two **farthest from the gap** (the gap is the missing pin "
        "6, printed `KEY`). Pin 1 is the square pad with the printed `1` "
        "beside it, the tone; pin 3 under it is "
        "the line. **Never pins 3 and 5**: pin 5, beside the gap, is `+5V`, "
        "and it would put 5 V of DC on the amplifier's input. Never across "
        "the two columns either: pins 2 and 4 are GND and AGND.\n\n"
        "**2. Quiet first.** Without a card the line carries the whole 5 V "
        "square, more than twice the level a card gives (about 2 Vpp, "
        f"{SHIELDS} section 5b), and every harmonic with it: it sounds buzzy, "
        "not like the voice, and louder. If a body's amplifier module has a "
        "volume knob, turn it well down before the first press.\n\n"
        "**3. The five presses.** Power both back up together. On "
        f"{TEST_TEENSY} pick the Teensy under `com port` and, if `firmware` "
        "says older than 11, `flash firmware` (11 adds the tones). Then "
        f"press `{tool}: play <body>'s speaker` below, one body at a time: "
        f"its pitch for 3 seconds ({pitches}), its `TONE` LED half-lit while it "
        "plays. Write in the note, per body, whether it was heard, from the "
        "right body, and roughly how loud.\n\n"
        "**`TONE` lit and nothing heard**: that slot's jumper, then the "
        "line pin `L1`-`L5` on the bottom row (a scope or a powered speaker "
        "there), then the harness, the body's amplifier and its supply, the "
        "speaker. **Heard from another body**: a swapped line - write which. "
        "**`TONE` dark**: the adapter's side, as at `power up the mounted "
        "rack`.\n\n"
        f"**4. After.** {POWER_OFF} Take the five jumpers off and keep "
        "them: a voice card goes on the same pins.",
        tool=tool,
        presses=tuple(f"play {body}'s speaker" for body in audio.BODIES),
    )


def _hear_a_microphone(body):
    """2026-12-16: every speaker heard through its jumper; the next link is
    the microphone, raw (sol2's analyser slot is empty: no MSGEQ7, no
    filter). `teensy_check` 12's `m <n>` captures it while `t <n>` sounds
    the body's own voice; `test teensy > record <body>'s microphone`
    does both for a minute and graphs the level at her pitch."""
    tool = "test teensy"
    slot = audio.BODIES.index(body) + 1
    hz = audio.VOICES[body]["hz"]
    return Step(
        f"hear {body} on her microphone",
        "the microphones",
        f"{body}'s own voice, heard on her own microphone, raw: no analyser, "
        "no filter, straight from the MAX9814 to the Teensy.\n\n"
        f"**1. The holder's shunts.** {POWER_OFF} On {body}'s microphone "
        "holder (picture: the board as it is, seen from the module side; the "
        "square pad of each header is pad 1, GND): **`JP1 GAIN` shunt on "
        "pins 2-3** (40 dB), **`JP2 A/R` shunt on pins 1-2** (1:500), as at "
        "`mount the microphones`. The silkscreen's `50/60/40` and `500/4K/2K` "
        "read pins 1-2 / no shunt / pins 2-3. A shunt is only ever moved with "
        "the power off.\n\n"
        f"**2. Her voice.** No voice card yet: the jumper on `JV{slot}` pins "
        "1-3 as at `hear each speaker through a jumper` (put it back if it is "
        "off). Volume as it was there.\n\n"
        f"**3. The run.** Power both back up together. On {TEST_TEENSY}, if "
        "`firmware` says older than 12, `flash firmware` (12 adds the "
        f"microphone capture). Then press `{tool}: start recording {body}'s "
        f"microphone` below: for a minute, {body}'s {hz} Hz sounds 3 s every "
        "6 s, and her microphone is captured all the while (Teensy pin "
        f"{14 + slot - 1}, `M{slot}`). Stay quiet near her. The page draws "
        f"the level at {hz} Hz with every tone marked, the whole signal, and "
        "one capture with the tone on beside one in silence; `verdict` says "
        "whether the tone stood out (8x its silence) and where the pin sits at "
        "rest (about 1.23 V).\n\n"
        "**4. Keep it.** The files are this machine's (`local/test results/"
        "microphone recording/`). `add the last run of "
        f"{body}'s microphone to git` puts the levels and the two captures "
        "on the `test-results` branch and pushes it; the raw reads stay here. "
        "Write the verdict in the note.\n\n"
        "**Nothing at the pitch, pin at 1.23 V**: the speaker is not reaching "
        "her (step 2), or the microphone faces away. **Pin at 0 V**: the "
        "microphone is unplugged or its cable open. **Clipped**: too loud, "
        "turn the volume down. **Nothing heard and the pin anywhere else** "
        f"(2026-12-16: 0.87 V): '{MICROPHONE_ON_THE_BENCH}' takes the room "
        "out of the chain.",
        tool=tool,
        presses=(
            f"start recording {body}'s microphone",
            f"stop recording {body}'s microphone",
            f"add the last run of {body}'s microphone to git",
        ),
    )


MICROPHONE_ON_THE_BENCH = "bench: female1's microphone straight on J5"


def _microphone_on_the_bench(body, connector):
    """2026-12-16: two dry runs of `hear female1 on her microphone` heard
    nothing, the pin flat at 0.87 V where a MAX9814 sits at 1.23 V. The
    backplane goes to the bench and the holder is wired straight onto her
    connector, the tone from this computer's speakers: no harness, base
    board, cable, amplifier or voice of hers left in the chain."""
    tool = "test teensy"
    slot = audio.BODIES.index(body) + 1
    hz = audio.VOICES[body]["hz"]
    gnd, five, out, twelve = DSUB_GND_PIN, DSUB_5V_PIN, DSUB_MICROPHONE_PIN, DSUB_12V_PIN
    return Step(
        MICROPHONE_ON_THE_BENCH,
        "the microphones",
        f"The two dry runs of 'hear {body} on her microphone' (2026-12-16, "
        "`test-results` branch) heard nothing, and her pin sat flat at "
        "0.87 V where a MAX9814 rests at about 1.23 V. Here the holder is "
        f"wired **straight onto `{connector}`** and the tone comes from "
        "**this computer's speakers**: nothing of the room is left between "
        "them - no harness, base board, microphone cable, amplifier or "
        "voice. What is still wrong here is the holder, its module or the "
        "backplane's input.\n\n"
        f"**1. To the bench.** {POWER_OFF} Unplug every harness, the "
        "U2D2's lead and the servo lead on `J7`; the backplane out of the "
        "enclosure from its four mounts, adapter and Teensy left on, as at "
        "'take the backplane to the bench'. A 5 V supply into `J2` or "
        "`J6`'s screw terminal, current limit low, nothing on `J7`. "
        f"{NEVER_12V_ON_J2} The Teensy's USB to **this computer**; the "
        "guide can be ticked from here as from the laptop.\n\n"
        f"**2. The microphone on `{connector}`.** {body}'s holder out of "
        "her body (or any holder with the same shunts: `JP1` on 2-3, `JP2` "
        "on 1-2), its cable unplugged from the holder's `J1` (JST EH, "
        "pin 1 the square pad). Three female-female jumpers, each beeped "
        "end to end first:\n\n"
        f"- `J1` pin 1 (GND) to `{connector}` pin {gnd};\n"
        f"- `J1` pin 2 (+5V) to `{connector}` pin {five};\n"
        f"- `J1` pin 3 (OUT) to `{connector}` pin {out}.\n\n"
        f"**Pin {twelve}, between OUT on {out} and GND on {gnd}, is `+12V`**: "
        "nothing on it. The face as seen from the front: long row on top, "
        f"pin 1 top left, pin {gnd} top right.\n\n"
        "**3. Where it rests.** Power both up together. Meter to `AGND`: "
        f"`M{slot}` on the bottom row, and `{connector}` pin {out} to pin "
        f"{gnd}. Both **about 1.23 V**: the module is alive. Write both in "
        "the note.\n\n"
        "- 0.87 V again: the room's harness is cleared - the holder or "
        "its module. Try the module in another of the holder's sockets, "
        "then another module.\n"
        f"- 0 V: OUT does not reach pin {out}, or +5V does not reach the "
        f"holder (pin {five} to pin {gnd} should be 5 V).\n"
        "- 5 V: everything off - OUT is on the supply.\n\n"
        f"**4. The tone.** This computer's speakers at about half volume, "
        "the microphone a hand's width in front of one, facing it. On "
        f"{TEST_TEENSY}, `firmware` 12 or later. Press `{tool}: start "
        f"recording {body}'s microphone, the tone from this computer`: "
        f"for a minute this computer plays {hz} Hz (a sine) 3 s every "
        f"6 s and the Teensy captures pin {14 + slot - 1} all the while. "
        "Stay quiet. `verdict` says whether the tone stood out (8x its "
        "silence) and where the pin rests. A light tap on the holder "
        "during a run shows on the whole-signal graph if the module is "
        "alive at all.\n\n"
        "**What a pass looks like** (2026-12-16, this bench, a 1 kHz tone "
        "a hand's width away, run `2026_12_16_13h_43min_40s female1` on "
        "`test-results`): the level at the pitch jumps from about 0.4 mV "
        "to about 300 mV when the tone starts and back when it stops (~700x); "
        "the whole signal from about 10 mV to about 220 mV rms; one capture "
        "with the tone is a clean sine from 0.93 to 1.53 V around the 1.23 V "
        "rest, one in silence stays within 40 mV of it; nothing clipped. A "
        "single spike on the whole-signal graph with nothing at the pitch is "
        "the room (a word, a knock).\n\n"
        "**If this computer's tone stays silent** (the bench Surface, "
        f"2026-12-16: Python's sound never reached its speakers), play a "
        f"{hz} Hz tone from a browser instead, on and off by hand, and read "
        "the level graph: the verdict's `on` and `off` follow the "
        "recorder's own clock, not your hand.\n\n"
        "**5. Keep it.** `add the last run of "
        f"{body}'s microphone to git`, and the verdict in the note.\n\n"
        "- **HEARD here**: the holder, the module and the backplane hear. "
        f"The room's fault is between `{connector}` and the holder: her "
        "harness, her base board's `J3 MICROPHONE`, or her microphone cable.\n"
        "- **Not heard, pin at 1.23 V**: louder, or closer; then a "
        "scope on pin "
        f"{out} while the tone plays.\n"
        "- **Not heard, pin not at 1.23 V**: as in step 3.\n\n"
        f"**6. Back.** {POWER_OFF} Jumpers off, the holder back in {body} "
        "on its own cable; the backplane back in the rack as at 'back in "
        "the rack' (every harness on its own connector, the U2D2's lead, "
        "the servo lead, the Teensy's USB to the laptop).",
        tool=tool,
        presses=(
            f"start recording {body}'s microphone, the tone from this computer",
            f"stop recording {body}'s microphone",
            f"add the last run of {body}'s microphone to git",
        ),
    )


def _the_bar():
    """2026-12-10: the bar's origin set where placed by hand, as the
    bodies' were, then checked by eye: the pair the calibration table has
    meet at the bar's 0 (male1, female1) turned to their origins and lit."""
    tool = "test bar origin"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    return Step(
        "the bar",
        "the bodies",
        "The bar's servo travels 2.4 servo turns, so its calibration is the "
        f"one most easily lost ({MOTORS} explains): before unplugging "
        f"anything later, use `unplug the motors` there, which homes first.\n\n"
        f"**1. The lights.** They go through the Teensy: on {TEST_TEENSY} "
        "pick it under `com port` and, if `firmware` says older than 10, "
        "`flash firmware` (10 lights one female and one male together, for "
        f"five minutes). Press `{tool}: light female1 and male1`: female1 "
        "and male1 light dim white, male1's up-ring on the bar with him, and "
        "nothing moves. Press it again for five more minutes; `"
        f"{tool}: lights off` darkens them.\n\n"
        "**2. Its origin, by hand.** With the bar's torque off (`torque "
        f"enabled` to 0 on `bar` under {u2d2}), turn it by hand to where "
        "**male1 faces female1**, the two lit: the calibration table has "
        "them meet at the bar's origin. On the way, make sure the cables on the bar are not "
        "wound round it: if they are, turn it back the other way until they "
        "hang slack, then on to face female1. Then press "
        f"`{tool}: set the bar's origin here` below: the bar is initialised - "
        "torque on, so it holds where it was put - and its reading kept as "
        f"its `dxl origin`. `{tool}: origins` shows it; FAILED means it did "
        "not answer on the bus.\n\n"
        f"**3. The check.** Press `{tool}: start`: the bar, female1 and male1 turn to their origins "
        "and female1 and male1 light dim white, male1's up-ring on the bar "
        "with him, and stay lit. Check by eye, from where a visitor would "
        "stand: **male1 is in front of female1, facing her**, and every cable "
        f"on the bar hangs slack. Then `{tool}: stop`: the pair goes dark, "
        "everything stays where it is.\n\n"
        "Not face to face: whichever of the three is off, its own origin is "
        "wrong - the bar's by part 2 again, a body's by its 'turn them to "
        f"origin' step. A cable wound up: `{tool}: stop`, torque off on the "
        "bar, unwind it by hand, then part 2 again.\n\n"
        f"**Nothing happening?** `{tool}: log`, and `{tool}: add the log to "
        "the note` puts it in this step's note.\n\n"
        "Write in the note the bar's origin and what the check showed.",
        tool=tool,
    )


def _males_on_female2():
    """2026-12-17: once female2 heard her own voice in the room, each male
    brought in front of her and heard on her microphone. Its holder is
    mounted where it stays. The bodies and the bar are turned by hand (the
    person's choice); `test male voices` lights female2 with one male at a
    time so it is seen which is which, and `test teensy`'s recorders sound
    and listen."""
    tool = "test male voices"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    slot = {male: audio.BODIES.index(male) + 1 for male in ("male1", "male2")}
    hz = {male: audio.VOICES[male]["hz"] for male in ("male1", "male2")}
    return Step(
        "hear each male on female2's microphone",
        "the microphones",
        "Female2 heard her own voice on her microphone; now **each male's**, "
        "the two face to face as they meet in the piece. Each male has a "
        "different speaker, so each is heard on its own.\n\n"
        f"**1. Her microphone where it stays.** {POWER_OFF} The holder on "
        "female2 fixed at its **final place**, facing out as it will in the "
        "piece (still on female1's cable while hers is on the bench, "
        "'repair the broken cable'). A jumper on pins 1-3 of "
        f"`JV{slot['male1']}` (male1) and `JV{slot['male2']}` (male2), as at "
        "'hear each speaker through a jumper'; `JV2`'s can stay. Power both "
        f"back up together. On {TEST_TEENSY}, `firmware` 10 or later for the "
        "lights, 12 or later for the recordings.\n\n"
        f"**2. Male1 in front of her, by hand.** Press `{tool}: light male1`: "
        "female2 and male1 light dim white, his up-ring on the bar with him, "
        "for five minutes (press again for more; "
        f"`{tool}: lights off` darkens them). The lit male is male1. With the "
        f"torque off on the bar, female2 and male1 (`torque enabled` to 0 "
        f"under {u2d2}), turn them by hand until **male1 is in front of "
        "female2, his speaker facing her microphone**. Keep the servo "
        "supply on, so each servo keeps counting its turns, and the bar's "
        "cables slack: if they wind round it, turn it back the other way. "
        "Write in the note where the bar is (`angle` under `bar`).\n\n"
        f"**3. Male1's voice.** Press `{tool}: start recording male1's voice "
        f"on female2's microphone`: his {hz['male1']} Hz, 3 s every 6 s, for "
        "a minute, heard on her pin. **HEARD** (8x its silence) with the pin "
        "at about 1.23 V: male1's voice reaches her. Keep the run (`add the "
        "last run of male1's voice on female2's microphone to git`) and the "
        "verdict in the note.\n\n"
        f"**4. Male2, the same.** `{tool}: light male2`, turn male2 in front "
        "of her by hand, note the bar's angle, then `start recording male2's "
        f"voice on female2's microphone` ({hz['male2']} Hz) and keep the "
        "run.\n\n"
        "Light first, then record: a recording holds the Teensy's lead for "
        "its minute, and the light stays on through it. Leave the holder "
        "where it is during a run: on the bench the level followed the "
        "holder in the hand, so a moved holder is a different measurement. "
        f"**NOT heard**: his speaker with `play maleN's speaker` on "
        f"{TEST_TEENSY} (was it heard at 'hear each speaker through a "
        "jumper'?), then his jumper. **Afterwards**, torque back on (`torque "
        f"enabled` to 1 under {u2d2}) before anything turns them.",
        tool=tool,
    )


def _male_speakers_swept():
    """2026-12-18: a copy of 'hear each male on female2's microphone' with
    a sweep in place of the one pitch: the two males' speakers differ (a
    big open one, a small enclosed one) and no filters are fitted, so each
    is stepped through the band and drawn, one graph per speaker. Turned
    by hand again; `test male speakers` lights the pair and says which
    speaker is whose, `test teensy`'s sweeps sound and listen."""
    tool = "test male speakers"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    return Step(
        "sweep each male's speaker on female2's microphone",
        "the microphones",
        "The same set-up as the step before, but each male sings **twenty "
        "pitches**, a third of an octave apart, from 100 Hz to 8 kHz (every "
        "voice's pitch among them), and female2's microphone is captured at "
        "each with him singing and silent. Out comes one graph per speaker: "
        "the **big open** one and the **small enclosed** one. No filters "
        "are fitted: the slot's jumper (pins 1-3) takes the Teensy's square "
        "straight to his speaker, and the level is read at each pitch's "
        "fundamental.\n\n"
        f"**1. As before.** Her microphone where it stays, the jumpers on "
        f"`JV4` (male1) and `JV5` (male2), torque off on the bar, female2 "
        f"and both males (`torque enabled` to 0 under {u2d2}), servo supply "
        f"on. On {TEST_TEENSY}, `firmware` **13 or later** (13 sounds any "
        "pitch): press `flash firmware` there if it says older.\n\n"
        "**2. Which speaker is whose.** Look at the two males and press "
        f"`{tool}: male1 has the big open speaker` or `{tool}: male2 has the "
        "big open speaker`: the other has the small enclosed one. It is "
        "kept in git (`test-results`), so the graphs are named for the "
        "speaker on every machine; press the other one to correct it.\n\n"
        f"**3. Male1.** `{tool}: light male1`, turn him in front of female2 "
        "by hand, his speaker facing her microphone, then `start the sweep "
        "of male1's speaker on female2's microphone`: about half a minute, "
        "from a low hum to a thin whistle. Keep it with `add the last sweep "
        "of male1's speaker on female2's microphone to git`.\n\n"
        f"**4. Male2, the same.** `{tool}: light male2`, turn him in front "
        "of her, `start the sweep of male2's speaker on female2's "
        "microphone`, and keep it with `add the last sweep of male2's "
        "speaker on female2's microphone to git`.\n\n"
        "The two graphs appear below, one per speaker: the level heard at "
        "each pitch with him singing and in silence, in dB, each voice's "
        "pitch marked. A pitch is heard where the two lines stand apart "
        "(8x, about 18 dB). The microphone's gain control turns down for a "
        "loud pitch, so the top of a curve is flattened; a pitch that reads "
        "low is low. Keep the holder and the male where they are during a "
        "sweep. Write in the note where each speaker is loud, and where it "
        "is not heard at all. **Afterwards**, torque back on (`torque "
        f"enabled` to 1 under {u2d2}).",
        tool=tool,
        presses=_male_speaker_presses(""),
    )


def _male_speaker_presses(prefix):
    """`test male speakers`' lights, which speaker is whose, and one set
    of sweeps (`prefix` as in `frequency_sweep.Pitches`)."""
    what = "speaker on female2's microphone"
    return (
        "light male1", "light male2", "lights off",
        "male1 has the big open speaker", "male2 has the big open speaker",
        *(press for male in ("male1", "male2") for press in (
            f"start the {prefix}sweep of {male}'s {what}",
            f"stop the {prefix}sweep of {male}'s {what}",
            f"add the last {prefix}sweep of {male}'s {what} to git",
        )),
    )


def _male_speakers_at_five_pitches():
    """2026-12-18: 'sweep each male's speaker on female2's microphone'
    again, over the user's five pitches (`frequency_sweep.FIVE_PITCHES`)
    in place of the twenty third-octaves."""
    tool = "test male speakers"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    return Step(
        "sweep each male's speaker at five pitches on female2's microphone",
        "the microphones",
        "The step before, again, over **five pitches**: **510, 880, 1590, "
        "2860 and 5340 Hz**, lowest first, female2's microphone captured at "
        "each with him singing and silent. Out comes one graph per speaker, "
        "the **big open** one and the **small enclosed** one, as before.\n\n"
        f"**1. As before.** Her microphone where it stays, the jumpers on "
        f"`JV4` (male1) and `JV5` (male2), torque off on the bar, female2 "
        f"and both males (`torque enabled` to 0 under {u2d2}), servo supply "
        f"on. On {TEST_TEENSY}, `firmware` **13 or later**. Which speaker "
        f"is whose was said at the step before; if not, press `{tool}: "
        f"male1 has the big open speaker` or `{tool}: male2 has the big "
        "open speaker`.\n\n"
        f"**2. Male1.** `{tool}: light male1`, turn him in front of female2 "
        "by hand, his speaker facing her microphone, then `start the "
        "five-pitch sweep of male1's speaker on female2's microphone`: "
        "about ten seconds. Keep it with `add the last five-pitch sweep of "
        "male1's speaker on female2's microphone to git`.\n\n"
        f"**3. Male2, the same.** `{tool}: light male2`, turn him in front "
        "of her, `start the five-pitch sweep of male2's speaker on "
        "female2's microphone`, and keep it with `add the last five-pitch "
        "sweep of male2's speaker on female2's microphone to git`.\n\n"
        "The two graphs appear below, read as at the step before: a pitch "
        "is heard where the two lines stand apart (8x, about 18 dB). Keep "
        "the holder and the male where they are during a sweep. Write in "
        "the note, for each speaker, the level at each of the five "
        "pitches and which are not heard. **Afterwards**, torque back on "
        f"(`torque enabled` to 1 under {u2d2}).",
        tool=tool,
        presses=_male_speaker_presses("five-pitch "),
    )


def _male1_patterns_heard():
    """2026-12-18: male1 was heard on female2's microphone at all five
    pitches; now his *patterns*, read as a female reads light, and female2
    lit when she reads one (`test sound patterns`, teensy_check 14)."""
    tool = "test sound patterns"
    u2d2 = page("drivers/u2d2", "drivers > u2d2")
    start, stop, add = (
        "start sending male1's patterns to female2",
        "stop sending male1's patterns to female2",
        "add the last run of male1's patterns to git",
    )
    return Step(
        "female2 reads male1's patterns by sound",
        "the microphones",
        "In the piece a male sends his **pattern** - who he is and what he "
        "wants, ten bits of 200 ms in a 2 s burst every 4.35 s - and a "
        "female reads it. Here **male1 sings it** (a 1 is his note, a 0 "
        "silence, at 880 Hz, one of the five pitches) and "
        "**female2 reads it on her microphone** with the rule she reads "
        "light by. **She lights when she reads one**, and goes dark after "
        "a cycle she could not.\n\n"
        f"**1. As before.** Her microphone where it stays, the jumper on "
        f"`JV4` (male1), torque off on the bar, female2 and male1 "
        f"(`torque enabled` to 0 under {u2d2}), servo supply on. On "
        f"{TEST_TEENSY}, `firmware` **14 or later** (14 sings a pattern): "
        "press `flash firmware` there if it says older.\n\n"
        f"**2. Male1 in front of her.** `{tool}: light male1`, turn him in "
        "front of female2 by hand, his speaker facing her microphone, as "
        "at the sweeps.\n\n"
        f"**3. The patterns.** Press `{start}`. The lights go dark, then, "
        "for about 48 s:\n\n"
        "- **two silent cycles**: the first measures her silence at the "
        "pitch, the second must read nothing - **she stays dark**;\n"
        "- **his three patterns** (`O`, `P`, `O+P`), three cycles each: "
        "short notes over two seconds, then silence. **She lights as each "
        "burst ends** and stays lit while the next is read.\n\n"
        "The page counts each cycle as right, WRONG (another pattern read), "
        "MISSED or FALSE (read in silence), and draws the level she heard "
        f"with each cycle marked. Keep it with `{add}`. Write in the note "
        "the verdict and whether her light followed it. Keep the holder and "
        "male1 where they are during a run. **Afterwards**, torque back on "
        f"(`torque enabled` to 1 under {u2d2}).",
        tool=tool,
        presses=("light male1", "lights off", start, stop, add),
    )


STEPS = (
    # --- where things stand -------------------------------------------
    Step(
        "check the present state",
        "where things stand",
        "The state below was written from memory. Check each line against the "
        "room and **write in the note what differs**, then mark this done.\n\n"
        "- The sol2 backplane has the Teensy adapter in its computing slot and "
        "is connected to the laptop by the Teensy's USB lead, but is **not "
        "mounted** in the enclosure (mounting it needs the USB unplugged).\n"
        "- The analyser slot `JA1` is empty (sol2 has no MSGEQ7 carrier).\n"
        "- The voice slots `JV1`-`JV5`: write down which hold a card. The PCB "
        "orders record the voice cards as received, not soldered.\n"
        "- female1, female2, female3 are **mounted** (screwed on) but **not "
        "plugged in**.\n"
        "- male1 and male2 are **not mounted**.\n"
        "- The microphones are **not mounted**.\n"
        "- **One cable is broken**: write in the note which one (which DSUB, "
        "which body, which end, which conductor if known).\n"
        "- The U2D2: where it is, whether its servo supply is connected, and "
        f"what {MOTORS} says (plugged in or not).",
    ),
    Step(
        "record the configuration",
        "where things stand",
        f"On {CONFIGURATION}: board **shields backplane**, computing slot "
        "**Teensy 4.1 adapter**, analyser slot **empty**, and each voice slot "
        "as the previous step found it. It drives nothing; it is the record "
        "the other pages compare against (`audio > wired bodies` is one).",
    ),
    Step(
        "test teensy passes",
        "where things stand",
        f"With the board as it is now (only the Teensy's USB in), press "
        f"`flash firmware` then `start` on {TEST_TEENSY}. Every check ok, the "
        "Teensy's own LED flickers, and **TONE 1 to TONE 5 light one at a "
        "time, in order**: that proves the five tone pins, the adapter's "
        "translators and the backplane's LEDs before anything is moved.\n\n"
        "On the backplane: green `MEGA 5V` lit (the Teensy's USB through the "
        "adapter's Schottky), `BOARD 5V` and `12V` dark (no rack supply).",
    ),
    # --- the bare backplane ------------------------------------------
    Step(
        "unplug and take the adapter off",
        "the bare backplane",
        "Unplug the Teensy's USB lead: it is the only power on the board. "
        "Then lift the adapter straight off the computing slot, both ends "
        "evenly. Nothing on the backplane is powered now.",
    ),
    Step(
        "meter the bare backplane unpowered",
        "the bare backplane",
        "Meter on resistance / continuity, every supply off, nothing plugged "
        f"in. {POWER_ROW}\n\n"
        "- `5V` to `GND`, `12V` to `GND`, `USB` to `GND`: **no short**. "
        "A reading that climbs as the 470 uF charges is normal; one that beeps "
        "and stays near 0 ohm is a short - stop here.\n"
        "- `12V` to `5V` and `5V` to `USB`: **no connection at all**. "
        "The two 5 V rails are kept apart by design (the rack's and the "
        "computing shield's own).\n"
        "- If `USB` to `GND` beeps here too, the short is real. On the copper "
        "`MEGA_5V` reaches GND only through `RLPUSB` (2.2 K) and its LED, "
        "which cannot beep, so look for a solder bridge where a `MEGA_5V` "
        "joint sits one pitch from a GND one: `USB` and `GND` themselves "
        "(2.54 mm apart), and `JA1` pin 19 between its pins 20 and 21 (the "
        "empty analyser slot, lower left).\n"
        "- Every LED, diode and electrolytic against the `+` / `-` beside its "
        "pads (`mark_polarity.py` put them there).\n"
        "- The slot keys: the removed pin on each voice slot and on `JA1`, and "
        "the blocked cavity on each card, so no card can go in the wrong way.\n\n"
        "Write any surprise in the note.",
    ),
    Step(
        "solder the screw terminal at J6",
        "the bare backplane",
        "Without the DC jack `J2`, the rack's 5 V comes in on a **screw "
        "terminal soldered into `J6`**: the board's second power landing, "
        "wired in parallel with `J2` (`+5V` and `GND` only, nothing else). "
        "Skip this step if `J2` is fitted.\n\n"
        "`J6` has **no marking on the silkscreen**. It is the six large holes "
        "in two rows of three just **right of the power row's `GND` test "
        "pin**, below `J2`. Seen from the front (the side where `5V 12V USB "
        "GND` read the right way up), columns counted from the power row "
        "towards the board's right edge:\n\n"
        "| | column 1 (power-row side) | column 2 | column 3 (edge side) |\n"
        "|---|---|---|---|\n"
        f"| **top row** (level with the test pins) | {' | '.join(f'**{n}**' for n in J6_ROWS[0])} |\n"
        f"| **bottom row** | {' | '.join(f'**{n}**' for n in J6_ROWS[1])} |\n\n"
        "The `+5V` holes make an L at the top left, the `GND` holes an L at "
        "the bottom right. **The rule: RED wire on the screw whose lug is in a "
        "`+5V` hole, BLACK wire on the screw whose lug is in a `GND` hole.** "
        "For a two-way terminal at 5 mm pitch that is either:\n\n"
        "- **top row, columns 2 and 3**: RED on the column-2 screw (power-row "
        "side), BLACK on the column-3 screw (edge side); or\n"
        "- **bottom row, columns 1 and 2**: RED on the column-1 screw "
        "(power-row side), BLACK on the column-2 screw.\n\n"
        "Either way RED is the screw nearer the power row, BLACK the one "
        "nearer the board's edge. **Not** top row columns 1-2 (both `+5V`) "
        "or bottom row columns 2-3 (both `GND`): the terminal would carry "
        "nothing. Terminal body on the front, wire entries facing out where "
        "the lead can reach them, soldered on the back.\n\n"
        "Then meter on continuity, every supply off, **nothing in the screws "
        "yet**, against the power row's test pins just left of it:\n\n"
        "- the RED screw to the `5V` test pin: **beeps**; the BLACK screw to "
        "the `GND` test pin: **beeps**. Both silent the other way round "
        "(RED to `GND`, BLACK to `5V`). If RED beeps to `GND`, the terminal "
        "is in the wrong holes: stop before any power.\n"
        "- RED screw to BLACK screw: **no short** (a reading that climbs as "
        "the 470 uF charges is normal).\n\n"
        "The lead: with the rack supply plugged into the screw jack adapter "
        "and switched on, the bare RED and BLACK ends apart, meter **red "
        "probe on the RED wire, black probe on the BLACK wire: +4.75 to "
        "+5.25 V**. A minus sign means the adapter is wired the other way "
        "round: supply off and swap the wires in the adapter, not on `J6`. "
        "Supply off and unplugged, then RED into the RED screw, BLACK into "
        "the BLACK screw, tighten, tug each wire.\n\n"
        "Write in the note which holes the terminal went in.",
    ),
    Step(
        "power the bare backplane",
        "the bare backplane",
        "With the bare backplane powered from the chosen input, check:\n\n"
        "- LEDs: `BOARD 5V` lit, `12V` dark (12 V comes in only through "
        "`J7`), `MEGA 5V` dark, every `TONE` dark.\n"
        "- Test pins, against `GND`: `5V` 4.75-5.25 V. `12V`: 0 V. `USB`: "
        "0 V - if it reads 5 V the two rails are bridged: unplug and stop.\n"
        "- `L1`-`L5` (line, beside each `TONE` LED) and `M1`-`M5` (mic direct, "
        "bottom row): 0 V, held by their pull-downs (`shields` section 10, "
        "step 1).\n\n"
        "Write the `5V` reading in the note, then unplug the supply.",
        before_picture=(
            f"{NEVER_12V_ON_J2}\n\n"
            "Leave all other leads and shields disconnected. Meter the rack supply's "
            "unloaded plug with the red probe on the centre and black on the sleeve. "
            "Continue only if it reads **+4.75 to +5.25 V**. Switch the supply off. "
            "Choose the one input you fitted. J6 and J2 share the same rail.\n\n"
            '<details name="rack-input" open><summary><strong>J6 screw terminal '
            '(external jack adapter)</strong></summary>'
            "<p>Use the lead checked in the previous step. Its RED wire goes to "
            "+5V at J6 and BLACK to GND. Plug the rack supply into the external "
            "jack adapter, then switch it on. J2 can be empty.</p></details>\n\n"
            '<details name="rack-input"><summary><strong>J2 board-mounted DC jack'
            "</strong></summary><p>Use this input if the jack is soldered at J2. "
            "Plug the checked centre-positive rack supply directly into J2, "
            "then switch it on.</p></details>"
        ),
    ),
    Step(
        "servo supply through J7",
        "the bare backplane",
        "The servo supply reaches the backplane only through `J7` (`SERVO "
        "BUS · 12 V`, JST EH 3: pin 1 `GND`, pin 2 `+12V`, pin 3 `dxl_data`, "
        "the U2D2's data line). On the copper `dxl_data` goes only to the "
        "body connectors (`J5`, `J1`, `A-J3`), never to the computing slot.\n\n"
        "The U2D2 is already attached to the blue **Power Hub Board**. Its "
        "corner standoffs do not line up with `M1` on the Rev A backplane. "
        "For this lead check, keep the assembly supported on its insulating "
        "standoffs on the bench, clear of the backplane. Leave the U2D2 "
        "attached to the hub.\n\n"
        "Before plugging its lead in: **the U2D2's USB out** (with it in, the "
        "U2D2 may hold pin 3 at its own logic level, which is not what this "
        "looks for). Then meter the lead with its supply on:\n\n"
        "- pins 2 to 1: 12 V;\n"
        "- pin 3 to pin 1: **not 12 V**. 12 V there is the servo supply on "
        "the data line: supply off and stop. Nothing documents what it does "
        "read, so write it in the note.\n\n"
        "Supply off, plug it in, supply on:\n\n"
        "- `12V` LED lit, `12V` test pin about 12 V (write it in the note).\n"
        "- `BOARD 5V` LED dark and `5V` test pin at 0 V: 12 V has not found the "
        "5 V rail.\n\n"
        "Servo supply off again.",
    ),
    # --- mounting ------------------------------------------------------
    Step(
        "refit the adapter",
        "mounting",
        f"{POWER_OFF}\n\n"
        "The adapter goes on the DSUB face, the way the Mega would: its female "
        "headers onto the backplane, **the Teensy facing out**, its USB at the "
        "top edge. Every header fully seated and none offset by a column - "
        "look along each row. Spacers at `HM1`-`HM4`: **round, 4 mm outside "
        "diameter at most, on the front, screw heads on the back** (wider hex "
        "standoffs hit the headers at `HM2`/`HM3`; ASSEMBLY.md).",
    ),
    Step(
        "mount the backplane",
        "mounting",
        "Into the enclosure on its four 8 mm mounts (the original box's "
        "pattern, `backplane/ENCLOSURE_MOUNTING.md`). Check nothing on the "
        "back touches metal, and that the test pins and the eight LEDs can "
        "still be reached and seen.\n\n"
        "**U2D2 Power Hub mounting.** Rev A has four holes on a 42 × 42 mm "
        "square at `M1`. The hub's four outer mounting holes are 42.07 mm "
        "apart across its width and 48.04 mm along its length. Leave the PCB "
        "holes as drilled. For the installed rack, use a separate mount or "
        "adapter that supports the hub on all four standoffs and keeps its "
        "underside clear of the backplane and enclosure metal. Check the "
        "fit and cable clearance with the power off.\n\n"
        "Then the leads: the Teensy's USB and the "
        "U2D2's USB to the laptop, the rack supply to `J2` (or to the jack "
        "adapter on `J6`'s RED and BLACK lead), the servo supply "
        "to `J7` - all still switched off.",
    ),
    Step(
        "power up the mounted rack",
        "mounting",
        "Rack supply and Teensy USB on together. `BOARD 5V` and `MEGA 5V` "
        "lit, `12V` lit when the servo supply is on, every `TONE` dark.\n\n"
        "Then the Teensy check again, from here: press **`test teensy: "
        "start`** below. Every `test teensy: check` reads ok, then watch "
        "the yellow `TONE` LEDs walk 1 to 5 and press `test teensy: the tone "
        "LEDs lit 1 to 5` or `test teensy: a tone LED stayed dark`. If it "
        f"cannot talk (port, firmware), its own page {TEST_TEENSY} has the "
        "port picker and `flash firmware`.\n\n"
        "A difference from before mounting is a header pushed out of line or "
        "a lead pinched by the enclosure.",
        tool="test teensy",
        presses=(
            "start",
            "ask the board",
            "the tone LEDs lit 1 to 5",
            "a tone LED stayed dark",
        ),
    ),
    # --- the bodies, one at a time -------------------------------------
    *(
        step
        for body, connector in FEMALE_CONNECTORS[:2]
        for step in (_plug_in_female(body, connector), _check_female(body, connector))
    ),
    *_bench_steps(),
    _compare_females(),
    *(
        step
        for body, connector in FEMALE_CONNECTORS[2:]
        for step in (_plug_in_female(body, connector), _check_female(body, connector))
    ),
    _females_together(),
    _bridge_the_series_resistors(),
    *(
        Step(
            f"mount and plug in {body}",
            "the bodies",
            f"{POWER_OFF}\n\n"
            f"Mount {body} (male static v2 board), then plug in its harness. "
            f"{body}'s conductors arrive on {connectors}, both by way of "
            f"`center` (plugged in with female3): the rack's `B-J4` into "
            f"`center` `{CENTER_LATER[0][0]}` ({CENTER_LATER[0][1]}) if it "
            f"is not in yet, and `center` `{center_ref}` ({center_label}) to "
            f"{body}'s `male static` `J7`. **The rack's two cables swap "
            "sides**, as at female3: `B-J4` is the right one at the rack, "
            f"`{CENTER_LATER[0][0]}` the left one on `center` (its `Center` "
            "silkscreen the right way up), and either cable fits either "
            "socket, so follow it by hand. Then, as for the "
            "females: `5V` in range (note it), nothing warm after a minute, "
            "its rings dark, its servo answering, its angle checked against "
            "the room before any move."
            + (_damaged_line_check() if body == DAMAGED_LINE[0] else ""),
            **(
                {"tool": "test teensy", "presses": ("read the light sensors",)}
                if body == DAMAGED_LINE[0] else {}
            ),
        )
        for (body, connectors), (center_ref, center_label) in zip(
            (
                ("male1", "`A-J3` (power, shared with female3) and `B-J4`"),
                ("male2", "`A-J3` (power, shared with female3 and male1) and "
                 "`B-J4` (no power)"),
            ),
            CENTER_LATER[1:],
        )
    ),
    _males_together(),
    _the_bar(),
    # --- the speakers, before the voice cards ----------------------------
    _speakers_through_jumpers(),
    # --- the microphones ------------------------------------------------
    Step(
        "mount the microphones",
        "the microphones",
        f"{POWER_OFF}\n\n"
        "Each on its Rev C flex holder, one MAX9814 module per holder in the "
        "chosen socket. Shunts as first assembled: **JP1 2-3 (40 dB), JP2 1-2 "
        "(1:500)**, and only ever moved with the power off "
        "(`microphone-flex/README.md`). Holder `J1` is GND / +5V / OUT, the "
        "same order as every body board's `J3 MICROPHONE` - but TJ's "
        "microphone cables are not straight (see 'straighten the microphone "
        "cables').\n\n"
        "Power up. On the backplane's bottom row, `M1`-`M5` (mic direct, one "
        "per body, in body order; `AGND` at the end of the row): **about 1.23 V at rest**, 0 V when that "
        "microphone is unplugged (`shields` section 6b). Write the five "
        "readings in the note. A pin at 5 V is a microphone wired to the "
        "supply: everything off. Until 'repair the broken cable', female2's "
        "`M2` reads 0 V: her microphone cable is open.",
    ),
    _hear_a_microphone("female1"),
    _microphone_on_the_bench("female1", FEMALE_CONNECTORS[0][1]),
    # 2026-12-16: on the bench, female1's re-pinned cable heard (run
    # 14h31). 2026-12-17: female1's speaker cable broke while remounting,
    # so the room's half is done on female2, with female1's holder and
    # cable (female2's own cable is on the bench, 'repair the broken
    # cable'). The key was "back in the room: hear female1 again"; its
    # note was moved to this one.
    Step(
        "back in the room: hear female2",
        "the microphones",
        "On the bench (2026-12-16, 14:31) female1's holder on **her "
        "cable, re-pinned straight** (TJ's had `GND` in the middle, see "
        "'straighten the microphone cables') rested at 1.23 V and heard a "
        "1 kHz tone at 120-330 mV, 0 mV in its gaps. Now the room's half, "
        "on **female2**: female1's speaker cable broke while she was "
        "remounted (2026-12-17), and female2's own microphone cable is on "
        "the bench ('repair the broken cable'). So female2's speaker sounds "
        "and female2's base hears it, through female1's holder and "
        "cable.\n\n"
        f"**1. Remount.** {POWER_OFF} Jumpers off `J5`. Female1's holder in "
        "female2, facing her speaker, on female1's re-pinned cable, the "
        "cable on female2's base board's `J3 MICROPHONE`. The backplane "
        "back in the rack as at 'back in the rack': every harness on its "
        "own connector, the U2D2's lead, the servo lead, the Teensy's USB "
        "to the laptop. The jumper on `JV2` pins 1-3 for female2's voice, "
        "as at 'hear each speaker through a jumper'.\n\n"
        "**2. Where it rests.** Power up. `M2` on the backplane's bottom "
        "row against `AGND`: **about 1.23 V**. Write it in the note. "
        "0.87 V: a crossed cable or a fault in female2's harness or base "
        "board (the bench never had them). 0 V: the cable is not on `J3`.\n\n"
        "**3. Her voice, heard.** Press `test teensy: start recording "
        "female2's microphone` below, as at 'hear female1 on her "
        f"microphone': her {audio.VOICES['female2']['hz']} Hz, 3 s every "
        "6 s, for a minute, captured on Teensy pin 15. **HEARD** (8x its "
        "silence) with the pin at 1.23 V: female2's sound channel works in "
        "the room. Keep the run (`add the last run of female2's microphone "
        "to git`) and the verdict in the note.\n\n"
        "**Heard (2026-12-17, 13:17).** Run `2026_12_17_13h_17min_13s "
        "female2` on `test-results`: the pin rested at 1.275 V on every "
        "capture, nothing clipped. Her tone came out at 140-890 mV at "
        "2.5 kHz and about 0.1 mV in its gaps, 1,400x to 6,400x its "
        "silence. The waveform is a clean 2500 Hz sine, 0.73-1.82 V. The "
        "level followed the holder, held by hand: about 150 mV and "
        "350 mV with it set down farther off and turned away (the first "
        "and last cycles), 700-890 mV with it held in front of her "
        "speaker (the middle of the run). So the run proves her channel "
        "works, not how loud she is at the holder's mounted place.",
        tool="test teensy",
        presses=(
            "start recording female2's microphone",
            "stop recording female2's microphone",
            "add the last run of female2's microphone to git",
        ),
    ),
    _males_on_female2(),
    _male_speakers_swept(),
    _male_speakers_at_five_pitches(),
    _male1_patterns_heard(),
    # 2026-12-16: the cause of female1's flat 0.87 V, found after the
    # bench step heard her holder straight on J5.
    Step(
        "straighten the microphone cables",
        "the microphones",
        f"{POWER_OFF}\n\n"
        "**TJ's microphone had `GND` on the middle pin**, and the cables "
        "from each body's board to the microphone are wired for it. The "
        "body boards' `J3 MICROPHONE` (female base and male static alike) "
        "and the holder's `J1` both read, from the square pad: **1 `GND`, "
        "2 `+5V`, 3 `OUT`** (their copper). So the cable must be straight, "
        "pin 1 to pin 1, and TJ's are not: found 2026-12-16 on female1, "
        "whose pin sat at a flat 0.87 V in the room while her holder "
        "heard on the bench; her cable re-pinned and heard the same day.\n\n"
        "For each other body's microphone cable (female2's, broken, is the "
        "next step), **both ends unplugged**, meter it:\n\n"
        "- write which pin at the board end beeps to which pin at the "
        "microphone end;\n"
        "- re-pin the microphone end's JST EH housing (lift each crimp's "
        "latch with a pin, move it) until 1-1, 2-2 and 3-3 each beep;\n"
        "- each conductor against the other two, at one end: **silence**. "
        "Above all `+5V` against `OUT`: 5 V on `OUT` reaches that body's "
        "`M` pin and, through its 4.7 K, the Teensy (`shields` section 4a).\n\n"
        "Write the four findings in the note. Then, powered, `M1`-`M5` on "
        "the backplane's bottom row against `AGND`: about 1.23 V, as at "
        "'mount the microphones'. A holder that was powered through a "
        "crossed cable is heard again before it is trusted (female1's was, "
        "on the bench).",
    ),
    # 2026-12-16: the broken cable is female2's (step 1's note said
    # female1's), and is repaired later: after female1's microphone.
    Step(
        "repair the broken cable",
        "the microphones",
        "The cable between **female2's microphone and her base** (the "
        "female base v2's `J3 MICROPHONE`; step 1's note named female1, "
        "corrected 2026-12-16). Three conductors: `GND`, `+5V`, `OUT` - the "
        "holder's `J1` order, the same as her board's `J3`, so pin 1 to "
        "pin 1: not TJ's order, which had `GND` in the middle (the step "
        "before). After the repair, **both ends unplugged**, "
        "meter it:\n\n"
        "- each conductor end to end: it beeps;\n"
        "- each against the other two, at one end: **silence**. Above all "
        "`+5V` against `OUT`: 5 V on `OUT` reaches `M2` (mic direct 2) and, "
        "through its 4.7 K, Teensy pin 15 (`shields` section 4a; the 4.7 K "
        "limits the current, it does not make the pin 5 V tolerant). `+5V` "
        "against `GND` would short the rack's 5 V rail.\n\n"
        "Write what was broken and how it was repaired in the note. Then, "
        "powered, `M2` on the backplane's bottom row against `AGND`: about "
        "1.23 V, as at 'mount the microphones'.",
    ),
    # --- the voices ------------------------------------------------------
    Step(
        "solder the voice cards",
        "the voices",
        "Five voice-thomas cards, by hand, each with its body's values "
        "(`voice-thomas/variants`, ASSEMBLY.md): R1/R2 metal film at 7.62 mm, "
        "C1/C2 film (no ceramic) at 5 mm, R3 100 K. Write the pitch and the "
        "body in the box on the front, tick the table on the back.",
    ),
    Step(
        "fit the voice cards",
        "the voices",
        f"{POWER_OFF}\n\n"
        "The speaker jumpers off first, if any are still on pins 1-3. "
        "Card N in `JVN` (slot N is body N, in body order). The key stops a "
        f"card going in reversed. Update {CONFIGURATION}. Power up: every "
        "`TONE` still dark and every `L1`-`L5` pin at 0 V - nothing sings until "
        "a tone is sent.",
    ),
    # --- what has to wait -----------------------------------------------
    Step(
        "firmware 5",
        "what waits",
        "What sol2 cannot test yet: the Teensy has no port of the "
        "installation's firmware (firmware 5), so the piece cannot drive its "
        "NeoPixels, photosensors, voices or hearing (each body's NeoPixels and "
        "sensor were only checked, by `teensy_check`). It must send "
        "NeoPixel bits as `teensy_check` 6 does, 350 ns for a 0 and 700 ns "
        "for a 1 (`shields` section 7c): the library's own 250 ns lit only "
        "the first pixel of each body's strip. When it "
        f"exists: `shields` section 10, step 3 - `MEGA 5V` lit, the Teensy's "
        "LED flickering with each command, each `TONE` LED with its body, "
        "then polled capture and `goertzel.py`, every tone on its own bin. "
        "Mark this done only then.",
    ),
)

KEYS = tuple(step.key for step in STEPS)
