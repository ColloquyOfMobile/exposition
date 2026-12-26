# How the code is organised

`main.py` starts the web server in `Source code/Python/server` (port 8000), which shows the control page.

| Where, in `Source code/Python` | What |
|---|---|
| `parameters.py` | settings and their defaults, saved in `local/parameters.json` |
| `colloquy/colloquy.py` | root of the control page: parameters, exposition, tests |
| `colloquy/hardware.py` | creates the units, opens the connections, starts and stops everything |
| `colloquy/exposition/`, `colloquy/agenda.py` | running the show, opening hours |
| `colloquy/female/`, `colloquy/male/`, `colloquy/bar/` | each kind of unit, with its `search.py` and `conversation.py` |
| `colloquy/female/mirror/` | mirrors of the females |
| `colloquy/interactions.py` | the six meetings of a male and a female, and where the bar must be |
| `colloquy/drives.py` | the O and P drives |
| `colloquy/moving_part.py`, `dxl.py`, `dxl_u2d2.py` | motors |
| `colloquy/arduino_manager.py`, `neopixel.py`, `speaker.py`, `light_sensor.py` | lights, sounds and sensors, through the Arduino |
| `colloquy/tests/` | hardware tests offered on the control page |
| `virtual_hardware/` | simulator, used only on the computer named DESKTOP-MRSLS88 |

Most objects are a `ThreadElement` (`colloquy/thread_element.py`): `start()` runs `_setup()` once and then `_loop()` again and again in a thread, until `stop()`.

The computer talks to the Arduino in lines of JSON, for example `{"path": "female1/neopixel", "r": 255, "g": 0, "b": 0, "w": 0, "brightness": 255}`. The sketch is `Source code/Arduino/colloquy_of_mobiles/colloquy_of_mobiles.ino`.

To change the opening hours, see "Changing the opening hours" in `chatbot/notes/installation.md`: use the agenda on the exposition page.
