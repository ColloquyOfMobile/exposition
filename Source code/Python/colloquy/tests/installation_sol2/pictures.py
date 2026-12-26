# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/installation_sol2/pictures.py

"""A small drawing per step, where one helps: what to look at, where the
probes go, which way a board goes on. Pure: strings of SVG.

Drawn, not photographed, and schematic on purpose: each shows only what
its step's text says (the same pins, the same LEDs, the same numbers),
so a picture can never claim more than the documents behind the text.
Animations are SMIL inside the SVG - no script, as everywhere on this
page - and loop, so a picture opened late still shows the whole move.

Colours are the console's own (`console.css`: ink #202a2a, paper
#f5f5ee, muted #566561), plus an LED's green and yellow.
"""
import json
from functools import lru_cache
from pathlib import Path

from . import microphone_holder

INK = "#202a2a"
PAPER = "#f5f5ee"
MUTED = "#566561"
BOARD = "#2f6b4f"
GREEN = "#38c172"
YELLOW = "#f2c230"
DARK = "#c9cfc7"
RED = "#b8322a"

W, H = 360, 190


def _svg(body, title, height=H):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" '
        f'width="{W}" height="{height}" role="img" aria-label="{title}" '
        f'style="max-width:100%;height:auto;font-family:Arial,sans-serif">'
        f"<title>{title}</title>"
        f'<rect width="{W}" height="{height}" rx="8" fill="{PAPER}"/>'
        f"{body}</svg>"
    )


def _text(x, y, words, size=11, fill=INK, anchor="middle", weight="normal"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{words}</text>'
    )


# --- the backplane's eight LEDs ------------------------------------------

def _led(x, y, colour, lit, label, blink=None):
    fill = colour if lit else DARK
    anim = ""
    if blink is not None:
        values, times, dur = blink
        anim = (
            f'<animate attributeName="fill" values="{values}" keyTimes="{times}" '
            f'dur="{dur}" calcMode="discrete" repeatCount="indefinite"/>'
        )
    glow = f'<circle cx="{x}" cy="{y}" r="11" fill="{colour}" opacity=".25"/>' if lit else ""
    return (
        f"{glow}<circle cx='{x}' cy='{y}' r='7' fill='{fill}' stroke='{INK}' "
        f"stroke-width='1'>{anim}</circle>{_text(x, y + 24, label, 9)}"
    )


def leds(power_lit, chase, caption):
    """The three green supply LEDs and the five yellow TONE LEDs, as on the
    backplane's front (`shields` 6a). `chase`: TONE 1-5 one at a time for
    1 s each, then all five for 2 s, as `teensy_check`'s `l` does."""
    parts = [
        f'<rect x="14" y="40" width="{W - 28}" height="80" rx="6" fill="{BOARD}" opacity=".12" stroke="{BOARD}"/>',
        _text(W / 2, 28, caption, 12, weight="bold"),
    ]
    for i, name in enumerate(("BOARD 5V", "12V", "MEGA 5V")):
        parts.append(_led(42 + i * 46, 72, GREEN, name in power_lit, name))
    for slot in range(5):
        x = 190 + slot * 34
        if chase:
            # 7 s cycle: slot n alone during second n, all five in 5-7 s.
            steps = [(0.0, DARK), (slot / 7, YELLOW), ((slot + 1) / 7, DARK), (5 / 7, YELLOW)]
            # Keep the last word at each instant and drop repeats, so the
            # times strictly increase (slot 1 starts lit, slot 5 runs
            # straight into all five).
            timeline = {}
            for at, colour in steps:
                timeline[round(at, 4)] = colour
            kept = []
            for at, colour in sorted(timeline.items()):
                if not kept or kept[-1][1] != colour:
                    kept.append((at, colour))
            values = ";".join(colour for _, colour in kept)
            times = ";".join(f"{at:.4f}" for at, _ in kept)
            parts.append(_led(x, 72, YELLOW, False, str(slot + 1), (values, times, "7s")))
        else:
            parts.append(_led(x, 72, YELLOW, False, str(slot + 1)))
    parts.append(_text(258, 112, "TONE", 9, MUTED))
    legend = (
        "TONE 1 to 5 one at a time, then all five" if chase else "every TONE dark"
    )
    parts.append(_text(W / 2, 150, legend, 11, MUTED))
    return _svg("".join(parts), caption)


# --- a meter ---------------------------------------------------------------

def _meter(x, y, reading):
    return (
        f'<rect x="{x}" y="{y}" width="92" height="58" rx="6" fill="#e6e3d3" stroke="{INK}"/>'
        f'<rect x="{x + 8}" y="{y + 8}" width="76" height="24" rx="3" fill="#cfd8c4" stroke="{MUTED}"/>'
        f"{_text(x + 46, y + 25, reading, 12, weight='bold')}"
        f'<circle cx="{x + 28}" cy="{y + 46}" r="4" fill="{RED}"/>'
        f'<circle cx="{x + 64}" cy="{y + 46}" r="4" fill="{INK}"/>'
    )


def probes_on_test_pins():
    """Red and black probes walking the five pairs the step lists."""
    pins = ("5V", "12V", "USB", "GND")
    xs = {name: 40 + i * 62 for i, name in enumerate(pins)}
    parts = [_text(W / 2, 22, "power row (USB = MEGA 5V), everything unpowered", 12, weight="bold")]
    for name, x in xs.items():
        parts.append(f'<rect x="{x - 4}" y="104" width="8" height="22" fill="#c8a24a" stroke="{INK}"/>')
        parts.append(_text(x, 142, name, 10))
    pairs = (("5V", "GND"), ("12V", "GND"), ("USB", "GND"), ("12V", "5V"), ("5V", "USB"))
    red = ";".join(str(xs[a]) for a, _ in pairs)
    black = ";".join(str(xs[b]) for _, b in pairs)
    for colour, values in ((RED, red), (INK, black)):
        parts.append(
            f'<g><line x1="0" y1="40" x2="0" y2="100" stroke="{colour}" stroke-width="4" stroke-linecap="round"/>'
            f'<polygon points="-3,100 3,100 0,106" fill="{colour}"/>'
            f'<animateTransform attributeName="transform" type="translate" values="'
            + ";".join(f"{v} 0" for v in values.split(";"))
            + '" dur="10s" calcMode="discrete" repeatCount="indefinite"/></g>'
        )
    parts.append(_meter(260, 40, "no short"))
    parts.append(_text(W / 2, 170, "beeps and stays near 0 ohm = short: stop", 11, RED))
    return _svg("".join(parts), "where the probes go")


def mic_direct_pins():
    parts = [_text(W / 2, 22, "MIC DIRECT 1-5, microphones plugged, powered", 12, weight="bold")]
    for i in range(5):
        x = 34 + i * 44
        parts.append(f'<rect x="{x - 4}" y="96" width="8" height="22" fill="#c8a24a" stroke="{INK}"/>')
        parts.append(_text(x, 134, f"DIRECT {i + 1}", 8))
    parts.append(f'<rect x="{34 + 5 * 44 - 4}" y="96" width="8" height="22" fill="#c8a24a" stroke="{INK}"/>')
    parts.append(_text(34 + 5 * 44, 134, "AGND", 9))
    parts.append(
        f'<g><line x1="0" y1="36" x2="0" y2="92" stroke="{RED}" stroke-width="4" stroke-linecap="round"/>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="34 0;78 0;122 0;166 0;210 0" dur="10s" calcMode="discrete" repeatCount="indefinite"/></g>'
        f'<line x1="254" y1="36" x2="254" y2="92" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>'
    )
    parts.append(_meter(262, 40, "~1.23 V"))
    parts.append(_text(W / 2, 162, "0 V: that microphone unplugged  &#183;  5 V: wired to the supply, all off", 10, MUTED))
    return _svg("".join(parts), "where to meter the microphones")


# --- connectors -------------------------------------------------------------

