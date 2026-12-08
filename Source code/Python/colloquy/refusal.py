# -*- coding: utf-8 -*-
# Source code/Python/colloquy/refusal.py

"""A press that reached hardware and could not go on, and the way out.

A tree command's return value is thrown away (`ui/tree.update` re-renders
the node instead), so a press that *returned* "refused: the servo bus is
not open" looked like a press that did nothing. On 2026-12-08 `test
females together > start` did "nothing" twice from the sol2 step: first
because the bus was not open, then because the servo supply on J7 was off
and every servo was silent. Both answers were in a log.

So a refusal is **raised**, as `Refused`, and the failed-command page
(`server2/wsgi2._parse_command_failed`, `remedies.remedy_html`) draws it:
what went wrong, then the steps that fix it, in order - what to check with
your hands first, then the press that does it in software, linked. The
guide's step pages forward a tool's presses by calling them, so a refusal
raised by the tool lands on the same page from there.

Two shapes, because the same sentence is wanted in two places:

- `Reason` - a refusal as a sentence (a `str`, so every reading that
  draws "can talk: no - <reason>" and every test matching its words is
  unchanged) that also carries its `steps`.
- `Refused` - the exception a press raises with it. A `RuntimeError`, so
  every `except RuntimeError` written before it still catches it.

**Only say what has been checked** (`server2/remedies.py`'s rule): the
builders below are handed the facts - what is on the USB bus, what the
notes say - and branch on them; none guesses.

Rendering never raises: a step is plain text plus an optional link, and
the hrefs are made defensively, since a refusal is built while something
else is already going wrong.
"""
from html import escape
from typing import Iterable, NamedTuple, Optional, Sequence, Tuple
from urllib.parse import quote

# Where things are fixed, by address. The console addresses a node as
# /app/<its path>; these are the fixed ones every refusal below names.
APP = "/app"
U2D2_NODE = f"{APP}/drivers/u2d2"
U2D2_PICKER = f"{U2D2_NODE}/com%20port"
MOTORS_NODE = f"{APP}/hardware/motors"
# While the main PCB is noted out every /app address is sent to the
# standby page, which carries `the new PCB is mounted`.
STANDBY = "/"

# What the Dynamixel SDK says when a servo does not answer at all.
NO_STATUS_PACKET = "There is no status packet"


class Step(NamedTuple):
    """One thing to do. `href`/`label`: where it is done on the page,
    for a step that is a press; None for one done with hands."""

    text: str
    href: Optional[str] = None
    label: Optional[str] = None


class Reason(str):
    """A refusal as a sentence, which also knows the steps out of it."""

    steps: Tuple[Step, ...]

    def __new__(cls, text: str, steps: Iterable[Step] = ()) -> "Reason":
        reason = super().__new__(cls, text)
        reason.steps = tuple(steps)
        return reason


class Refused(RuntimeError):
    """A press that could not go on. Raised; drawn by the failed-command
    page with its steps."""

    def __init__(self, reason: object = "", steps: Optional[Iterable[Step]] = None):
        super().__init__(str(reason))
        if steps is None:
            steps = getattr(reason, "steps", ())
        self.steps: Tuple[Step, ...] = tuple(steps)

    def steps_html(self) -> str:
        return steps_html(self.steps)


def refused(reason: object) -> Refused:
    """`raise refused(reason)`: a Reason keeps its steps, a sentence has none."""
    return Refused(reason)


def steps_html(steps: Sequence[Step]) -> str:
    """The steps as an ordered list, each press linked. '' when none."""
    if not steps:
        return ""
    items = []
    for step in steps:
        item = escape(step.text)
        if step.href:
            label = escape(step.label or step.href)
            item += f' <a href="{escape(step.href, quote=True)}"><strong>{label}</strong></a>'
        items.append(f"<li>{item}</li>")
    return "<p><strong>To fix it, in order:</strong></p><ol>" + "".join(items) + "</ol>"


def href_of(node: object) -> Optional[str]:
    """A node's page, or None if it has no path to give (a double, or
    something half-built). Never raises."""
    try:
        parts = node.path.parts  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - only ever used to word a refusal
        return None
    if not parts:
        return None
    return APP + "/" + "/".join(quote(str(part)) for part in parts)


def where_of(node: object) -> str:
    """A node's path as the page words it ("drivers > u2d2"). Never raises."""
    try:
        return " > ".join(str(part) for part in node.path.parts)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return "its page"


