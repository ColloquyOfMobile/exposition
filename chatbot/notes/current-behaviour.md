# What the current software does, step by step

This describes the Python code in `Source code/Python/colloquy/drivers`. It follows T. J. McLeish's 2018 version (`docs/Q+A_ Colloquy of Mobiles 250530.pdf`) closely, with the differences given at the end.

## Drives

Each male and female has two drives, O (orange) and P (puce), from 0 to 100 (`drive/__init__.py`). Each rises by 1 every 2.4 seconds, so from 0 to 100 in 4 minutes. Below 12.5 a drive is satisfied. Above 75 it is frustrated. When both are frustrated, or equal, the unit wants O and P. Otherwise it wants the higher one. The NeoPixel brightness shows the drive level.

## From searching to satisfaction

1. Searching: a unit starts searching when either drive is no longer satisfied, and stops when both are. It swings left and right around its origin.
2. A searching male blinks a pattern of ten steps of 0.2 seconds on his ring, every 4.35 seconds. The pattern says which male he is and what he wants: O, P, or both. The dark pause between two patterns is part of the message.
3. The bar turns back and forth over its whole travel as long as a male is searching. Nothing aims it: meetings happen by chance.
4. A searching female reads the light on her photosensor. When she recognises the pattern of a male who wants a drive she wants too, she stops turning.
5. The exchange (`reinforcement`): she sings his pattern back to him. He stops, lights his ring steadily and sings back. Every round, 4.35 seconds long, lowers the drive they share: by 25 for female1 and female3, 12.5 for female2, 17 for the males.
6. Giving up: a unit that hears nothing for 10.25 seconds goes back to searching.
7. Satisfaction: when the shared drive is below 12.5 it is set to 0, and there is a display of 6 seconds. The male plays a rhythm in sound and the female the same rhythm in light. Then the drives rise again.

## What is real and what is not

- Light is real: the females read the males' patterns with their photosensors. A broken photosensor, or one covered or lit by the room, stops that female from finding a male.
- Hearing is emulated: a unit "hears" what the software knows is being sung. A broken microphone does not change the show.
- The mirrors do not move during the show. In T. J. McLeish's version the female wiggled her mirror and the male measured the light coming back. Here he listens instead.

## Voices

male1 sings at 160 Hz, male2 at 400 Hz, female1 at 1000 Hz, female2 at 2500 Hz, female3 at 6250 Hz (`Source code/Python/colloquy/drivers/audio.py`).

## Where males and females meet

Angle of the bar from its origin, from the default settings: male1 meets female1 at 0 degrees, female2 at 64.5, female3 at 126. male2 meets female1 at 181.6, female2 at 246.1, female3 at 304.7. The last one is beyond the bar's travel of 293 degrees, so the moving bar does not reach it. The values used are in `local/params.json`, under "bar", "interaction_origins".