def centre_positive_jack():
    parts = [
        _text(W / 2, 24, "5 V rack plug for the J6 adapter or J2 jack", 12, weight="bold"),
        # The usual polarity symbol: - ( C ) - (o) - +
        _text(70, 98, "&#8722;", 28),
        f'<line x1="84" y1="90" x2="118" y2="90" stroke="{INK}" stroke-width="2"/>',
        f'<path d="M140 74 A20 20 0 1 0 140 106" fill="none" stroke="{INK}" stroke-width="3"/>',
        f'<circle cx="152" cy="90" r="6" fill="{INK}"/>',
        f'<line x1="158" y1="90" x2="196" y2="90" stroke="{INK}" stroke-width="2"/>',
        _text(212, 99, "+", 28),
        _text(150, 132, "sleeve &#8722;    centre +", 11, MUTED),
        _meter(250, 62, "4.75-5.25"),
        _text(W / 2, 168, "never a 12 V adapter here", 12, RED, weight="bold"),
    ]
    return _svg("".join(parts), "centre-positive jack")


def screw_terminal_j6():
    """J6's six holes as the front is seen, the power row on their left,
    and the two ways a two-way terminal goes in: RED on +5V, BLACK on GND."""
    from .steps import J6_ROWS

    parts = [_text(W / 2, 20, "J6 seen from the front: no marking on the board", 12, weight="bold")]
    # The power row's GND and USB pins, to the left, for orientation.
    parts.append(f'<rect x="22" y="44" width="8" height="18" fill="#c8a24a" stroke="{INK}"/>')
    parts.append(_text(26, 76, "GND", 9, MUTED))
    parts.append(_text(26, 88, "test pin", 8, MUTED))
    parts.append(f'<line x1="300" y1="30" x2="300" y2="160" stroke="{INK}" stroke-width="3"/>')
    parts.append(_text(306, 60, "board", 9, MUTED, anchor="start"))
    parts.append(_text(306, 72, "edge", 9, MUTED, anchor="start"))
    xs = (90, 150, 210)
    ys = (54, 124)
    for i, x in enumerate(xs, 1):
        parts.append(_text(x, 36, f"col {i}", 9, MUTED))
    # The two ways in, each with its two wires:
    # top row cols 2-3, bottom row cols 1-2.
    for x_red, x_black, y in ((xs[1], xs[2], ys[0]), (xs[0], xs[1], ys[1])):
        for x, colour, word in ((x_red, RED, "RED"), (x_black, INK, "BLACK")):
            parts.append(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + 34}" stroke="{colour}" stroke-width="4" stroke-linecap="round"/>')
            parts.append(_text(x, y + 46, word, 10, colour, weight="bold"))
    for row, y in zip(J6_ROWS, ys):
        for net, x in zip(row, xs):
            colour = RED if net == "+5V" else INK
            parts.append(f'<circle cx="{x}" cy="{y}" r="8" fill="#c8a24a" stroke="{colour}" stroke-width="3"/>')
            parts.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{PAPER}"/>')
            parts.append(_text(x + 12, y - 9, net, 9, colour, anchor="start", weight="bold"))
    parts.append(_text(W / 2, 186, "top row cols 2-3, or bottom row cols 1-2: RED nearer the test pins", 10, MUTED))
    return _svg("".join(parts), "where RED and BLACK go on J6")


def jst_j7():
    parts = [_text(W / 2, 24, "J7  SERVO BUS · 12 V  (JST EH 3)", 12, weight="bold")]
    parts.append(f'<rect x="60" y="56" width="150" height="54" rx="4" fill="#ffffff" stroke="{INK}" stroke-width="2"/>')
    for i, (pin, net) in enumerate((("1", "GND"), ("2", "+12V"), ("3", "dxl_data"))):
        x = 85 + i * 50
        parts.append(f'<rect x="{x - 6}" y="72" width="12" height="22" fill="#c8a24a" stroke="{INK}"/>')
        parts.append(_text(x, 66, pin, 10, MUTED))
        parts.append(_text(x, 128, net, 11, RED if net == "+12V" else INK, weight="bold"))
    parts.append(_meter(250, 50, "12 V"))
    parts.append(_text(296, 128, "between 2 and 1", 10, MUTED))
    parts.append(_text(W / 2, 160, "U2D2's USB out: pin 3 to 1 must not read 12 V", 11, MUTED))
    return _svg("".join(parts), "J7 pins")


def three_wire_cable():
    """End to end, then each against the others."""
    parts = [_text(W / 2, 22, "microphone cable, both ends unplugged", 12, weight="bold")]
    wires = (("GND", INK), ("+5V", RED), ("OUT", "#2864a2"))
    for i, (name, colour) in enumerate(wires):
        y = 56 + i * 28
        parts.append(f'<line x1="70" y1="{y}" x2="290" y2="{y}" stroke="{colour}" stroke-width="5"/>')
        parts.append(_text(52, y + 4, name, 11, anchor="end"))
        parts.append(_text(308, y + 4, name, 11, anchor="start"))
    # First half of the cycle: end to end on each wire (beep). Second:
    # across pairs at one end (silence).
    parts.append(
        f'<g><circle cx="70" cy="0" r="5" fill="{RED}"/><circle cx="290" cy="0" r="5" fill="{INK}"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 56;0 84;0 112" '
        f'dur="9s" calcMode="discrete" repeatCount="indefinite"/></g>'
    )
    parts.append(_text(W / 2, 148, "each wire end to end: beeps", 11))
    parts.append(_text(W / 2, 166, "+5V against OUT, +5V against GND, OUT against GND: silence", 10, RED))
    return _svg("".join(parts), "testing the cable")


# --- boards moving ----------------------------------------------------------

def adapter(off):
    """Side view: the backplane, the adapter on its headers, the Teensy
    facing out, USB at the top edge. `off`: unplug USB, then lift."""
    lift = "0 0;0 0;0 -46;0 -46" if off else "0 -46;0 -46;0 0;0 0"
    usb = "0 0;50 0;50 0;50 0" if off else "50 0;50 0;50 0;0 0"
    title = "USB out first, then lift straight off" if off else "headers onto the backplane, Teensy facing out"
    parts = [
        _text(W / 2, 20, title, 12, weight="bold"),
        f'<rect x="30" y="150" width="300" height="10" fill="{BOARD}"/>',
        _text(180, 178, "backplane (DSUB face)", 10, MUTED),
        f'<g><animateTransform attributeName="transform" type="translate" values="{lift}" '
        f'keyTimes="0;.3;.7;1" dur="6s" repeatCount="indefinite"/>'
        f'<rect x="80" y="128" width="200" height="20" fill="#3c3c3c"/>'
        f'<rect x="70" y="118" width="220" height="10" fill="{BOARD}" opacity=".8"/>'
        f'<rect x="100" y="96" width="160" height="22" rx="2" fill="#2c4f8c"/>'
        f"{_text(180, 111, 'Teensy 4.1, facing out', 10, '#ffffff')}"
        f'<g><animateTransform attributeName="transform" type="translate" values="{usb}" '
        f'keyTimes="0;.3;.7;1" dur="6s" repeatCount="indefinite"/>'
        f'<rect x="262" y="100" width="34" height="14" fill="#9aa1a3" stroke="{INK}"/>'
        f'<line x1="296" y1="107" x2="340" y2="107" stroke="{INK}" stroke-width="4"/></g>'
        f"</g>",
        _text(180, 44, "USB at the top edge" if not off else "the USB lead is its only power", 10, MUTED),
    ]
    return _svg("".join(parts), title)


def spacers():
    parts = [
        _text(W / 2, 22, "computing-slot spacers HM1-HM4", 12, weight="bold"),
        f'<circle cx="100" cy="90" r="20" fill="#d9d9d9" stroke="{INK}" stroke-width="2"/>',
        f'<circle cx="100" cy="90" r="7" fill="{PAPER}" stroke="{INK}"/>',
        _text(100, 132, "round, &#8804; 4 mm OD", 11, BOARD, weight="bold"),
        f'<polygon points="240,64 263,77 263,103 240,116 217,103 217,77" fill="#d9d9d9" stroke="{INK}" stroke-width="2"/>',
        f'<circle cx="240" cy="90" r="7" fill="{PAPER}" stroke="{INK}"/>',
        f'<line x1="214" y1="64" x2="266" y2="116" stroke="{RED}" stroke-width="4"/>',
        _text(240, 132, "hex: hits the headers", 11, RED, weight="bold"),
        _text(W / 2, 162, "on the front; screw heads on the back", 11, MUTED),
    ]
    return _svg("".join(parts), "spacers")