def press(node: object, name: str, text: str) -> Step:
    """A step that is a press on `node`."""
    return Step(text, href_of(node), f"{name} on {where_of(node)}")


# --- leads -----------------------------------------------------------------


def port_steps(
    chosen: Optional[str],
    found: Sequence[str],
    board: str,
    picker_href: Optional[str],
    picker_label: str = "com port",
) -> Tuple[Step, ...]:
    """The way out of "no port chosen" / "not a port on this machine".

    `found`: what is on the USB bus now, as the picker labels it.
    """
    listed = ", ".join(found) if found else "nothing at all"
    pick = Step(f"Pick {board}'s lead:", picker_href, picker_label)
    if not chosen:
        return (
            Step(f"Plug {board}'s USB lead into this computer (on USB now: {listed})."),
            pick,
        )
    return (
        Step(
            f"{chosen} is not on this computer now (on USB now: {listed}). It "
            "was remembered from an earlier run or another desk, and a board "
            f"that is replugged or resets comes back at another number. Check "
            f"{board}'s USB lead is in."
        ),
        pick,
    )


def wrong_board_steps(
    device: str, is_what: str, board: str, picker_href: Optional[str]
) -> Tuple[Step, ...]:
    return (
        Step(f"{device} is {is_what}: follow {board}'s own USB lead to find its port."),
        Step(f"Pick {board}'s lead:", picker_href, "com port"),
    )


def held_port_steps(device: str, picker_href: Optional[str]) -> Tuple[Step, ...]:
    """A port that is on this machine and would not open: something has it."""
    return (
        Step(
            f"{device} is on this computer and something else holds it: close "
            "the Arduino IDE's Serial Monitor or Plotter, or another copy of "
            "this app."
        ),
        Step("Then pick the lead again, or press again:", picker_href, "com port"),
    )


# --- the main PCB and the motors -------------------------------------------


def main_pcb_out() -> Reason:
    return Reason(
        "the main PCB is noted as unmounted, so the board is not on the end "
        "of anything - put it back first",
        (
            Step("Put the main PCB back in the rack, the U2D2's and the Arduino's USB leads in."),
            Step("Say so on the standby page:", STANDBY, "the new PCB is mounted"),
        ),
    )


def motors_unplugged(since: Optional[str]) -> Reason:
    when = f" (since {since})" if since else ""
    return Reason(
        f"hardware > motors notes the servo chain as unplugged{when}, so the "
        "servo bus is closed",
        (
            Step("Plug the Dynamixel chain back onto the U2D2."),
            Step("Switch on the servo supply on J7."),
            Step(
                "Say so, which opens the servo bus now:",
                MOTORS_NODE,
                "the motors are back on hardware > motors",
            ),
        ),
    )


# --- the servo bus -----------------------------------------------------------


def servo_bus_reason(
    *,
    pcb_mounted: bool,
    motors_plugged_in: bool,
    unplugged_this_run: bool,
    unplugged_at: Optional[str],
    port: Optional[str],
    found_devices: Sequence[str],
    found_labels: Sequence[str],
    stand_in: Optional[str],
    opens_itself: bool = False,
) -> Optional[Reason]:
    """Why the servos cannot be commanded, most basic fact first.

    Asked only once something already said they cannot be (`Colloquy.
    servos_can_be_commanded`): this says which of the reasons it is.
    `port` is the named lead, or the remembered one. `stand_in` is the
    simulated port where the piece is simulated, else None.

    `opens_itself`: the press asking opens the bus for itself (`with
    u2d2:`), so a bus that is merely closed, on a lead that is here, is
    no reason - None. Whether it then opens is the open's to say.
    """
    if not pcb_mounted:
        return main_pcb_out()
    if unplugged_this_run or not motors_plugged_in:
        return motors_unplugged(unplugged_at)
    if not port:
        return Reason(
            "the servo bus is not open: no lead is named for the U2D2",
            (
                Step("Switch on the servo supply on J7."),
            )
            + port_steps(None, found_labels, "the U2D2 (an FTDI device)", U2D2_PICKER,
                         "drivers > u2d2 > com port"),
        )
    if port != stand_in and port not in found_devices:
        return Reason(
            f"the servo bus is not open: the U2D2's lead {port} is not on this computer",
            port_steps(port, found_labels, "the U2D2 (an FTDI device)", U2D2_PICKER,
                       "drivers > u2d2 > com port"),
        )
    if opens_itself:
        return None
    return Reason(
        f"the servo bus is not open (the U2D2 is on {port})",
        (
            Step("Switch on the servo supply on J7."),
            Step("Open it:", U2D2_NODE, "open the servo bus on drivers > u2d2"),
        ),
    )


