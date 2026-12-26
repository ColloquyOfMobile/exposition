# Mechanical parts: what the project files contain

The mechanical drawings are five flat outlines, drawn in FreeCAD and exported as DXF for cutting, in `CAD/Freecad`. Outer dimensions, read from the DXF files (assumed to be in millimetres):

| Part (plaque, platine) | File | Width x height | Holes and notches |
|---|---|---|---|
| Center | `center edge cut.dxf` | 105 x 135.5 | none drawn |
| Electronic box | `electronic box edge cut.dxf` | 210 x 297 | none drawn |
| Female base | `female base edge cut.dxf` | 50 x 80 | none drawn |
| Female static part | `female static edge cut.dxf` | 50 x 110 | none drawn |
| Male static part | `male static edge cut.dxf` | 50 x 90 | hole of radius 4 centred at (25, 60); slot 8 wide from the bottom edge, rounded end centred at (25, 10) |

The corners have a radius of 5.

Besides these there is a bracket for the microphones, in `CAD/microphone-bracket`. A model of the whole piece by T. J. McLeish (Rhino) is kept only on the computers it was given to, because it is too big for git.

Gearing: the females, the males and the bar turn three times slower than their motor. The mirrors turn with their motor.

Not in the project files: materials and thickness, weights, assembly or hanging instructions, screws, bearings, which gears are used, and history of repairs.