def plug_in(connector):
    parts = [
        _text(W / 2, 22, f"power off, then plug into {connector}", 12, weight="bold"),
        f'<rect x="250" y="60" width="16" height="70" fill="{BOARD}"/>',
        _text(258, 150, "backplane", 10, MUTED),
        f'<path d="M232 68 L250 72 L250 118 L232 122 Z" fill="#9aa1a3" stroke="{INK}"/>',
        _text(240, 52, connector, 11, weight="bold"),
        f'<g><animateTransform attributeName="transform" type="translate" values="-70 0;0 0;0 0" '
        f'keyTimes="0;.5;1" dur="4s" repeatCount="indefinite"/>'
        f'<path d="M190 70 L230 74 L230 116 L190 120 Z" fill="#c9c9c9" stroke="{INK}"/>'
        f'<line x1="40" y1="95" x2="190" y2="95" stroke="{INK}" stroke-width="8"/></g>',
        f'<g transform="translate(40 136)"><circle r="11" fill="none" stroke="{RED}" stroke-width="2.5"/>'
        f'<line x1="0" y1="-14" x2="0" y2="-2" stroke="{RED}" stroke-width="2.5"/></g>',
        _text(58, 140, "everything off", 10, RED, anchor="start"),
    ]
    return _svg("".join(parts), f"plugging into {connector}")


NOW = "#e0a800"
IN_PLACE = "#8c9692"


def _center_plan(body):
    """For one body's step: what is plugged now, what is already in since
    an earlier step, what waits - for the rack's two cables and center's
    sockets. Out of the order 'plug in female3', 'mount and plug in male1',
    'mount and plug in male2' run in."""
    from . import steps

    a, out_f3 = steps.CENTER_FROM_A[0], steps.CENTER_TO_FEMALE3[0]
    (b, _), (out_m1, _), (out_m2, _) = steps.CENTER_LATER
    order = (
        ("female3", ("A-J3", a, out_f3)),
        ("male1", ("B-J4", b, out_m1)),
        ("male2", (out_m2,)),
    )
    plan, seen = {}, False
    for name, parts in order:
        state = "now" if name == body else ("in" if not seen else "later")
        seen = seen or name == body
        for part in parts:
            plan[part] = state
    return plan


def through_center(body="female3"):
    """A body's cables through center: the rack's A-J3 to center's J3 and
    B-J4 to its J6, then one cable from center to each body. Both ends
    drawn where their copper puts them - the backplane's plot for the rack,
    center's own .kicad_pcb for the bar - because that is the trap: A is
    the left of the pair at the rack and the right one on center, and both
    sockets take either cable. Yellow is this step's, grey already in,
    dashed later."""
    from colloquy.hardware.electronics import harness
    from . import steps

    plan = _center_plan(body)
    colour = {"now": NOW, "in": IN_PLACE, "later": DARK}
    height = 310
    title = {
        "female3": "A-J3: left at the rack, right on center",
        "male1": "B-J4: right at the rack, left on center",
        "male2": "both rack cables in: J7 out to male2",
    }[body]
    parts = [_text(W / 2, 20, title, 12, weight="bold")]

    # The rack end: the bottom of the backplane's front, to scale.
    plot = _plot()
    bx0 = -plot["offset mm"][0]
    by1 = -plot["offset mm"][1] + plot["size mm"][1]
    s = 140 / plot["size mm"][0]
    left, bottom = 14, 168

    def bp(x, y):
        return left + (x - bx0) * s, bottom - (by1 - y) * s

    parts.append(
        f'<path d="M{left} 50 L{left} {bottom} L{left + 140} {bottom} L{left + 140} 50" '
        f'fill="{BOARD}" fill-opacity=".12" stroke="{BOARD}"/>'
        f'<line x1="{left}" y1="50" x2="{left + 140}" y2="50" stroke="{BOARD}" stroke-dasharray="3 3"/>'
    )
    parts.append(_text(left + 70, 66, "backplane, front", 10, MUTED))
    ends = {}
    for ref in ("A-J3", "B-J4"):
        x0, _, x1, _ = plot["parts"][ref]["box"]
        (sx0, _), (sx1, _) = bp(x0, by1), bp(x1, by1)
        parts.append(f'<rect x="{sx0}" y="{bottom}" width="{sx1 - sx0}" height="8" '
                     f'fill="{colour[plan[ref]]}" stroke="{INK}"/>')
        parts.append(_text((sx0 + sx1) / 2, bottom - 6, ref, 11, weight="bold"))
        ends[ref] = ((sx0 + sx1) / 2, bottom + 8)
    for name, ref in steps.FEMALE_CONNECTORS[:2]:
        x0, y0, x1, y1 = plot["parts"][ref]["box"]
        (sx0, sy0), (sx1, sy1) = bp(x0, y0), bp(x1, y1)
        parts.append(f'<rect x="{sx0 - 2}" y="{sy0}" width="{sx1 - sx0 + 4}" height="{sy1 - sy0}" fill="{DARK}" stroke="{MUTED}"/>')
        inward = 8 if sx0 < left + 70 else -8
        parts.append(_text((sx0 + sx1) / 2 + inward, sy0 - 4, f"{ref} {name}", 8, MUTED,
                           anchor="start" if inward > 0 else "end"))

    # The bar end: center, from its component side, to scale.
    ex0, ey0, ex1, ey1 = harness.edges("center")
    c = 125 / (ex1 - ex0)
    cl, ct = 222, 50

    def cp(x, y):
        return cl + (x - ex0) * c, ct + (y - ey0) * c

    cw, ch = (ex1 - ex0) * c, (ey1 - ey0) * c
    parts.append(f'<rect x="{cl}" y="{ct}" width="{cw}" height="{ch}" fill="{BOARD}" fill-opacity=".12" stroke="{BOARD}"/>')
    for words, x, y in harness.silkscreen("center"):
        if words == "Center":
            parts.append(_text(*cp(x, y + 1.5), words, 9, BOARD, weight="bold"))
    for ref, (x0, y0, x1, y1) in harness.pad_boxes("center").items():
        # A DSUB's body reaches from its pads to the edge it sits on.
        if ref == steps.CENTER_SERVO_TAP[0]:
            x0, y0, x1, y1 = x0 - 1, y0 - 2, x1 + 1, y1 + 2
        elif y0 > (ey0 + ey1) / 2 and x1 - x0 > y1 - y0:
            y1 = ey1 + 2
        elif x1 - x0 > y1 - y0:
            y0 = ey0 - 2
        elif x0 < (ex0 + ex1) / 2:
            x0 = ex0 - 2
        else:
            x1 = ex1 + 2
        (sx0, sy0), (sx1, sy1) = cp(x0, y0), cp(x1, y1)
        state = plan.get(ref, "later")
        parts.append(f'<rect x="{sx0}" y="{sy0}" width="{sx1 - sx0}" height="{sy1 - sy0}" '
                     f'fill="{colour[state]}" stroke="{INK if state == "now" else MUTED}"/>')
        ends[ref] = ((sx0 + sx1) / 2, sy0, sy1, sx0, sx1)

    def weight_of(ref):
        return "bold" if plan.get(ref) == "now" else "normal"

    def ink_of(ref):
        return INK if plan.get(ref) == "now" else MUTED

    a, out_f3 = steps.CENTER_FROM_A[0], steps.CENTER_TO_FEMALE3[0]
    (b, _), (out_m1, _), (out_m2, _) = steps.CENTER_LATER
    tap = steps.CENTER_SERVO_TAP[0]
    parts.append(_text(ends[a][0], ends[a][1] - 5, f"{a} = A", 11, ink_of("A-J3"), weight="bold"))
    parts.append(_text(ends[b][0], ends[b][1] - 5, f"{b} = B", 11, ink_of("B-J4"), weight="bold"))
    parts.append(_text(ends[tap][0], ends[tap][2] + 11, f"{tap} bar servo", 8, MUTED))
    parts.append(_text(ends[out_f3][0], ends[out_f3][1] - 5, f"{out_f3} up to female3",
                       10, ink_of(out_f3), weight=weight_of(out_f3)))
    # J7 and J4 face each other at one height: J7's words on the upper
    # rows, J4's on the lower, so neither runs into the other.
    for ref, male, upper in ((out_m2, "male2", True), (out_m1, "male1", False)):
        x, y0, y1, sx0, sx1 = ends[ref]
        on_right = x > cl + cw / 2
        tx = sx0 - 4 if on_right else sx1 + 4
        anchor = "end" if on_right else "start"
        lines = [(f"{ref} to {male}", weight_of(ref))]
        if plan[ref] == "now":
            lines.append(("his male static J7", "normal"))
        first = y0 + 10 if upper else y1 - 3 - 11 * (len(lines) - 1)
        for n, (words, weight) in enumerate(lines):
            parts.append(_text(tx, first + 11 * n, words, 9, ink_of(ref), anchor, weight))

    # The cables: this step's in yellow with a dot riding along it.
    paths = {
        "A-J3": (ends["A-J3"], ends[a], 282),
        "B-J4": (ends["B-J4"], ends[b], 254),
    }
    for ref, ((x0, y0), (x1, _, y1, _, _), level) in paths.items():
        d = f"M{x0} {y0} L{x0} {level} L{x1} {level} L{x1} {y1}"
        state = plan[ref]
        if state == "later":
            parts.append(f'<path d="{d}" fill="none" stroke="{DARK}" stroke-width="5" stroke-dasharray="7 5"/>')
            parts.append(_text((x0 + x1) / 2, level - 6, f"{ref} cable: not now", 9, MUTED))
            continue
        parts.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="7"/>')
        parts.append(f'<path d="{d}" fill="none" stroke="{colour[state]}" stroke-width="4"/>')
        if state == "now":
            parts.append(
                f'<circle r="5" fill="{PAPER}" stroke="{INK}" stroke-width="2">'
                f'<animateMotion dur="4s" repeatCount="indefinite" path="{d}"/></circle>'
            )
        else:
            parts.append(_text((x0 + x1) / 2, level - 6, f"{ref} cable: in already", 9, MUTED))
    new_cable = next((ref for ref in ("A-J3", "B-J4") if plan[ref] == "now"), None)
    footer = (
        f"{new_cable} cable: both sockets take either - follow it by hand"
        if new_cable else "B-J4 into J6 first, if it is not in yet"
    )
    parts.append(_text(W / 2, 300, footer, 9, RED))
    return _svg("".join(parts), f"{body} through center", height)


