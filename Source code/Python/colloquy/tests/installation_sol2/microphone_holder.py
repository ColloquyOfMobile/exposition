# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/installation_sol2/microphone_holder.py

"""The microphone holder (Rev C flex), drawn from its own KiCad board, with
the two gain/attack-release shunts where they go.

Why from the `.kicad_pcb` and not drawn by hand like the other pictures:
the holder is small and busy (three module sockets, the cable header,
two selectors side by side), and what the person holding it needs is
*which* three pins are which, as they sit on the board. So every pad,
the outline and the silkscreen's own words (`JP1 GAIN`, `50/60/40`,
`JP2 A/R`, `500/4K/2K`, ...) are read from the copper and placed where
they really are. Only the shunts and the callouts are added.

The settings are the holder README's table (`CAD/KiCad/proposed-solutions/
shields/microphone-flex/README.md`, "Removable selectors"): pad 1 is GND
(the square pad), pad 3 filtered VDD, pad 2 GAIN on JP1 and A/R on JP2.
A shunt on 1-2 or 2-3 or none, read left to right as the board prints it:

    JP1  1-2: 50 dB   open: 60 dB    2-3: 40 dB   (printed 50/60/40)
    JP2  1-2: 1:500   open: 1:4000   2-3: 1:2000  (printed 500/4K/2K)

Stdlib only, parsed once and cached. Anything that goes wrong raises:
`pictures.picture` swallows it, so a missing board costs its picture.
"""
import math
import re
from functools import lru_cache
from pathlib import Path

# colloquy/tests/installation_sol2/ -> ... -> the repo root.
REPO = Path(__file__).resolve().parents[5]
PCB = REPO / "CAD/KiCad/proposed-solutions/shields/microphone-flex/microphone-flex.kicad_pcb"

# Where each header's shunt goes, and what it gives: the README's
# "Initial assembly", which `mount the microphones` asks for.
SETTINGS = {
    "JP1": dict(pins=(2, 3), says="40 dB gain", choices="1-2: 50 dB, open: 60 dB, 2-3: 40 dB"),
    "JP2": dict(pins=(1, 2), says="1:500 attack/release", choices="1-2: 1:500, open: 1:4000, 2-3: 1:2000"),
}

# What the other parts are, for the callouts.
NAMES = {
    "J1": "J1 cable: GND / +5V / OUT",
    "M1": "M1 module up",
    "J2": "J2 module left",
    "J3": "J3 module right",
}

INK = "#202a2a"
PAPER = "#f5f5ee"
MUTED = "#566561"
PCB_GREEN = "#1d3b2f"
COPPER = "#c8a24a"
SHUNT = "#1b1b1b"
RING = "#ffd23f"


# --- reading the board ------------------------------------------------------

_TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def _parse(text):
    """KiCad's S-expressions as nested lists of strings."""
    stack = [[]]
    for token in _TOKEN.findall(text):
        if token == "(":
            stack.append([])
        elif token == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(token[1:-1] if token.startswith('"') else token)
    return stack[0][0]


def _children(node, name):
    return [child for child in node if isinstance(child, list) and child and child[0] == name]


def _first(node, name):
    found = _children(node, name)
    return found[0] if found else None


def _xy(node):
    return float(node[1]), float(node[2])


def _rotate(x, y, degrees):
    """KiCad's rotation, y pointing down: a positive angle turns the part
    counter-clockwise as seen on screen."""
    a = math.radians(degrees)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


