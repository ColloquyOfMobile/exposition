# Motors: which motor moves what

There are nine Dynamixel motors on one shared bus, connected to the computer by a U2D2 adapter at 57600 baud. From `Source code/Python/parameters.py`:

| Motor id | Moves | Total travel (motor units) |
|---|---|---|
| 1 | body of female1 | 2000 |
| 2 | mirror of female1 | 700 |
| 3 | body of female2 | 2000 |
| 4 | mirror of female2 | 700 |
| 5 | body of female3 | 2000 |
| 6 | mirror of female3 | 700 |
| 7 | body of male1 | 1500 |
| 8 | body of male2 | 1500 |
| 9 | bar | 10000 |

Bodies and mirrors swing half of the travel to each side of their origin (`MovingPart` in `Source code/Python/colloquy/moving_part.py`). The bar turns from its origin to origin + 10000 and back (`BarDriver` in `Source code/Python/colloquy/bar/bar.py`).

In degrees, at the motor shaft and assuming the usual 4096 units per turn of Dynamixel X motors: females about 176 degrees in all (88 to each side), males about 132 (66 to each side), mirrors about 62 (31 to each side), bar about 2.4 turns. The project files do not say whether there are gears between motor and part.

Speed: the "profile velocity" is 40 for bodies and mirrors (`Source code/Python/colloquy/dxl.py`) and 16 for the bar.

The males have no mirror motor. The project files do not give the exact Dynamixel model.