def voice_card():
    parts = [
        _text(W / 2, 22, "card N into JVN: the key stops it reversed", 12, weight="bold"),
        f'<rect x="60" y="140" width="240" height="10" fill="{BOARD}"/>',
    ]
    for i in range(3):
        for row in range(2):
            x = 150 + i * 20
            if (i, row) == (2, 1):
                parts.append(f'<rect x="{x - 3 + row * 6}" y="126" width="6" height="14" fill="none" stroke="{RED}" stroke-dasharray="2 2"/>')
                continue
            parts.append(f'<rect x="{x - 3 + row * 6}" y="126" width="6" height="14" fill="#c8a24a" stroke="{INK}"/>')
    parts.append(
        f'<g><animateTransform attributeName="transform" type="translate" values="0 -22;0 0;0 0" '
        f'keyTimes="0;.5;1" dur="4s" repeatCount="indefinite"/>'
        f'<rect x="120" y="66" width="120" height="58" rx="3" fill="{BOARD}" opacity=".85"/>'
        f"{_text(180, 90, 'voice card', 11, '#ffffff')}"
        f"{_text(180, 106, 'pitch / body', 9, '#ffffff')}</g>"
    )
    parts.append(_text(250, 175, "pin 6 removed = the key", 10, RED))
    return _svg("".join(parts), "fitting a voice card")


def speaker_jumper():
    """One empty voice slot as the board has it (pin 1 top left, the gap
    bottom right), a jumper coming down onto pins 1 and 3, pins 3-5
    crossed out; then where the square goes from there."""
    parts = [
        _text(W / 2, 20, "a jumper on pins 1 and 3 of each JV slot", 12, weight="bold"),
    ]
    # The header: two columns, three rows, 34 px a pitch.
    x1, x2, y0, pitch = 70, 104, 58, 34
    names = {
        (0, 0): ("1", "tone", INK), (1, 0): ("2", "GND", MUTED),
        (0, 1): ("3", "line", INK), (1, 1): ("4", "AGND", MUTED),
        (0, 2): ("5", "+5V", RED),
    }
    parts.append(f'<rect x="{x1 - 20}" y="{y0 - 20}" width="{x2 - x1 + 40}" height="{2 * pitch + 40}" rx="3" fill="{BOARD}"/>')
    for (col, row), (number, net, colour) in names.items():
        x, y = (x1, x2)[col], y0 + row * pitch
        shape = (
            f'<rect x="{x - 6}" y="{y - 6}" width="12" height="12" fill="#c8a24a" stroke="{INK}"/>'
            if number == "1" else
            f'<circle cx="{x}" cy="{y}" r="6" fill="#c8a24a" stroke="{INK}"/>'
        )
        parts.append(shape)
        if col == 0:
            parts.append(_text(x - 26, y + 4, f"{number} {net}", 10, colour, "end", "bold"))
        else:
            parts.append(_text(x + 26, y + 4, f"{number} {net}", 10, colour, "start"))
    gx, gy = x2, y0 + 2 * pitch
    parts.append(f'<circle cx="{gx}" cy="{gy}" r="6" fill="none" stroke="{RED}" stroke-dasharray="2 2"/>')
    parts.append(_text(gx + 26, gy + 4, "gap = key", 10, RED, "start"))
    # Never 3-5.
    my = y0 + 1.5 * pitch
    parts.append(f'<line x1="{x1 - 12}" y1="{my - 10}" x2="{x1 + 12}" y2="{my + 10}" stroke="{RED}" stroke-width="3"/>')
    parts.append(f'<line x1="{x1 - 12}" y1="{my + 10}" x2="{x1 + 12}" y2="{my - 10}" stroke="{RED}" stroke-width="3"/>')
    # The jumper, coming down onto 1-3 and staying.
    parts.append(
        f'<g><animateTransform attributeName="transform" type="translate" values="0 -40;0 0;0 0" '
        f'keyTimes="0;.4;1" dur="4s" repeatCount="indefinite"/>'
        f'<rect x="{x1 - 10}" y="{y0 - 12}" width="20" height="{pitch + 24}" rx="4" fill="{INK}" opacity=".9"/>'
        f"{_text(x1, y0 + pitch / 2 + 4, 'J', 10, PAPER, weight='bold')}</g>"
    )
    # Where the square goes: the line, the body, its amplifier, its speaker.
    chain = (("L1-L5", 208), ("harness", 254), ("amp", 302))
    y = 62
    for label, x in chain:
        parts.append(_text(x, y - 10, label, 9, MUTED))
    parts.append(f'<line x1="190" y1="{y}" x2="318" y2="{y}" stroke="{YELLOW}" stroke-width="3"/>')
    # A dot running along it, and the speaker answering.
    parts.append(
        f'<circle r="4" fill="{YELLOW}" stroke="{INK}">'
        f'<animateMotion dur="1.2s" repeatCount="indefinite" path="M190 {y} L318 {y}"/></circle>'
    )
    sx = 330
    parts.append(f'<path d="M{sx - 8} {y - 7} L{sx} {y - 7} L{sx + 10} {y - 16} L{sx + 10} {y + 16} L{sx} {y + 7} L{sx - 8} {y + 7} Z" fill="{INK}"/>')
    for r in (8, 14):
        parts.append(
            f'<path d="M{sx + 12 + r / 2} {y - r} Q{sx + 14 + r} {y} {sx + 12 + r / 2} {y + r}" '
            f'fill="none" stroke="{INK}" stroke-width="1.5">'
            f'<animate attributeName="opacity" values="0;1;0" dur="1.2s" repeatCount="indefinite"/></path>'
        )
    parts.append(_text(262, 96, "play &lt;body&gt;'s speaker: 3 s of its", 10))
    parts.append(_text(262, 110, "pitch, its TONE LED half-lit", 10))
    parts.append(_text(W / 2, 176, "never pins 3-5: +5V onto the amplifier's input", 10, RED, weight="bold"))
    return _svg("".join(parts), "a speaker jumper on a voice slot")


# --- on the bench: a strip on a body connector ------------------------------
#
# 2026-11-30: the probe first landed on pin 7 (+12V) for ground, and a
# ring's three leads had to be matched to three jumper colours by beeping.
# The face is drawn as the backplane's DSUB-15 (pins, long row on top) is
# seen from the front; the pins are `steps.DSUB_*`, held to the copper.

