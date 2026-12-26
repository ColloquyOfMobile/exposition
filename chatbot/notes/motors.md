# Motors: which motor moves what

There are nine Dynamixel motors on one shared bus, connected to the computer by a U2D2 adapter at 57600 baud. From `Source code/Python/colloquy/params.py`:

| Motor id | Moves | Total travel, in degrees of the part |
|---|---|---|
| 1 | body of female1 | 58.6 |
| 2 | mirror 1 | 81.2 |
| 3 | body of female2 | 58.6 |
| 4 | mirror 2 | 81.2 |
| 5 | body of female3 | 58.6 |
| 6 | mirror 3 | 81.2 |
| 7 | body of male1 | 58.6 |
| 8 | body of male2 | 58.6 |
| 9 | bar | 293 |

Bodies and mirrors swing half of the travel to each side of their origin, so 29.3 degrees each side for a body. The bar turns from its origin to 293 degrees and back, about half a minute each way.

Gearing: the females, the males and the bar turn three times slower than their motor (1:3). The mirrors turn with their motor (`Source code/Python/colloquy/drivers/angle/conversion.py`). The motors count 4096 units per turn.

The mirrors are not switched on at the start and do not move during the show. The males have no mirror. The project files do not give the exact Dynamixel model.

## Before cutting the 12V: send the motors home

A motor forgets how many turns it has made when it loses power. If the 12V is cut while the parts are away from their origin, above all the bar, their calibration is lost and must be measured again on the machine. So, before switching off the 12V or unplugging the motors, do one of these on the control page:

- `hardware > motors > unplug the motors`: stops the movements, sends everything home and releases the motors. The control page keeps running. When the motors are plugged in again, press `the motors are back`.
- `Server > shutdown`: the same, then stops the software.

Both can take a minute and a half. Read the result: it says if a part did not reach its origin. EMERGENCY STOP does not send the parts home.
