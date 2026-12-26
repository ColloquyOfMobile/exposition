# Troubleshooting

Start with the control page. When something did not open at the start, its front page shows `startup problems`, with what to do. When a command cannot run, the page says why and lists the steps to fix it. The logs are on the page under `logs`, and in `local/logs`.

**Do not cut the 12V while the parts are away from their origin: the motors lose their calibration.** First press `hardware > motors > unplug the motors` and wait for the result. See `chatbot/notes/motors.md`.

## One female, male, or the bar no longer turns: what to check, in order

Steps 1 to 4 need the machine on.

1. Does anything move? If nothing does: is the show started, and is it within the opening hours (`exposition`)? If every motor is silent, check the 12V motor supply on connector J7. The U2D2 answers the computer even when this supply is off.
2. Look at `startup problems` on the front page, and at the errors on the page of that unit, under `drivers`.
3. Open the motor under `drivers > u2d2` and press `init hardware`. If it does not answer, the page says so. Motor ids: female1 1, mirror 1 2; female2 3, mirror 2 4; female3 5, mirror 3 6; male1 7; male2 8; bar 9.
4. If the show stopped on an error, the `exposition` page says where. Correct the cause, then press `clear the errors and start again`.
5. If a motor does not answer: send the motors home with `unplug the motors`, then switch off the 12V and 5V supplies. Follow the motor cable from the U2D2 to that unit and check every plug, also those of the motors before it: each motor passes the bus on.
6. A replaced motor comes with id 1. Set the right id with ROBOTIS Dynamixel Wizard.

A unit also stands still, normally, when both its drives are satisfied or while it is in an exchange. The bar stands still when no male is searching. The mirrors never move during the show.

## A unit turns but faces the wrong way

Its origin is wrong: it was measured badly, or the 12V was cut away from home. Set it again under `tests > manual tests`: `test females together`, `test males together` or `test bar origin`.

## No light, no sensor or no sound

- On all units: the link to the Arduino. Check its USB cable and its port in `drivers > arduino > com port`. If the page says the firmware is too old, open `drivers > arduino > flash firmware` and press `flash the board`.
- With the Teensy adapter fitted instead of the Arduino Mega, lights, sensors and sound do not work in the show: its program is not written yet. See `chatbot/notes/which-electronics.md`.
- On one unit only: use `tests > manual tests > test neopixels` or `test sensors`. If the other units work, check the cable and connector of that unit.

## A port does not open

- "not on this computer": the USB cable is out, or the port number changed. Choose the port again on the page.
- Something else holds it: close the Arduino serial monitor, Dynamixel Wizard, or a second copy of the software.
- The software says port 8087 is taken: another copy is already running.

## The control page only offers board files

The main board is noted as taken out. When it is back in the rack with its USB cables, press `the new PCB is mounted`.