LEAD_GND = "#202a2a"
LEAD_5V = "#d6402f"
LEAD_DIN = "#e0a800"
PIXEL_WHITE = "#fffbe8"
PIXEL_BLUE = "#3b82d6"
PIXEL_RED = "#e5483a"


def _dsub_face(x, y, marked):
    """A DSUB-15 male face at (x, y), pin 1 top left; `marked` maps a pin
    number to (fill, bold)."""
    parts = [
        f'<path d="M{x} {y} L{x + 196} {y} L{x + 182} {y + 62} L{x + 14} {y + 62} Z" '
        f'fill="#d9d9d4" stroke="{INK}"/>'
    ]
    centres = {}
    for pin in range(1, 16):
        if pin <= 8:
            cx, cy = x + 21 + (pin - 1) * 22, y + 18
        else:
            cx, cy = x + 32 + (pin - 9) * 22, y + 44
        centres[pin] = (cx, cy)
        fill, bold = marked.get(pin, ("#f0f0ea", False))
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{8 if bold else 7}" fill="{fill}" '
            f'stroke="{INK}" stroke-width="{2 if bold else 1}"/>'
        )
        colour = "#ffffff" if fill in (LEAD_GND, LEAD_5V) else INK
        parts.append(_text(cx, cy + 3.5, str(pin), 9, colour, weight="bold" if bold else "normal"))
    return "".join(parts), centres


def dsub_to_strip(connector):
    """Three jumpers from the body connector to a strip: GND on 8 (top
    right, beside +12V on 7), data on 13, 5 V on 15."""
    from . import steps

    gnd, din, five = steps.DSUB_GND_PIN, steps.DSUB_NEOPIXEL_PIN, steps.DSUB_5V_PIN
    face, at = _dsub_face(
        20, 44,
        {gnd: (LEAD_GND, True), din: (LEAD_DIN, True), five: (LEAD_5V, True), 7: (PAPER, False)},
    )
    leads = ((gnd, LEAD_GND, "GND"), (din, LEAD_DIN, "DIN (data in)"), (five, LEAD_5V, "5V"))
    parts = [_text(W / 2, 22, f"{connector}'s face: three jumpers to the strip", 12, weight="bold"), face]
    for row, (pin, colour, name) in enumerate(leads):
        px, py = at[pin]
        ty = 52 + row * 30
        lane = 222 + row * 8
        rise = py - 12 if pin == gnd else py + 12
        turn = 36 if pin == gnd else 122 + row * 6
        parts.append(
            f'<path d="M{px} {rise} L{px} {turn} L{lane} {turn} L{lane} {ty} L268 {ty}" '
            f'fill="none" stroke="{colour}" stroke-width="3"/>'
        )
        parts.append(
            f'<rect x="268" y="{ty - 10}" width="80" height="20" rx="4" fill="{colour}" opacity=".18" stroke="{colour}"/>'
        )
        parts.append(_text(308, ty + 4, name, 10, weight="bold"))
    sx, sy = at[7]
    parts.append(
        f'<circle cx="{sx}" cy="{sy}" r="10" fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="3 2"/>'
    )
    parts.append(_text(W / 2, 152, "7 = +12V, right beside GND on 8: keep clear", 10, RED))
    parts.append(_text(W / 2, 168, "beep each jumper to its strip lead first; the strip's", 10, MUTED))
    parts.append(_text(W / 2, 182, "silkscreen (DIN, not DOUT) wins over wire colours", 10, MUTED))
    return _svg("".join(parts), f"{connector} to a strip")


LEAD_OUT = "#2864a2"


def microphone_on_dsub(connector):
    """2026-12-16: the holder's `J1` (JST EH: 1 GND, 2 +5V, 3 OUT) wired
    straight onto a female's connector - OUT on 6, GND on 8, +5V on 15,
    +12V on 7 between OUT and GND - and the tone out of this computer's
    speaker, a hand's width away."""
    from . import steps

    gnd, five, out, twelve = (
        steps.DSUB_GND_PIN, steps.DSUB_5V_PIN, steps.DSUB_MICROPHONE_PIN, steps.DSUB_12V_PIN,
    )
    face, at = _dsub_face(
        20, 44,
        {gnd: (LEAD_GND, True), five: (LEAD_5V, True), out: (LEAD_OUT, True), twelve: (PAPER, False)},
    )
    parts = [_text(W / 2, 20, f"{connector}'s face: the holder's J1 straight on", 12, weight="bold"), face]
    parts.append(_text(310, 40, "holder J1", 10, MUTED, weight="bold"))
    # (pin, colour, J1's words, row y, rise to, lane x)
    leads = (
        (out, LEAD_OUT, "J1 pin 3 OUT", 56, 30, 240),
        (gnd, LEAD_GND, "J1 pin 1 GND", 84, 36, 230),
        (five, LEAD_5V, "J1 pin 2 +5V", 112, 124, 222),
    )
    for pin, colour, words, ty, turn, lane in leads:
        px, py = at[pin]
        start = py - 12 if turn < py else py + 12
        parts.append(
            f'<path d="M{px} {start} L{px} {turn} L{lane} {turn} L{lane} {ty} L266 {ty}" '
            f'fill="none" stroke="{colour}" stroke-width="3"/>'
        )
        parts.append(
            f'<rect x="266" y="{ty - 10}" width="86" height="20" rx="4" fill="{colour}" '
            f'opacity=".18" stroke="{colour}"/>'
        )
        parts.append(_text(309, ty + 4, words, 10, weight="bold"))
    sx, sy = at[twelve]
    parts.append(
        f'<circle cx="{sx}" cy="{sy}" r="10" fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="3 2"/>'
    )
    parts.append(_text(W / 2, 146, f"{twelve} = +12V, between OUT on {out} and GND on {gnd}: nothing on it", 10, RED))
    # The tone: this computer's speaker, sound crossing to the microphone.
    parts.append(f'<rect x="36" y="164" width="22" height="30" rx="3" fill="{INK}"/>')
    parts.append(f'<path d="M58 172 L76 160 L76 198 L58 186 Z" fill="{INK}"/>')
    for i, r in enumerate((14, 26, 38)):
        parts.append(
            f'<path d="M{80 + r * 0.4} {179 - r * 0.7} Q{86 + r} 179 {80 + r * 0.4} {179 + r * 0.7}" '
            f'fill="none" stroke="{LEAD_OUT}" stroke-width="2">'
            f'<animate attributeName="opacity" values="0;1;0" dur="1.2s" begin="{i * 0.3:.1f}s" '
            f'repeatCount="indefinite"/></path>'
        )
    parts.append(f'<circle cx="150" cy="179" r="9" fill="#3a3a3a" stroke="{INK}"/>')
    parts.append(f'<circle cx="150" cy="179" r="4" fill="#8a8a8a"/>')
    parts.append(_text(200, 176, "the microphone, facing it,", 10, anchor="start"))
    parts.append(_text(200, 190, "a hand's width away", 10, anchor="start"))
    parts.append(_text(W / 2, 218, "this computer plays the pitch 3 s every 6 s; beep each jumper first", 10, MUTED))
    return _svg("".join(parts), f"the microphone straight on {connector}", height=232)


def _pixel_row(y, colours, label, verdict, good):
    parts = [_text(14, y - 12, label, 10, anchor="start", weight="bold")]
    for i, colour in enumerate(colours):
        cx = 24 + i * 22
        if colour != DARK:
            glow = YELLOW if colour == PIXEL_WHITE else colour
            parts.append(f'<circle cx="{cx}" cy="{y}" r="10" fill="{glow}" opacity=".45"/>')
        parts.append(
            f'<rect x="{cx - 6}" y="{y - 6}" width="12" height="12" rx="2" '
            f'fill="{colour}" stroke="{INK}" stroke-width=".8"/>'
        )
    parts.append(_text(W - 14, y + 4, verdict, 10, GREEN if good else RED, anchor="end", weight="bold"))
    return "".join(parts)


