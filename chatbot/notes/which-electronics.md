# Which electronics work with which software

**The TJ Brain and TJ Backplane boards can NOT be used with the current software.** The current software only works with the electronic box.

| | Electronic box | TJ Brain and TJ Backplane |
|---|---|---|
| Status | in use | new design, only a test sketch exists |
| Controller | one Arduino Mega for all units | one Teensy 4.1 per unit (three females, two males, bar) |
| Motors | U2D2 adapter, one shared bus | driven by the Teensy of each unit |
| Software | `Source code/Python` and `Source code/Arduino/colloquy_of_mobiles` | `Source code/Teensy/tj_brain_test`, to test the board only |
| Board files | `CAD/KiCad/electronic box` | `CAD/KiCad/tj_brain`, `CAD/KiCad/tj_backplane` |

To use the TJ Brain boards in the show, someone first has to write the program for the Teensy, and change the Python code: it expects one Arduino and one motor bus, not one USB connection per unit.

## Reusing the harnesses on the TJ Brain board

- Harness of female1 or female2 (J5, J1 of the electronic box): `CAD/KiCad/tj_brain/README.md` says it plugs into the BODY connector (J20) unchanged, with the same pin numbers. Nothing to cut or solder. The board side is a male DA-15: check the gender of the harness connector first.
- Harnesses on A-J3 and B-J4 (female3, male1, male2): these connectors mix two units and have other pin numbers. They do not fit the BODY connector. The project files contain no rewiring instructions for them.
