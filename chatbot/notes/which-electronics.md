# Which electronics work with which software

| Electronics | Can it run the show? |
|---|---|
| Shields backplane with an Arduino Mega | yes, this is what it was designed for: the current sketch (firmware 4) runs on it unchanged |
| Shields backplane with the Teensy 4.1 adapter ("solution 2") | only the motors. Lights, photosensors and sound need a Teensy program ("firmware 5") that is not written yet |
| The old electronic box | only after the cuts and jumpers of `Source code/Python/colloquy/hardware/electronics/DIRTY_REWORK.md`: the current sketch uses other pins than the ones the board was drawn for |
| TJ Brain and TJ Backplane | **no**: only a test sketch exists (`Source code/Teensy/tj_brain_test`) |

The motors always go through the U2D2, except on the TJ Brain, where the Teensy of each unit drives them.

What is fitted in the rack is recorded on the control page, in `hardware > main pcb > configuration`. Solution 2 is being installed step by step: `tests > manual tests > installation PCB solution 2` on the control page shows how far it is.

## Board files

- Shields backplane, Teensy adapter, voice cards, analyser carrier, microphone holder: `CAD/KiCad/proposed-solutions/shields`. Explained in `Source code/Python/colloquy/hardware/electronics/SHIELDS.md`.
- New boards in the bodies: `CAD/KiCad/proposed-solutions/female base v2` and `CAD/KiCad/proposed-solutions/male static v2`.
- Old electronic box: `CAD/KiCad/old-reference/electronic box`. Explained in `Source code/Python/colloquy/hardware/electronics/AS_BUILT.md`.
- Which boards to order, and how many: `CAD/KiCad/README.md`. Files for ordering: `CAD/KiCad/production`.
- TJ Brain and TJ Backplane: `CAD/KiCad/tj_brain`, `CAD/KiCad/tj_backplane`.

## Supplies of the shields backplane

J2 and J6 take 5V only, never 12V: this 5V feeds the NeoPixels, amplifiers and microphones, and the amplifiers are only known to survive 5V. The 12V for the motors comes in on J7.

## Reusing the harnesses on the TJ Brain board

- Harness of female1 or female2 (J5, J1 of the electronic box): `CAD/KiCad/tj_brain/README.md` says it plugs into the BODY connector (J20) unchanged, with the same pin numbers. The board side is a male DA-15: check the gender of the harness connector first. That is for a body without its own amplifier. The project files do not cover a female with the new "female base v2" board on a TJ Brain.
- Harnesses on A-J3 and B-J4 (female3, male1, male2): these connectors mix two units and have other pin numbers. They do not fit the BODY connector. The project files contain no rewiring instructions for them.