def what_the_strip_shows():
    """`teensy_check` sends every pixel 0, 0, 0, 32 (GRBW, white only).
    An RGBW strip shows dim white; an RGB ring reads the same bytes three
    at a time - off, green, red, blue, repeating - which is just as good a
    pass: every pixel decoded and passed the data on. An unlit pixel's
    package looks white: look for light, not colour."""
    white = [PIXEL_WHITE] * 12
    rgb = [DARK, GREEN, PIXEL_RED, PIXEL_BLUE] * 3
    room = [PIXEL_WHITE, GREEN] + [DARK] * 10
    parts = [
        _text(W / 2, 20, "what a pass looks like (12 pixels shown)", 12, weight="bold"),
        _pixel_row(52, white, "RGBW strip: all dim white", "pass", True),
        _pixel_row(96, rgb, "RGB ring: off, green, red, blue, repeating", "pass", True),
        _pixel_row(140, room, "first one or two, then dark (the room)", "fault", False),
        _text(W / 2, 176, "an unlit pixel looks white too: look for light", 10, MUTED),
    ]
    return _svg("".join(parts), "what the strip shows")


def harness_chain():
    """Female1's chain from J5 to her strip, one piece added at a time,
    the known-good strip always at the far end."""
    from . import steps

    pins = steps.FEMALE_BASE_JST_PINS
    pieces = (
        ("J5", "backplane", BOARD),
        ("J1 | J3", "female static", "#6b7a8f"),
        ("J7 | J5", "female base", "#6b7a8f"),
        ("strip", "known good", LEAD_DIN),
    )
    parts = [_text(W / 2, 20, "add one piece at a time; the good strip always last", 12, weight="bold")]
    for i, (refs, name, colour) in enumerate(pieces):
        x = 14 + i * 88
        parts.append(f'<rect x="{x}" y="44" width="68" height="44" rx="5" fill="{colour}" opacity=".2" stroke="{colour}"/>')
        parts.append(_text(x + 34, 62, refs, 10, weight="bold"))
        parts.append(_text(x + 34, 78, name, 9, MUTED))
        if i:
            dash = ' stroke-dasharray="5 3"' if i == 2 else ""
            parts.append(f'<line x1="{x - 20}" y1="66" x2="{x}" y2="66" stroke="{INK}" stroke-width="4"{dash}/>')
    parts.append(_text(190, 104, "through her joint: flex it on the meter", 9, RED))
    parts.append(
        _text(W / 2, 132, f"female base J5 (JST EH): {pins['GND']} GND, {pins['5V']} 5V, {pins['signal']} DIN", 11)
    )
    parts.append(_text(W / 2, 152, "good strip lights there: the harness is good,", 10, MUTED))
    parts.append(_text(W / 2, 166, "and her own strip is the fault", 10, MUTED))
    return _svg("".join(parts), "the harness on the bench")


# --- the photosensor loads --------------------------------------------------
#
# 2026-12-03: the eleven 10 K loads come off, female1's RP1 first. They are
# alike 0603s in two rows, each name printed above its own part (RP1's above
# and to the right), so the printed `RP7` sits between RP1 and RP7.

def photosensor_loads(take_off):
    """The two rows as the front is seen, every name where the silkscreen
    puts it; `take_off` in yellow, and - while it is RP1 alone - the two
    parts it is mistaken for in red, with the beep from J5 pin 5."""
    from . import steps

    first = steps.ALL_LOADS[0]
    alone = tuple(take_off) == (first,)
    beside, below = steps.ALL_LOADS[1], steps.ALL_LOADS[len(steps.TOP_ROW)]
    title = (
        f"{first} is female1's: beep it to J5 pin {steps.DSUB_PHOTOSENSOR_PIN} first"
        if alone else "RP2-RP11, one at a time, name above each"
    )
    parts = [_text(W / 2, 18, title, 12, weight="bold")]
    x0, top, bottom, step = 128, 72, 132, 38
    places = {}
    for i, ref in enumerate(steps.ALL_LOADS):
        row = 0 if ref in steps.TOP_ROW else 1
        col = i if row == 0 else i - len(steps.TOP_ROW)
        places[ref] = (x0 + col * step, top if row == 0 else bottom)
    for ref, (x, y) in places.items():
        if ref in take_off:
            colour, width = YELLOW, 3
            parts.append(f'<rect x="{x - 12}" y="{y - 17}" width="24" height="34" rx="6" fill="{YELLOW}" opacity=".3"/>')
        elif alone and ref in (beside, below):
            colour, width = RED, 2
        elif not alone and ref == first:
            colour, width = DARK, 1
        else:
            colour, width = MUTED, 1
        gone = not alone and ref == first
        # The part, standing: AGND pad on top, the sensor's line below.
        if not gone:
            parts.append(f'<rect x="{x - 4}" y="{y - 9}" width="8" height="18" fill="#3a3a3a" stroke="{colour}" stroke-width="{width}"/>')
        parts.append(f'<rect x="{x - 5}" y="{y - 12}" width="10" height="5" fill="#c8a24a" stroke="{INK}" stroke-width=".6"/>')
        parts.append(f'<rect x="{x - 5}" y="{y + 7}" width="10" height="5" fill="#c8a24a" stroke="{INK}" stroke-width=".6"/>')
        # Its printed name: above it, RP1's above and to the right.
        lx = x + 14 if ref == first else x
        parts.append(_text(lx, y - 20, ref, 9, INK if not gone else MUTED, weight="bold" if ref in take_off else "normal"))
        if alone and ref in (beside, below):
            parts.append(f'<line x1="{x - 8}" y1="{y - 8}" x2="{x + 8}" y2="{y + 8}" stroke="{RED}" stroke-width="2.5"/>')
    if alone:
        fx, fy = places[first]
        # J5 pin 5 on the left, the probe to RP1's lower pad.
        parts.append(f'<rect x="12" y="{fy - 4}" width="62" height="30" rx="4" fill="#d9d9d4" stroke="{INK}"/>')
        parts.append(_text(43, fy + 9, "J5", 10, weight="bold"))
        parts.append(_text(43, fy + 21, f"pin {steps.DSUB_PHOTOSENSOR_PIN}", 9))
        parts.append(
            f'<path d="M74 {fy + 11} L{fx - 14} {fy + 11} L{fx - 5} {fy + 10}" fill="none" '
            f'stroke="{RED}" stroke-width="2.5"/>'
        )
        parts.append(_text(98, fy + 6, "beeps", 10, GREEN, weight="bold"))
        parts.append(_text(43, fy - 12, "female1", 10, weight="bold"))
        parts.append(_text(W / 2, 170, f"{beside} and {below}: silent from J5 pin {steps.DSUB_PHOTOSENSOR_PIN} - not hers", 10, RED))
        parts.append(_text(W / 2, 184, f"the {below} printed under {first} names the part below it", 10, MUTED))
    else:
        parts.append(_text(W / 2, 172, "RP1 already off; each name is printed above its part", 10, MUTED))
    return _svg("".join(parts), title)


PICTURES = {
    "bench: the NeoPixel outputs": lambda: dsub_to_strip("J5"),
    "bench: a strip on the connector": lambda: dsub_to_strip("J5") + what_the_strip_shows(),
    "bench: a female's harness and base board": lambda: harness_chain() + what_the_strip_shows(),
    "bench: the wider NeoPixel pulse": what_the_strip_shows,
    "test teensy passes": lambda: leds({"MEGA 5V"}, True, "only the Teensy's USB in"),
    "unplug and take the adapter off": lambda: adapter(off=True),
    "meter the bare backplane unpowered": probes_on_test_pins,
    "power the bare backplane": lambda: centre_positive_jack() + leds({"BOARD 5V"}, False, "rack supply alone, no shield"),
    "solder the screw terminal at J6": screw_terminal_j6,
    "servo supply through J7": lambda: jst_j7() + leds({"12V"}, False, "servo supply alone: BOARD 5V must stay dark"),
    "refit the adapter": lambda: adapter(off=False) + spacers(),
    "power up the mounted rack": lambda: leds({"BOARD 5V", "MEGA 5V", "12V"}, True, "mounted, all on, test teensy running"),
    "repair the broken cable": three_wire_cable,
    "plug in female1": lambda: plug_in("J5"),
    "plug in female2": lambda: plug_in("J1"),
    "plug in female3": through_center,
    "mount and plug in male1": lambda: through_center("male1"),
    "mount and plug in male2": lambda: through_center("male2"),
    "mount the microphones": lambda: microphone_holder.picture() + mic_direct_pins(),
    "hear female1 on her microphone": microphone_holder.picture,
    "bench: female1's microphone straight on J5": lambda: (
        microphone_on_dsub("J5") + microphone_holder.picture()
    ),
    "fit the voice cards": voice_card,
    "hear each speaker through a jumper": speaker_jumper,
    "take off female1's photosensor load RP1": lambda: photosensor_loads(("RP1",)),
    "take off the other photosensor loads RP2-RP11": lambda: photosensor_loads(
        tuple(f"RP{n}" for n in range(2, 12))
    ),
}


