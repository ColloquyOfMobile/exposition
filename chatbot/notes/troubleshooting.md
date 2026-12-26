# Troubleshooting

Look first at the terminal where `main.py` runs, then at the log files in `local/logs`. When any part of the software fails, the whole show stops, so the first error matters most.

Switch off the 12V and 5V supplies before touching wiring or moving parts, not before: steps 1 and 2 below need the machine on.

## One female, male, mirror or the bar no longer turns: what to check, in order

1. Does anything move? If nothing does, check the opening hours of the agenda, then the 12V supply and the U2D2 USB cable.
2. Read the terminal. `COM ERR: (dxl_id=N)` means that motor N does not answer. `DXL ERR: (dxl_id=N)` means that motor N answers with an error, such as overload or overheating. Motor ids: female1 body 1, mirror 2; female2 body 3, mirror 4; female3 body 5, mirror 6; male1 7; male2 8; bar 9.
3. If only one motor does not answer: supplies off, check its cable and connector. In the electronic box, 12V and the motor data line go to the females through the D-sub connectors.
4. If several motors do not answer, the fault is more likely in the shared data line, the 12V supply or the U2D2.
5. If the motor reports an error: supplies off, check that the part turns freely by hand, then switch on again. Switching off clears a Dynamixel overload error (general Dynamixel knowledge, not from the project).
6. If it moves but stops in the wrong direction, its origin in `local/parameters.json` is wrong.

A part also stands still, normally, when its drives are satisfied or while it is in a meeting.

## Error messages

- `No response from Arduino.`: the Arduino did not answer within 1 second. Check its USB cable and power, and that the right port is set.
- `Arduino was to long to reboot !`: wrong port, or the sketch is not on the Arduino. It must send "Hello!" after it starts.
- `could not open port`: wrong port in `local/parameters.json`, or another program uses it (Arduino serial monitor, Dynamixel Wizard).
- `Calibrate hardware.`: an origin is missing in `local/parameters.json`.
- `Make sure to define start and end working days!`: a day is on in the agenda without hours.

## No light or no sound on one unit

Use the NeoPixel and speaker tests under "tests" on the control page. If the other units work, the software and the Arduino are fine: check the 5V supply, the cable and the connector of that unit. Each speaker has its own amplifier with a volume potentiometer in the electronic box.
