# Voice R4 · one top control per card

[PCB](voice-r4.kicad_pcb) · [Schematic PDF](voice-r4.pdf) · [Parts](bom.csv) · [Prototype Gerbers and drills](voice-r4-gerbers.zip)

![Five R4 cards viewed from above](five-cards.png)

The same 30 × 42 mm board fits JV1 through JV5. The shaft points up,
15 mm from the left edge and 7.8 mm from the top. Its six contacts and
two mechanical tabs solder directly into the board. No panel or wiring
harness is required. The R3 OMEG part has a different footprint.

## Fit and sourcing

Use **Alps Alpine RK09L1240019**, vertical dual 10 kΩ linear with centre
detent and a 20 mm shaft. See [Alps drawing 8, page 4](https://tech.alpsalpine.com/cms.media/product_catalog_rv_01_rk09l_en_b8437bd47d.pdf).
Farnell and Conrad stock for this exact suffix could not be verified.
[DigiKey Germany](https://www.digikey.de/en/products/detail/alps-alpine/RK09L1240019/21721607)
showed 750 at €3.24 each excluding VAT in a cached listing checked
18 December 2026. Confirm current stock before ordering.

Fit slim knobs up to 10 mm diameter, including skirts. The 32 mm shaft
pitch leaves 22 mm between rims. Allow 30 mm above the card for the bare
shaft (10 mm body plus 20 mm shaft), plus any knob overhang and hand access.
Check the lid separately. Route test leads away from the row of shafts.
The illustration shows the controls centred for comparison.

## Build and adjust

Order the R4 ZIP as a bare two-layer 1.6 mm board. Check that the preview
includes two plated 1.1 × 1.8 mm slots and the unplated M3 hole. Fit the
axial resistors first. Seat RV1 flat before soldering both tabs and all
six pins. Fit the capacitor pair and two test pins on top. Fit JV1
underneath with cavity 6 blocked. Match the M3 spacer to the actual seated
connector and secure the board before turning the knob.

Each track is wired as a variable resistor with the wiper tied to the
counterclockwise end. R4 and R5 shunt the tracks separately. The resistance
of each stage in ohms is `1000 + 3000 × r / (3000 + r)`, where r falls
from 10 kΩ to zero clockwise. This gives 1–3.31 kΩ nominal. Turning clockwise
raises the filter corner. Pitch still comes from the processor.

| Slot | Body | C1 and C2 each | Original stage resistance | Turn back from full clockwise |
|---|---|---:|---:|---:|
| JV1 | female1 | 150 nF | 1.2 kΩ | 2.1% |
| JV2 | female2 | 47 nF | 1.8 kΩ | 10.9% |
| JV3 | female3 | 10 nF | 2.2 kΩ | 20% |
| JV4 | male1 | 470 nF | 2.2 kΩ | 20% |
| JV5 | male2 | 220 nF | 2.0 kΩ | 15% |

These are nominal fractions of electrical travel. Adjustment is most
sensitive near full clockwise, particularly for JV1. With the card unplugged,
measure TP1 to C1 pad 2 and C1 pad 2 to TP4 after the capacitors settle.
Check both readings at each setting. A common shaft does not guarantee
matched tracks. Compare the output at TP4 relative to TP5 with the original
card under load before marking a knob.

## Verification

KiCad 9.0.7 ERC and DRC with schematic parity passed. The drill export
contains both routed anchor slots. Run `check_fit.py` with KiCad Python
to check the outline, RV1 pattern, five connector and screw alignments,
underlying backplane footprint bounds and knob spacing from the PCB files.
The check is in plan view. The existing Blender scenes and production
packages still describe R3.

Prototype one board before ordering a batch. Verify tab fit, underside
lead clearance, shaft height, hand access with all five positions occupied,
gang tracking and the loaded audio response on hardware.