# --- the real board ---------------------------------------------------------
#
# KiCad's own plot of the backplane's front (`export_backplane_front.py`),
# served as a static file, with rings drawn over it in board millimetres:
# an overview to find the place, then a close-up to find the pin. Every
# label is the silkscreen's, so what the page says is what the board says.

HARDWARE = Path(__file__).resolve().parents[2] / "server2" / "static" / "hardware"
PLOT_URL = "/static/hardware/backplane-front.svg"
PCB_GREEN = "#1d3b2f"
RING = "#ffd23f"


@lru_cache(maxsize=None)
def _plot():
    return json.loads((HARDWARE / "backplane-front.json").read_text(encoding="utf-8"))


def _box(ref):
    part = _plot()["parts"][ref]
    x0, y0, x1, y1 = part["box"]
    pad = 1.1 if part["pads"] == 1 else 1.6
    return x0 - pad, y0 - pad, x1 + pad, y1 + pad


def _board_svg(view, width, marks, avoid, label_size, title):
    """One view of the plot: `view` is (x0, y0, x1, y1) in board mm."""
    ox, oy = _plot()["offset mm"]
    sw, sh = _plot()["size mm"]
    x0, y0, x1, y1 = view
    height = round(width * (y1 - y0) / (x1 - x0))
    stroke = (x1 - x0) / width * 2.2
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" '
        f'width="{width}" height="{height}" role="img" aria-label="{title}" '
        f'style="max-width:100%;height:auto;font-family:Arial,sans-serif;margin:0 8px 8px 0">'
        f"<title>{title}</title>"
        f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{PCB_GREEN}"/>'
        f'<image href="{PLOT_URL}" x="{-ox}" y="{-oy}" width="{sw}" height="{sh}"/>'
    ]
    every = [(r, l, RING) for r, l in marks] + [(r, l, "#ff5a4f") for r, l in avoid]
    for index, (refs, label, colour) in enumerate(every):
        refs = (refs,) if isinstance(refs, str) else refs
        boxes = [_box(ref) for ref in refs]
        bx0 = min(b[0] for b in boxes)
        by0 = min(b[1] for b in boxes)
        bx1 = max(b[2] for b in boxes)
        by1 = max(b[3] for b in boxes)
        parts.append(
            f'<rect x="{bx0}" y="{by0}" width="{bx1 - bx0}" height="{by1 - by0}" '
            f'rx="{min(bx1 - bx0, by1 - by0) / 2}" fill="none" stroke="{colour}" stroke-width="{stroke}">'
            f'<animate attributeName="stroke-opacity" values="1;.35;1" dur="1.6s" repeatCount="indefinite"/></rect>'
        )
        if label_size:
            # Neighbours alternate above and below: test pins sit 2.54 mm
            # apart, closer than a label is wide.
            y = by0 - label_size * 0.4 if index % 2 == 0 else by1 + label_size * 1.1
            parts.append(
                f'<text x="{(bx0 + bx1) / 2}" y="{y}" font-size="{label_size}" '
                f'text-anchor="middle" fill="{colour}" stroke="{PCB_GREEN}" stroke-width="{label_size / 5}" '
                f'paint-order="stroke" font-weight="bold">{label}</text>'
            )
    parts.append("</svg>")
    return "".join(parts)


def board(title, marks, zooms=(), avoid=()):
    """The whole board with the marks ringed (and where each close-up is),
    then each close-up, labelled. `marks` and `avoid` are (refs, label);
    `zooms` are (x0, y0, x1, y1) in board mm."""
    ox, oy = _plot()["offset mm"]
    sw, sh = _plot()["size mm"]
    whole = (-ox, -oy, -ox + sw, -oy + sh)
    overview = _board_svg(whole, 170, marks, avoid, 0, f"{title}: where on the board")
    # The close-ups' outlines on the overview.
    frames = "".join(
        f'<rect x="{z[0]}" y="{z[1]}" width="{z[2] - z[0]}" height="{z[3] - z[1]}" '
        f'fill="none" stroke="#ffffff" stroke-width="0.8" stroke-dasharray="2 1.5"/>'
        for z in zooms
    )
    overview = overview.replace("</svg>", frames + "</svg>")
    close = "".join(
        _board_svg(z, 360, marks, avoid, min((z[2] - z[0]) / 22, 2.2), f"{title}: close-up")
        for z in zooms
    )
    return (
        f'<div style="display:flex;flex-wrap:wrap;align-items:flex-start">{overview}{close}</div>'
    )


POWER_ROW_MARKS = (("TP31", "5V"), ("TP33", "12V"), ("TPUSB", "USB = MEGA 5V"), ("TP34", "GND"))
POWER_LEDS = (("DP5", "BOARD 5V"), ("DP12", "12V"), ("DPUSB", "MEGA 5V"))
TONE_LEDS = tuple((f"DT{n}", f"TONE {n}") for n in range(1, 6))
NOT_HERE = (("TP32", "TP32: not this"), ("JP1", "JP1 = GND"))
POWER_CORNER = (198, 78, 230, 99)
MIC_ROW = (92, 314, 158, 328)
# Slot 1 only: the five slots are alike, and the row is too wide to read.
FIRST_SLOT = (74, 185, 100, 208)

BOARD_VIEWS = {
    "test teensy passes": lambda: board(
        "LEDs with only the Teensy's USB in", POWER_LEDS + TONE_LEDS, (POWER_CORNER,)
    ),
    "meter the bare backplane unpowered": lambda: board(
        "where to put the probes",
        POWER_ROW_MARKS,
        (POWER_CORNER, (122, 148, 150, 170)),
        NOT_HERE,
    ),
    "power the bare backplane": lambda: board(
        "J6 or J2, the power row and the pins that read 0 V",
        (("J6", "J6"), ("J2", "J2")) + POWER_ROW_MARKS + POWER_LEDS
        + tuple((f"TPL{n}", f"L{n}") for n in range(1, 6))
        + tuple((f"TPD{n}", f"M{n}") for n in range(1, 6)),
        (J6_CORNER, (234, 52, 256, 78), POWER_CORNER, FIRST_SLOT, MIC_ROW),
    ),
    "servo supply through J7": lambda: board(
        "J7 and the 12V pin", (("J7", "J7 SERVO BUS"), ("TP33", "12V"), ("DP12", "12V LED")),
        ((56, 116, 80, 132), POWER_CORNER),
    ),
    "refit the adapter": lambda: board("the computing slot", (("A1", "computing slot"),)),
    "power up the mounted rack": lambda: board(
        "LEDs, all on", POWER_LEDS + TONE_LEDS, (POWER_CORNER, FIRST_SLOT)
    ),
    "plug in female1": lambda: board("female1's connector", (("J5", "J5"),)),
    "plug in female2": lambda: board("female2's connector", (("J1", "J1"),)),
    "plug in female3": lambda: board("female3's connector", (("A-J3", "A-J3"),)),
    "mount and plug in male1": lambda: board("male1's connectors", (("A-J3", "A-J3"), ("B-J4", "B-J4"))),
    "mount and plug in male2": lambda: board("male2's connector", (("B-J4", "B-J4"),)),
    "mount the microphones": lambda: board(
        "M1-M5 and AGND",
        tuple((f"TPD{n}", f"M{n}") for n in range(1, 6)) + (("TPEG", "AGND"),),
        (MIC_ROW,),
    ),
    "fit the voice cards": lambda: board(
        "JV1-JV5", tuple((f"JV{n}", f"JV{n}") for n in range(1, 6)), ((76, 200, 232, 230),)
    ),
}


J6_CORNER = (206, 84, 244, 115)