def _attribute(read, default):
    try:
        return read()
    except Exception:  # noqa: BLE001 - a refusal is worded while things are failing
        return default


def servo_bus_refusal(colloquy, detect=None, opens_itself=False) -> Optional[Reason]:
    """`servo_bus_reason` with the facts read off the tree; None when the
    servos can be commanded (or, `opens_itself`, when the bus could be
    opened by the press asking). Never raises."""
    if _attribute(lambda: colloquy.servos_can_be_commanded, False):
        return None
    if detect is None:
        from colloquy.drivers.arduino import boards

        detect = boards.detect
    found = _attribute(lambda: list(detect()), [])
    u2d2 = _attribute(lambda: colloquy.drivers.u2d2, None)
    motors = _attribute(lambda: colloquy.hardware.motors, None)
    simulated = _attribute(lambda: bool(colloquy.is_simulated), False)
    if simulated:
        from colloquy.drivers.com_port import SIMULATED_U2D2_PORT

        stand_in: Optional[str] = SIMULATED_U2D2_PORT
    else:
        stand_in = None
    return servo_bus_reason(
        pcb_mounted=_attribute(lambda: bool(colloquy.hardware.main_pcb.is_mounted), True),
        motors_plugged_in=_attribute(lambda: bool(motors.is_plugged_in), True),
        unplugged_this_run=_attribute(lambda: bool(motors.were_unplugged_this_run), False),
        unplugged_at=_attribute(lambda: motors.unplugged_at, None),
        port=_attribute(lambda: u2d2.port_name or u2d2.remembered_port, None),
        found_devices=[board.device for board in found],
        found_labels=[board.label for board in found],
        stand_in=stand_in,
        opens_itself=opens_itself,
    )


def no_servo_reply_steps(names: Sequence[str], ids: Sequence[int]) -> Tuple[Step, ...]:
    """Bus open, and no status packet from `names` (dxl `ids`).

    The supply first: the U2D2 answers over USB with it off, so an open
    bus says nothing about it, and every servo silent at once was exactly
    that on 2026-12-08.
    """
    which = ", ".join(f"{name} (id {dxl_id})" for name, dxl_id in zip(names, ids))
    steps = [
        Step(
            "Switch on the servo supply on J7: the U2D2 answers over USB with "
            "it off, so an open bus says nothing about it. Every servo silent "
            "at once is this."
        ),
        Step(
            f"Follow the Dynamixel chain from the U2D2 to {which}: every plug "
            "seated, every servo before it included (a servo passes the bus on)."
        ),
        Step(
            f"Each must answer to its id ({which}); a replaced servo comes as "
            "id 1 and is set with Dynamixel Wizard."
        ),
    ]
    if len(names) == 1:
        steps.append(
            Step(
                "Then ask it again:",
                f"{U2D2_NODE}/{quote(names[0])}",
                f"init hardware on drivers > u2d2 > {names[0]}",
            )
        )
    return tuple(steps)


# --- the Teensy ------------------------------------------------------------


def teensy_old_firmware_steps(flasher: object, test: object, again: str) -> Tuple[Step, ...]:
    return (
        Step("Leave the Teensy on its USB lead."),
        press(flasher, "flash the board", "Put this repo's teensy_check on it:"),
        Step(f"Then press '{again}' again:", href_of(test), where_of(test)),
    )


# --- a bench test's own lead -------------------------------------------------


def bench_port_reason(
    chosen: Optional[str], available: Sequence[str], board: str, picker: object
) -> Optional[Reason]:
    """The bench tests' shared port check (`BenchComPort`): their words,
    kept, with the steps. `available`: the names the picker offers."""
    href = href_of(picker)
    if chosen is None:
        return Reason(
            f"no port chosen - pick {board} under 'com port'",
            port_steps(None, available, board, href),
        )
    if chosen not in available:
        listed = ", ".join(available) or "none, is the board plugged in?"
        return Reason(
            f"{chosen!r} is not a port on this machine - available: {listed}"
            " - pick one under 'com port'",
            port_steps(chosen, available, board, href),
        )
    return None
