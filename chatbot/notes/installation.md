# Installing the control software on a new computer

Checked by running the software without the hardware, in December 2026.

1. Install Python 3 and get the project folder (git clone or copy).
2. Install the Python packages: `pip install yattag pyserial dynamixel_sdk`. There is no requirements file for the control software. `watchdog` is only needed for `test_process.py`, a development tool.
3. Copy the `local` folder from the computer that ran the installation before (no copy: see "Without a copy of the local folder"). It holds `local/parameters.json` (serial ports, motor origins, opening hours) and the logs. It is not in git, so keep a backup of it.
4. Connect the USB cables of the Arduino Mega and of the U2D2 (the Dynamixel motor adapter).
5. Set the two serial ports in `local/parameters.json`: "communication port" under "arduino" and under "dynamixel network", for example "COM3". Windows shows the port names in the Device Manager.
6. From the project folder, run `python main.py`. The control page opens at http://127.0.0.1:8000.

## Without a copy of the local folder

The software does not start on a fresh copy of the project. To prepare it:

1. Create an empty `local` folder in the project folder. Without it, the start fails with `FileNotFoundError: local/logs`.
2. Run `python main.py` once. It stops with `TypeError ... 'int' and 'NoneType'` in `interactions.py`, because the origin of the bar is not set. This is expected: this first start creates `local/parameters.json`.
3. In that file, fill in every `null` origin (bar, female1-3, their mirrors, male1-2) and both communication ports.
4. Run `python main.py` again.

If the page shows `'Colloquy' object has no attribute 'arduino'`, some parameters are still missing. The page lists which. Edit the file, then restart.

An origin is the position, in motor units, where the part faces its neutral direction. It has to be measured on the machine, for example with ROBOTIS Dynamixel Wizard. The control page has no working calibration screen.

## Starting the show

On the control page, "exposition" connects to the Arduino and the motors and turns every part to its origin. Keep clear of the moving parts. Then "Start." runs the agenda, which starts and stops the show at the opening hours. "tests" gives tests of the NeoPixels, speakers and photosensors.

## Changing the opening hours

Open "exposition" on the control page and set the start and end of each day in the agenda, or set a day on or off. This is saved in `local/parameters.json` under "agenda". The default is Wednesday to Sunday, 10:00 to 18:00, from `_default` in `Source code/Python/parameters.py`; it is only used when `local/parameters.json` does not exist yet. With the agenda disabled, "Start." and "Stop." control the show directly.

## Programming the Arduino

The sketch is `Source code/Arduino/colloquy_of_mobiles/colloquy_of_mobiles.ino`, for an Arduino Mega 2560. It needs the libraries Adafruit NeoPixel and ArduinoJson. The serial speed is 57600 baud.