def j6_holes():
    """J6 and the power row on the real plot, every J6 hole labelled with
    its net from the copper: the silkscreen says nothing there."""
    drawn = board(
        "J6, the screw terminal's holes",
        (("J6", "J6 (no marking)"), ("TP31", "5V"), ("TP34", "GND")),
        (J6_CORNER,),
    )
    labels = []
    for x, y, net in _plot()["parts"]["J6"]["holes"]:
        colour = "#ff5a4f" if net == "+5V" else "#ffffff"
        labels.append(
            f'<circle cx="{x}" cy="{y}" r="1.6" fill="none" stroke="{colour}" stroke-width="0.45"/>'
            f'<text x="{x}" y="{y + 3.2}" font-size="1.2" text-anchor="middle" fill="{colour}" '
            f'stroke="{PCB_GREEN}" stroke-width="0.3" paint-order="stroke" font-weight="bold">'
            f'{net}</text>'
        )
    head, tail = drawn.rsplit("</svg>", 1)
    return head + "".join(labels) + "</svg>" + tail


BOARD_VIEWS["solder the screw terminal at J6"] = j6_holes

# JV1 and its L1 pin, close: the five slots are alike, and the whole row
# is too wide to see a jumper on.
VOICE_SLOT_ONE = (74, 198, 98, 226)


def speaker_jumpers_on_board():
    """JV1-JV5 on the real plot with a jumper drawn on each one's pins 1
    and 3. The plot's box for a slot runs from pad centre to pad centre,
    and the copper puts pin 1 at its top left, pin 3 under it, pin 5 under
    that (`backplane.kicad_pcb`, no rotation), so the jumper is the box's
    left column, top two."""
    drawn = board(
        "a jumper on pins 1-3 of JV1-JV5",
        tuple((f"JV{n}", f"JV{n}") for n in range(1, 6))
        + tuple((f"TPL{n}", f"L{n}") for n in range(1, 6)),
        (VOICE_SLOT_ONE,),
    )
    overlay = []
    for n in range(1, 6):
        x0, y0, _, _ = _plot()["parts"][f"JV{n}"]["box"]
        overlay.append(
            f'<rect x="{x0 - 1.1}" y="{y0 - 1.1}" width="2.2" height="{2.54 + 2.2}" rx="0.5" '
            f'fill="{RING}" opacity=".85"/>'
            f'<line x1="{x0 - 0.9}" y1="{y0 + 5.08 - 0.9}" x2="{x0 + 0.9}" y2="{y0 + 5.08 + 0.9}" '
            f'stroke="#ff5a4f" stroke-width="0.35"/>'
            f'<line x1="{x0 - 0.9}" y1="{y0 + 5.08 + 0.9}" x2="{x0 + 0.9}" y2="{y0 + 5.08 - 0.9}" '
            f'stroke="#ff5a4f" stroke-width="0.35"/>'
        )
    head, tail = drawn.rsplit("</svg>", 1)
    return head + "".join(overlay) + "</svg>" + tail


BOARD_VIEWS["hear each speaker through a jumper"] = speaker_jumpers_on_board

# The two rows of photosensor loads, and J5 for the beep.
LOADS_CORNER = (128, 163, 196, 183)


def loads_on_board(take_off, avoid=()):
    """The loads on the real plot: `take_off` ringed yellow, `avoid` red,
    and on the close-up each ringed part tied to the name the silkscreen
    prints for it, with its sensor pad dotted."""
    from . import steps

    first = steps.PHOTOSENSOR_LOADS["female1"]
    connector = steps.FEMALE_CONNECTORS[0][1]
    marks = tuple((ref, "") for ref in take_off)
    if tuple(take_off) == (first,):
        marks += ((connector, connector),)
    drawn = board(
        "RP1 first" if tuple(take_off) == (first,) else "the other ten loads",
        marks,
        (LOADS_CORNER,),
        tuple((ref, "") for ref in avoid),
    )
    overlay = []
    for ref, colour, word in (
        [(r, RING, "off") for r in take_off] + [(r, "#ff5a4f", "not this") for r in avoid]
    ):
        part = _plot()["parts"][ref]
        lx, ly = part["label"]
        (sx, sy, _), (ax, ay, _) = sorted(part["holes"], key=lambda h: -h[1])
        # The printed name to the part it names.
        overlay.append(
            f'<line x1="{lx}" y1="{ly + 0.4}" x2="{(sx + ax) / 2}" y2="{ay - 0.6}" '
            f'stroke="{colour}" stroke-width="0.25" stroke-dasharray="0.6 0.4"/>'
            f'<circle cx="{sx}" cy="{sy}" r="0.45" fill="{colour}"/>'
        )
        # RP1 has nothing on its left; a red part's word goes on its right,
        # short enough to stop before the next column (9 mm on).
        if ref == first or word == "not this":
            x, anchor, text = (
                (sx - 1.6, "end", f"{ref}: {word}") if ref == first else (sx + 1.2, "start", "no")
            )
            overlay.append(
                f'<text x="{x}" y="{sy + 0.5}" font-size="1.3" text-anchor="{anchor}" '
                f'fill="{colour}" stroke="{PCB_GREEN}" stroke-width="0.3" paint-order="stroke" '
                f'font-weight="bold">{text}</text>'
            )
    head, tail = drawn.rsplit("</svg>", 1)
    return head + "".join(overlay) + "</svg>" + tail


BOARD_VIEWS["take off female1's photosensor load RP1"] = lambda: loads_on_board(("RP1",), ("RP2", "RP7"))
BOARD_VIEWS["take off the other photosensor loads RP2-RP11"] = lambda: loads_on_board(
    tuple(f"RP{n}" for n in range(2, 12))
)


# The NeoPixel series resistors, a column right of the computing slot, and
# their pull-downs standing beside them, which stay.
SERIES_CORNER = (190, 119, 220, 166)


def series_resistors_on_board():
    """RN1-RN7 on the real plot, ringed yellow with whose line each is and
    its connector-side pad dotted; RND1-RND7 ringed red: not these. J5 and
    J1, where the beeps start, ringed on the overview."""
    from . import steps

    resistors = tuple(steps.SERIES_RESISTORS)
    marks = tuple((ref, "") for ref in resistors) + tuple(
        (connector, connector) for _, connector in steps.FEMALE_CONNECTORS[:2]
    )
    drawn = board(
        "RN1-RN7: bridge these, not the RND beside them",
        marks,
        (SERIES_CORNER,),
        tuple((ref, "") for ref in steps.PULL_DOWNS),
    )

    def word(x, y, text, colour, anchor="end", size=1.3):
        return (
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{colour}" stroke="{PCB_GREEN}" stroke-width="0.3" paint-order="stroke" '
            f'font-weight="bold">{text}</text>'
        )

    overlay = []
    for ref, body in steps.SERIES_RESISTORS.items():
        part = _plot()["parts"][ref]
        (lx, ly, _), (rx, ry, _) = sorted(part["holes"])
        overlay.append(f'<circle cx="{rx}" cy="{ry}" r="0.4" fill="{RING}"/>')
        overlay.append(word(lx - 2, ly + 0.45, f"{ref} {body.replace(chr(39) + 's bar ring', ' bar')}", RING))
    x0, y0, x1, y1 = SERIES_CORNER
    overlay.append(word(x0 + 1, y1 - 4.8, "yellow: RN1-RN7, flat - bridge", RING, "start"))
    overlay.append(word(x0 + 1, y1 - 3.0, "dot: right pad, the connector's side", RING, "start"))
    overlay.append(word(x0 + 1, y1 - 1.2, "red: RND1-RND7, standing - keep", "#ff5a4f", "start"))
    # Only the close-up gets the words: the overview is the first <svg>.
    head, tail = drawn.rsplit("</svg>", 1)
    return head + "".join(overlay) + "</svg>" + tail


BOARD_VIEWS["bridge the NeoPixel series resistors RN1-RN7"] = series_resistors_on_board


def picture(key):
    """The drawings for a step - the schematic one, then the real board -
    or "" for a step with none. Never raises: it is drawn inside a render,
    and a missing plot only costs its half."""
    drawn = []
    for table in (PICTURES, BOARD_VIEWS):
        make = table.get(key)
        if make is None:
            continue
        try:
            drawn.append(make())
        except Exception:  # noqa: BLE001 - a picture must not stop the installation
            pass
    return "".join(drawn)
