# What the current software does, step by step

This describes the Python code in `Source code/Python/colloquy`. It differs from T. J. McLeish's 2018 version, described in `docs/Q+A_ Colloquy of Mobiles 250530.pdf`.

## Sensing is simulated

During the show the software does not use the photosensors or the microphones. It decides that a female "sees" a male from the motor positions, and that a unit "hears" another from what the software itself is playing. Lights, sounds and movements are real. So a broken photosensor or microphone does not change the show; a wrong motor origin does. Only the photosensor test reads a real sensor. See `light_sensor.py` and `microphone.py`.

## Drives

Each male and female has two drives, O (orange) and P (puce), from 0 to 255 (`drives.py`). Every 2 seconds O rises by 2 and P by 3. As soon as one drive reaches 10, the unit starts searching. Below 10 a drive is satisfied. Above 235 for both, the unit wants O or P. Otherwise it wants the higher one. NeoPixel brightness shows the drive level.

## From searching to satisfaction

1. Searching: females and males swing left and right, and the bar turns slowly back and forth. The male's ring blinks a pattern of ten steps of 0.5 seconds that tells which male it is and which drive it wants (`male/body_neopixels.py`).
2. Meeting: a female detects a male when both are near their origin (400 units by default, the "near origin threashold"), the bar is within 1000 units of their meeting position, and they want a drive in common.
3. Notifying: the female stops searching, turns to her origin and beeps three times.
4. The male stops searching, turns to his origin and lights his ring steadily (the beam). The bar goes to the meeting position of the pair.
5. Engaging: the female moves her mirror, up for O and down for P. The male beeps three times about every 5 seconds to encourage her. Each encouragement lowers her drive by 40 (O) or 60 (P). The male's own drive also goes down. The male's check of the mirror (`sensor.engaged` in `male/conversation.py`) is always true, because the method is not called.
6. Giving up: if nothing happens for 10 seconds, the meeting ends and the drives rise again.
7. Satisfaction: when the shared drive is below 10, there is a display of 6 seconds. The female flashes orange and puce, the male flashes his ring, both with beeps. Then the drives rise again and it starts over.

All sounds are a 300 Hz tone made by the Arduino.

There are six meeting positions along the bar's travel, one per pair of male and female (`interactions.py`): male1-female1 at 0, male2-female3 at 2200, male1-female2 at 4300, male2-female1 at 6200, male1-female3 at 8400, male2-female2 at 10400 motor units from the bar's origin.

The "near origin threashold" on the exposition page sets how often they meet: 400 gives around 100 interactions per hour, lower gives fewer.
