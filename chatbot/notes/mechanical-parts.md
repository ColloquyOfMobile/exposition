# Mechanical parts: what the project files contain

The only mechanical drawings are five flat outlines, drawn in FreeCAD and exported as DXF for cutting, in `CAD/Freecad`. Outer dimensions, read from the DXF files (assumed to be in millimetres):

| Part (plaque, platine) | File | Width x height | Holes and notches |
|---|---|---|---|
| Center | `center edge cut.dxf` | 105 x 135.5 | none drawn |
| Electronic box | `electronic box edge cut.dxf` | 210 x 297 | none drawn |
| Female base | `female base edge cut.dxf` | 50 x 80 | none drawn |
| Female static part | `female static edge cut.dxf` | 50 x 110 | none drawn |
| Male static part | `male static edge cut.dxf` | 50 x 90 | hole of radius 4 centred at (25, 60); slot 8 wide from the bottom edge, rounded end centred at (25, 10) |

The corners have a radius of 5.

Not in the project files: materials and thickness, weights, assembly or hanging instructions, screws, bearings, gears, spare parts list, and history of repairs.
