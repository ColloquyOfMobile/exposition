# How the code is organised

`main.py` starts the software: it opens the U2D2 (motors) and the Arduino (lights, sensors, sound), then serves the control page on port 8087. Everything it runs is in `Source code/Python/colloquy`.

| Where, in `Source code/Python/colloquy` | What |
|---|---|
| `__init__.py` | the root of the control page, and the males' light patterns |
| `params.py` | settings and their defaults, saved in `local/params.json` |
| `exposition/` | running the show; `exposition/schedule/` is the opening hours |
| `drivers/female/`, `drivers/male/`, `drivers/bar/` | each kind of unit, with its `search` and, for females and males, its `reinforcement` (the exchange) |
| `drivers/drive/` | the O and P drives |
| `drivers/mirror/` | mirrors of the females, moved by hand from the page only |
| `drivers/angle/`, `drivers/dxl/`, `drivers/u2d2/` | motors: degrees, one motor, the motor bus |
| `drivers/arduino/` | the link to the Arduino, and flashing its program |
| `drivers/audio.py` | which body sings at which pitch, on which pin |
| `drivers/hearing/` | hearing, which is emulated for now |
| `hardware/` | the main board, unplugging the motors, the documents about the electronics |
| `tests/` | hardware tests offered on the control page |
| `startup/`, `refusal.py` | what to do when something does not open or answer |
| `server2/`, `ui/` | the web server and the drawing of the page |
| `virtual_drivers/` | simulator, used on every computer except `Colloquy-Laptop` |

The control page is a tree: each object is a page, and each command is a link on it. Most moving things are a `BaseThread` (`base_thread/`): `start` runs `setup()` once, then `loop()` again and again until `stop`.

The computer talks to the Arduino in lines of JSON at 1000000 baud. The sketch is `Source code/Arduino/colloquy_of_mobiles/colloquy_of_mobiles.ino`. The automatic tests are in `Source code/Python/pytest_tests`: run `py -m pytest -n 4`.

Folders and files whose name starts with `#` are old versions kept for reference. They are not used.

To change the opening hours, no code is needed: see "Changing the opening hours" in `chatbot/notes/installation.md`.
