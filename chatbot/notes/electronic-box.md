# Wiring of the electronic box

Taken from the board file `CAD/KiCad/electronic box/electronic box.kicad_pcb`. This is the board the current software uses (Arduino Mega and U2D2). It is not the TJ Brain board.

## D-sub connectors (DA-15) of the electronic box

The four connectors go to different units and are not interchangeable, except J5 and J1, which are wired alike.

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

The metal shells are connected to GND. "spare" pins only go to a pin header (Extra1, Extra2, center/extra1). Connector J7 (JST EH, 3 pins) is the motor bus: 1 GND, 2 +12V, 3 motor data.

## Arduino Mega pins and volume potentiometer of each unit

female1:
- female1 neopixel strip: Arduino pin D6
- female1 speaker: Arduino pin D11
- female1 microphone: Arduino pin A0
- female1 photosensor: Arduino pin A5
- female1 speaker volume: potentiometer RV5 on the board

female2:
- female2 neopixel strip: Arduino pin D7
- female2 speaker: Arduino pin D12
- female2 microphone: Arduino pin A1
- female2 photosensor: Arduino pin A6
- female2 speaker volume: potentiometer RV3 on the board

female3:
- female3 neopixel strip: Arduino pin D8
- female3 speaker: Arduino pin D13
- female3 microphone: Arduino pin A2
- female3 photosensor: Arduino pin A7
- female3 speaker volume: potentiometer RV4 on the board

male1:
- male1 neopixel strip: Arduino pin D9
- male1 up ring neopixel: Arduino pin D5
- male1 speaker: Arduino pin D22
- male1 microphone: Arduino pin A3
- male1 photosensor A: Arduino pin A8
- male1 photosensor B: Arduino pin A9
- male1 photosensor C: Arduino pin A10
- male1 photosensor D: Arduino pin A11
- male1 speaker volume: potentiometer RV1 on the board

male2:
- male2 neopixel strip: Arduino pin D10
- male2 up ring neopixel: Arduino pin D4
- male2 speaker: Arduino pin D23
- male2 microphone: Arduino pin A4
- male2 photosensor A: Arduino pin A12
- male2 photosensor B: Arduino pin A13
- male2 photosensor C: Arduino pin A14
- male2 photosensor D: Arduino pin A15
- male2 speaker volume: potentiometer RV2 on the board

The Arduino pin of a speaker carries the audio signal to an amplifier on the board. The two speaker wires (speaker+ and speaker-) go from this amplifier to the D-sub connector. The up ring is the ring above a male, called "bar neopixel" on the board. The microphones and the male photosensors are wired, but the current Arduino sketch does not read them.
