"""Check the R4 installation in plan view with KiCad 9 Python."""
from math import dist
from pathlib import Path

import pcbnew as pcb

HERE = Path(__file__).resolve().parent
card = pcb.LoadBoard(str(HERE / "voice-r4.kicad_pcb"))
base = pcb.LoadBoard(str(HERE.parents[1] / "backplane/backplane.kicad_pcb"))


def position(board, ref):
    return pcb.ToMM(board.FindFootprintByReference(ref).GetPosition())


def contacts(board, ref):
    return {pad.GetNumber(): pcb.ToMM(pad.GetPosition())
            for pad in board.FindFootprintByReference(ref).Pads()}


def shifted(point, offset):
    return tuple(a + b for a, b in zip(point, offset))


edges = [d for d in card.GetDrawings() if d.GetLayer() == pcb.Edge_Cuts]
corners = {pcb.ToMM(point) for d in edges for point in (d.GetStart(), d.GetEnd())}
assert corners == {(50, 50), (80, 50), (80, 92), (50, 92)}
socket = contacts(card, "JV1")
rv = contacts(card, "RV1")
# Alps drawing 8, viewed from the mounting side. Axis through both anchors.
axis = (rv["2"][0], rv["2"][1] - 10)
for i in range(6):
    assert dist(rv[str(i + 1)], shifted(axis, (2.5 * (i % 3 - 1), 10 - 2.5 * (i // 3)))) < 0.001
anchors = sorted(pcb.ToMM(pad.GetPosition()) for pad in
                 card.FindFootprintByReference("RV1").Pads() if pad.GetNumber() == "MP")
assert anchors == [shifted(axis, (-4.75, 0)), shifted(axis, (4.75, 0))]
centres = []
for slot in range(1, 6):
    header = contacts(base, f"JV{slot}")
    delta = tuple(a - b for a, b in zip(header["1"], socket["1"]))
    for pin in "12345":
        assert dist(header[pin], shifted(socket[pin], delta)) < 0.001
    assert shifted(position(card, "H1"), delta) == position(base, f"HV{slot}")
    x, y = shifted((50, 50), delta)
    for fp in base.GetFootprints():
        if fp.GetReference() in (f"JV{slot}", f"HV{slot}"):
            continue
        box = fp.GetBoundingBox(False, False)
        left, top = pcb.ToMM(box.GetOrigin())
        w, h = pcb.ToMM(box.GetSize())
        assert left >= x + 30 or left + w <= x or top >= y + 42 or top + h <= y, fp.GetReference()
    centre = shifted(axis, delta)
    assert 5 < centre[0] - x < 25 and 5 < centre[1] - y < 37
    centres.append(centre)
    print(f"JV{slot}  origin {x:g}, {y:g}  shaft {centre} mm")
for a, b in zip(centres, centres[1:]):
    assert a[1] == b[1] and b[0] - a[0] == 32
print("Board gap 2 mm. With 10 mm knobs, rim gap 22 mm.")
