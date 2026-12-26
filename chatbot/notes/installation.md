# Installing the control software on a new computer

1. Install Python 3.10 or newer and get the project folder (`git clone`, branch `main`).
2. From the project folder, install the Python packages: `pip install -r requirements.txt`, then `pip install pyserial matplotlib`, which are needed too but not in that file.
3. Copy the `local` folder from the computer that ran the installation before. It holds `local/params.json`: the ports, the motor origins, the opening hours. It is not in git, so keep a backup of it. Without a copy, see below.
4. Only the computer named exactly `Colloquy-Laptop` controls the real machine. Every other computer runs a simulation, even with the cables plugged in. The name is in `Source code/Python/colloquy/machines.py`.
5. Connect the USB cables of the U2D2 (motors) and of the Arduino Mega.
6. Run `py main.py` from the project folder and open http://localhost:8087.
7. Choose the ports on the control page: `drivers > u2d2 > com port` and `drivers > arduino > com port`.

From another device, use the laptop's address with port 8087. It asks for a password: the user name is `operator`, and the password is in `ui-password.txt`, beside `main.py`. That file is made at the first start.

## Without a copy of the local folder

The software does not start on a fresh copy of the project. To prepare it:

1. Create an empty `local` folder in the project folder. Without it, the start fails with `FileNotFoundError` on `local\params.json`.
2. Run `py main.py` once. It stops with `KeyError: 'drive start values'`. This is expected: this start creates `local/params.json`.
3. In that file, add the starting level of the drives, from 0 to 100, for example: `"drive start values": {"female1": {"O": 6, "P": 25}, "female2": {"O": 12, "P": 12}, "female3": {"O": 25, "P": 6}, "male1": {"O": 12, "P": 8}, "male2": {"O": 8, "P": 12}}`
4. Run `py main.py` again.

The motor origins are then all 0, which is wrong for the real machine. An origin is the position, in motor units, where the part faces its neutral direction. It has to be measured on the machine: do this before starting the show. The control page has presses for it under `tests > manual tests`: `test females together`, `test males together` and `test bar origin`.

## Starting the show

On the control page, open `exposition` and press `start`. Keep clear of the moving parts. `Server > shutdown` ends it properly: it sends every part home and releases the motors.

## Changing the opening hours

Open `exposition > schedule`, edit the text and save, then press `enable`. Saving alone does not switch the schedule on. By default there is no schedule, and the show is started by hand. For example:

```
from 2026-09-15
to   2026-12-20
tuesday  10:00-18:00
open   2026-10-05  14:00-18:00
closed 2026-11-01
```

`from` and `to` are the dates of the exhibition, both needed. A weekday without hours is a closing day. `open` and `closed` are for exceptional days.

## Programming the Arduino

Open `drivers > arduino > flash firmware` and press `flash the board`. It needs the Arduino IDE installed on the computer. The sketch is `Source code/Arduino/colloquy_of_mobiles/colloquy_of_mobiles.ino`, for an Arduino Mega 2560, with the libraries Adafruit NeoPixel and ArduinoJson.

## Updates

The software on `Colloquy-Laptop` checks for new commits every minute, installs them and restarts by itself when nothing is running. On other computers, use `git pull` or the `pull` link on the `repository` page.
