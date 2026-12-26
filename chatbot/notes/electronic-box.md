# Wiring: the connectors and the Arduino pins

Taken from the board files `CAD/KiCad/old-reference/electronic box/electronic box.kicad_pcb` (the old electronic box) and `CAD/KiCad/proposed-solutions/shields/backplane/backplane.kicad_pcb` (the shields backplane that replaces it), and from the Arduino sketch. This is not the TJ Brain board.

## D-sub connectors (DA-15) of the electronic box

The four connectors go to different units and are not interchangeable, except J5 and J1, which are wired alike.

The shields backplane has the same four connectors with the same pin numbers, but two kinds of pins carry something else:

- **Speaker pins** (J5 4 and 12, J1 4 and 12, A-J3 5 and 12, B-J4 2, 6, 9 and 14). On the old box they carry the amplified sound: "speaker+" and "speaker-". On the backplane they carry a weak signal for an amplifier placed in the body: "speaker+" becomes "line out" and "speaker-" becomes "audio return". A loudspeaker cannot be connected to them directly there.
- **State LED pins** (B-J4 1 and 13) are spare signals ("aux") on the backplane.

The lists below give the names of the old box.

### J5, for female1

- J5 pin 1: spare (Extra2 pin 6)
- J5 pin 2: spare (Extra2 pin 4)
- J5 pin 3: spare (Extra2 pin 2)
- J5 pin 4: female1 speaker-
- J5 pin 5: female1 photosensor
- J5 pin 6: female1 microphone
- J5 pin 7: +12V
- J5 pin 8: GND
- J5 pin 9: spare (Extra2 pin 5)
- J5 pin 10: spare (Extra2 pin 3)
- J5 pin 11: spare (Extra2 pin 1)
- J5 pin 12: female1 speaker+
- J5 pin 13: female1 neopixel
- J5 pin 14: motor data
- J5 pin 15: +5V

### J1, for female2

- J1 pin 1: spare (Extra1 pin 6)
- J1 pin 2: spare (Extra1 pin 4)
- J1 pin 3: spare (Extra1 pin 2)
- J1 pin 4: female2 speaker-
- J1 pin 5: female2 photosensor
- J1 pin 6: female2 microphone
- J1 pin 7: +12V
- J1 pin 8: GND
- J1 pin 9: spare (Extra1 pin 5)
- J1 pin 10: spare (Extra1 pin 3)
- J1 pin 11: spare (Extra1 pin 1)
- J1 pin 12: female2 speaker+
- J1 pin 13: female2 neopixel
- J1 pin 14: motor data
- J1 pin 15: +5V

### A-J3, for female3 and male1

- A-J3 pin 1: GND
- A-J3 pin 2: +12V
- A-J3 pin 3: female3 microphone
- A-J3 pin 4: female3 photosensor
- A-J3 pin 5: female3 speaker-
- A-J3 pin 6: male1 neopixel
- A-J3 pin 7: male1 photosensor B
- A-J3 pin 8: male1 photosensor D
- A-J3 pin 9: +5V
- A-J3 pin 10: motor data
- A-J3 pin 11: female3 neopixel
- A-J3 pin 12: female3 speaker+
- A-J3 pin 13: male1 microphone
- A-J3 pin 14: male1 photosensor A
- A-J3 pin 15: male1 photosensor C

### B-J4, for male2 and male1

- B-J4 pin 1: male1 state LED
- B-J4 pin 2: male1 speaker-
- B-J4 pin 3: male2 neopixel
- B-J4 pin 4: male2 photosensor B
- B-J4 pin 5: male2 photosensor D
- B-J4 pin 6: male2 speaker+
- B-J4 pin 7: spare (center/extra1 pin 1)
- B-J4 pin 8: male2 bar neopixel
- B-J4 pin 9: male1 speaker+
- B-J4 pin 10: male2 microphone
- B-J4 pin 11: male2 photosensor A
- B-J4 pin 12: male2 photosensor C
- B-J4 pin 13: male2 state LED
- B-J4 pin 14: male2 speaker-
- B-J4 pin 15: male1 bar neopixel

### Shells, spare pins and motor bus

The metal shells are connected to GND on both boards. "spare" pins only go to a pin header (Extra1, Extra2, center/extra1). Connector J7 (JST EH, 3 pins) is the motor bus: 1 GND, 2 +12V, 3 motor data.

## Arduino Mega pins of each unit

These are the pins used by the current sketch, `Source code/Arduino/colloquy_of_mobiles/colloquy_of_mobiles.ino` (firmware 4). The shields backplane is made for them. The old electronic box was drawn for other pins, and only fits this sketch after the cuts and jumpers of `Source code/Python/colloquy/hardware/electronics/DIRTY_REWORK.md`. The pins it was drawn for are in `Source code/Python/colloquy/hardware/electronics/AS_BUILT.md`.

female1:
- female1 neopixel strip: Arduino pin D14
- female1 voice: Arduino pin D6, 1000 Hz
- female1 microphone, through its analyser module: Arduino pin A0
- female1 photosensor: Arduino pin A5

female2:
- female2 neopixel strip: Arduino pin D7
- female2 voice: Arduino pin D46, 2500 Hz
- female2 microphone, through its analyser module: Arduino pin A1
- female2 photosensor: Arduino pin A6

female3:
- female3 neopixel strip: Arduino pin D8
- female3 voice: Arduino pin D10, 6250 Hz
- female3 microphone, through its analyser module: Arduino pin A2
- female3 photosensor: Arduino pin A7

male1:
- male1 neopixel strip: Arduino pin D9
- male1 up ring neopixel: Arduino pin D17
- male1 voice: Arduino pin D11, 160 Hz
- male1 microphone, through its analyser module: Arduino pin A3
- male1 photosensors A, B, C, D: Arduino pins A8, A9, A10, A11

male2:
- male2 neopixel strip: Arduino pin D15
- male2 up ring neopixel: Arduino pin D16
- male2 voice: Arduino pin D5, 400 Hz
- male2 microphone, through its analyser module: Arduino pin A4
- male2 photosensors A, B, C, D: Arduino pins A12, A13, A14, A15

All the analyser modules share the strobe on pin D4 and the reset on pin D3.

The up ring is the ring above a male, called "bar neopixel" on the boards. The boards and the sketch do not agree on which up ring belongs to which male: the sketch drives male1's on the wire named "male2/bar neopixel", and male2's on "male1/bar neopixel". If the up rings light on the wrong male, that is the reason.
