# Adjustable Thomas voice card · A1

[Wiring drawing](voice-adjustable.pdf) · [KiCad schematic](voice-adjustable.kicad_sch) · [Parts per card](bom.csv)

Use the existing [R3 PCB](../voice-thomas.kicad_pcb). One panel-mounted
dual linear potentiometer per card varies both RC resistances from roughly
1 to 3.2 kΩ. Clockwise reduces both resistances, raising the filter corner
and passing more harmonics. The processor still sets the note. For larger
changes of range, change both capacitors together.

The schematic describes the assembled card and harness. Keep the original
PCB project for fabrication. No track cuts or new holes in the PCB are needed.

## Purchasing

[Conrad Germany 1663891](https://www.conrad.de/de/p/omeg-9903-9903-dreh-potentiometer-stereo-0-4-w-2-2-k-1-st-1663891.html)
lists OMEG 9903, stereo linear 2 × 2.2 kΩ, M10 bush and 6 mm smooth shaft
50 mm long. Its cached listing checked 18 December 2026 showed 21 pieces
at €5.49 each (€27.45 for five before shipping). Confirm stock and panel
clearance before ordering. Use a knob with a set screw if needed.

## Wiring

Power down and unplug the card. Leave the two original resistor positions
empty or remove the existing R1 and R2. Keep R3, the socket, test points
and mounting hardware. Fit each 1 kΩ resistor **in series** in the outgoing
lead close to the PCB. Insulate the joints and strain-relieve both short
wire pairs. Mount the pot on a bracket beside the slots with clearance
for card removal. Keep leads away from motor and PWM wiring.

| R3 board pad, component side | Connection | Schematic terminal |
|---|---|---|
| R1 left, pad 1 (tone) | via 1 kΩ to A clockwise end | 3 |
| R1 right, pad 2 (stage 1) | A wiper bridged to A counterclockwise end | 2 + 1 |
| R2 left, pad 1 (stage 1) | via 1 kΩ to B clockwise end | 6 |
| R2 right, pad 2 (filter out) | B wiper bridged to B counterclockwise end | 5 + 4 |

These are drawing numbers. Before bridging, identify each isolated triplet
with a meter. The ends have constant resistance. At full clockwise rotation
viewed from the shaft, the wiper reads near zero to the clockwise end.
Bridge each wiper to its own opposite end so a lost wiper contact leaves
the whole track in circuit. R1 pad 2 and R2 pad 1 already join on the board.
Neither track goes to ground.

## Restore the original settings

Measure across each pair of resistor pads on the disconnected card after
the capacitors settle. The total includes the series resistor. Start at
the indicated fraction of travel from fully counterclockwise, then adjust
by meter. Mark the knob after checking both stages.

| Voice | Tone | C1 and C2 each | Total per stage | Clockwise travel |
|---|---:|---:|---:|---:|
| female1 | 1012 Hz | 150 nF | 1.2 kΩ | 91% |
| female2 | 2531 Hz | 47 nF | 1.8 kΩ | 64% |
| female3 | 6329 Hz | 10 nF | 2.2 kΩ | 45% |
| male1 | 162 Hz | 470 nF | 2.2 kΩ | 45% |
| male2 | 405 Hz | 220 nF | 2.0 kΩ | 55% |

For any [other population](../variants.csv), keep its capacitor pair.
Nominal clockwise travel is (3200 − target ohms) / 2200. The shaft links
the tracks mechanically. Resistance matching and endpoint accuracy depend
on the sample. Measure both tracks through the sweep before fitting all five.

KiCad 9 ERC passed and the exported nets were checked against the R3 pad
assignments. Physical fit, tracking, noise and audio output remain untested.
Bench-test one card first. With the original tone and load, compare TP4
relative to TP5 against a fixed card at the marked setting. Sweep slowly
at low playback volume and check for level jumps, dropouts and hum.