@lru_cache(maxsize=None)
def board():
    """{"parts": {ref: {"at", "pads": [(number, x, y, w, h, shape)]}},
    "edges": [("line", start, end) | ("arc", start, mid, end)],
    "texts": [(words, x, y, size)]}, every figure in board mm."""
    tree = _parse(PCB.read_text(encoding="utf-8"))
    parts = {}
    for footprint in _children(tree, "footprint"):
        reference = next(
            (p[2] for p in _children(footprint, "property") if p[1] == "Reference"), None
        )
        at = _first(footprint, "at")
        fx, fy = _xy(at)
        rotation = float(at[3]) if len(at) > 3 else 0.0
        pads = []
        for pad in _children(footprint, "pad"):
            pad_at = _first(pad, "at")
            px, py = _xy(pad_at)
            pad_rotation = float(pad_at[3]) if len(pad_at) > 3 else rotation
            dx, dy = _rotate(px, py, rotation)
            w, h = _xy(_first(pad, "size"))
            # A pad's own angle includes its footprint's: quarter turns swap
            # its width and height on screen.
            if round(pad_rotation / 90) % 2:
                w, h = h, w
            # An unplated hole (the frame slots) is drawn as a hole.
            shape = "hole" if pad[2] == "np_thru_hole" else pad[3]
            pads.append((pad[1], fx + dx, fy + dy, w, h, shape))
        parts[reference] = {"at": (fx, fy), "pads": pads}
    edges = []
    for kind in ("gr_line", "gr_arc"):
        for item in _children(tree, kind):
            layer = _first(item, "layer")
            if layer is None or layer[1] != "Edge.Cuts":
                continue
            start = _xy(_first(item, "start"))
            end = _xy(_first(item, "end"))
            if kind == "gr_line":
                edges.append(("line", start, end))
            else:
                edges.append(("arc", start, _xy(_first(item, "mid")), end))
    texts = []
    for item in _children(tree, "gr_text"):
        layer = _first(item, "layer")
        if layer is None or layer[1] != "F.SilkS":
            continue
        x, y = _xy(_first(item, "at"))
        size = _first(_first(_first(item, "effects"), "font"), "size")
        texts.append((item[1], x, y, float(size[1]) if size else 1.0))
    return {"parts": parts, "edges": edges, "texts": texts}


def pad(ref, number):
    """(x, y) of one pad, board mm."""
    for name, x, y, *_ in board()["parts"][ref]["pads"]:
        if name == str(number):
            return x, y
    raise KeyError((ref, number))


def _arc_path(start, mid, end):
    """An SVG arc through three points."""
    (ax, ay), (bx, by), (cx, cy) = start, mid, end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        return f"M{ax},{ay} L{cx},{cy}"
    ux = ((ax**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
    uy = ((ax**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax - cx) + (cx**2 + cy**2) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    # Which way round: the side of start-end that mid is on.
    cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    sweep = 1 if cross > 0 else 0
    # Large when mid is on the far side of the chord from the centre.
    side_mid = (cx - ax) * (by - ay) - (cy - ay) * (bx - ax)
    side_centre = (cx - ax) * (uy - ay) - (cy - ay) * (ux - ax)
    large = 1 if side_mid * side_centre > 0 else 0
    return f"M{ax:.3f},{ay:.3f} A{r:.3f},{r:.3f} 0 {large} {sweep} {cx:.3f},{cy:.3f}"


# --- the drawing ------------------------------------------------------------

def _outline():
    """The Edge.Cuts segments chained end to start into one closed path,
    so it can be filled. KiCad keeps them in no particular order."""
    left = list(board()["edges"])
    edge = left.pop(0)
    path = [f"M{edge[1][0]:.3f},{edge[1][1]:.3f}"]

    def draw(edge):
        if edge[0] == "line":
            return f"L{edge[2][0]:.3f},{edge[2][1]:.3f}"
        return _arc_path(*edge[1:]).split(" ", 1)[1]

    def reverse(edge):
        return (edge[0], edge[-1], *edge[2:-1][::-1], edge[1]) if edge[0] == "line" else (
            "arc", edge[3], edge[2], edge[1])

    path.append(draw(edge))
    end = edge[-1]
    while left:
        nearest = min(
            range(len(left)),
            key=lambda i: min(math.dist(end, left[i][1]), math.dist(end, left[i][-1])),
        )
        edge = left.pop(nearest)
        if math.dist(end, edge[-1]) < math.dist(end, edge[1]):
            edge = reverse(edge)
        path.append(draw(edge))
        end = edge[-1]
    return " ".join(path) + " Z"


def _bounds():
    xs, ys = [], []
    for edge in board()["edges"]:
        for point in edge[1:]:
            xs.append(point[0])
            ys.append(point[1])
    for part in board()["parts"].values():
        for _, x, y, w, h, _ in part["pads"]:
            xs += [x - w / 2, x + w / 2]
            ys += [y - h / 2, y + h / 2]
    return min(xs), min(ys), max(xs), max(ys)


def picture(settings=SETTINGS):
    """The holder seen from its component side (the module side), with a
    shunt drawn on each selector where `settings` puts it."""
    x0, y0, x1, y1 = _bounds()
    margin_left, margin_right, margin_y = 28.0, 28.0, 6.0
    view = (x0 - margin_left, y0 - margin_y, (x1 - x0) + margin_left + margin_right,
            (y1 - y0) + 2 * margin_y + 6)
    parts = []
    # The board.
    parts.append(
        f'<path d="{_outline()}" fill="{PCB_GREEN}" stroke="{INK}" stroke-width="0.25"/>'
    )
    for ref, part in board()["parts"].items():
        for name, x, y, w, h, shape in part["pads"]:
            if shape == "hole":
                parts.append(
                    f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" '
                    f'rx="{min(w, h) / 2:.3f}" fill="{PAPER}" stroke="{INK}" stroke-width="0.2"/>'
                )
            elif shape == "circle":
                parts.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{w / 2:.3f}" fill="{COPPER}"/>')
            else:
                radius = min(w, h) * (0.25 if shape == "roundrect" else 0.5 if shape == "oval" else 0)
                parts.append(
                    f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" '
                    f'rx="{radius:.3f}" fill="{COPPER}"/>'
                )
    for words, x, y, size in board()["texts"]:
        parts.append(
            f'<text x="{x}" y="{y + size * 0.6}" font-size="{size * 1.6:.2f}" fill="#ffffff" '
            f'text-anchor="middle" font-family="monospace">{words}</text>'
        )
    # The shunts, and their callouts in the margins.
    for ref, setting in settings.items():
        first, last = (pad(ref, n) for n in setting["pins"])
        left = min(first[0], last[0]) - 1.35
        top = min(first[1], last[1]) - 1.35
        width = abs(first[0] - last[0]) + 2.7
        height = abs(first[1] - last[1]) + 2.7
        parts.append(
            f'<rect x="{left:.3f}" y="{top:.3f}" width="{width:.3f}" height="{height:.3f}" rx="0.6" '
            f'fill="{SHUNT}" stroke="{RING}" stroke-width="0.45"/>'
        )
        for number in (1, 2, 3):
            px, py = pad(ref, number)
            on_left = px < (x0 + x1) / 2
            dx = -1.9 if on_left else 1.9
            parts.append(
                f'<text x="{px + dx:.3f}" y="{py + 0.6:.3f}" font-size="1.7" fill="{RING}" '
                f'text-anchor="{"end" if on_left else "start"}" font-weight="bold">{number}</text>'
            )
        px, py = pad(ref, 2)
        on_left = px < (x0 + x1) / 2
        tx = x0 - margin_left + 1 if on_left else x1 + margin_right - 1
        anchor = "start" if on_left else "end"
        parts.append(
            f'<line x1="{px + (-3.2 if on_left else 3.2):.3f}" y1="{py:.3f}" '
            f'x2="{tx + (20 if on_left else -20):.3f}" y2="{py:.3f}" stroke="{RING}" stroke-width="0.35"/>'
        )
        lines = (
            (f"{ref}: shunt on {setting['pins'][0]}-{setting['pins'][1]}", 2.3, INK, "bold"),
            (setting["says"], 2.0, INK, "normal"),
            (setting["choices"].split(", ")[0], 1.6, MUTED, "normal"),
            (", ".join(setting["choices"].split(", ")[1:]), 1.6, MUTED, "normal"),
        )
        for row, (words, size, fill, weight) in enumerate(lines):
            parts.append(
                f'<text x="{tx:.3f}" y="{py - 3.2 + row * 2.6:.3f}" font-size="{size}" fill="{fill}" '
                f'text-anchor="{anchor}" font-weight="{weight}">{words}</text>'
            )
    for ref, words in NAMES.items():
        part = board()["parts"].get(ref)
        if part is None:
            continue
        xs = [p[1] for p in part["pads"]]
        ys = [p[2] for p in part["pads"]]
        cx, cy = sum(xs) / len(xs), max(ys) + 2.6
        parts.append(
            f'<text x="{cx:.3f}" y="{cy:.3f}" font-size="1.6" fill="#ffffff" text-anchor="middle" '
            f'stroke="{PCB_GREEN}" stroke-width="0.5" paint-order="stroke">{words}</text>'
        )
    parts.append(
        f'<text x="{(x0 + x1) / 2:.3f}" y="{y1 + margin_y + 3:.3f}" font-size="2" fill="{MUTED}" '
        f'text-anchor="middle">seen from the module side · square pad = pad 1 = GND · power off to move a shunt</text>'
    )
    title = "microphone holder: where the shunts go"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view[0]:.2f} {view[1]:.2f} {view[2]:.2f} {view[3]:.2f}" '
        f'width="640" role="img" aria-label="{title}" '
        f'style="max-width:100%;height:auto;font-family:Arial,sans-serif;background:{PAPER};border-radius:8px">'
        f"<title>{title}</title>{''.join(parts)}</svg>"
    )
