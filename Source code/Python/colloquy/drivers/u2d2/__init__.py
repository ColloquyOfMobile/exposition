from dynamixel_sdk import (
    PortHandler,
    PacketHandler,
    COMM_SUCCESS,
)  # Uses Dynamixel SDK library
from functools import wraps

import serial

from colloquy.drivers.arduino import boards
from threading import Lock
from colloquy import refusal
from colloquy.base import Base
from colloquy.refusal import Reason, Refused
from .com_port import ComPort
from colloquy.drivers.dxl import DXL
from colloquy.ui import leaves

ATTEMPTS = 5


class U2D2Error(RuntimeError):
    """A servo transaction that never got through, after every retry."""


class NoServoPort(U2D2Error, Refused):
    """The bus was asked for with no lead named. Carries the steps to the
    picker, which the failed-command page draws (colloquy/refusal.py)."""

    WHERE = "drivers > u2d2 > com port"


class ServoPortAbsent(U2D2Error, Refused):
    """The named lead is not on this machine, so the bus would not open."""


class NoServoReply(U2D2Error, Refused):
    """The bus is open and a servo sent no status packet: its supply, its
    chain or its id. Carries the steps in that order."""


def handle_error(func):

    @wraps(func)
    def wrapper(*args, **kwargs):
        self = args[0]
        with self:
            dxl_id = args[1]
            last_error = "no attempt completed"
            for i in range(ATTEMPTS):
                with self.lock:
                    try:
                        value, dxl_comm_result, dxl_error = func(*args, **kwargs)
                    except IndexError:
                        # Look like com error produce index error in the DXL SDK.
                        last_error = "IndexError from the DXL SDK"
                        continue

                # self._busy.clear()
                if dxl_comm_result != COMM_SUCCESS:
                    last_error = self.packet_handler.getTxRxResult(dxl_comm_result)
                    self.log(f"COM ERR: ({dxl_id=}) {last_error}")
                    continue
                if dxl_error != 0:
                    last_error = self.packet_handler.getRxPacketError(dxl_error)
                    self.log(f"DXL ERR: ({dxl_id=}) {last_error}")
                    continue

                return value

            # Every attempt failed. This used to fall off the end and
            # return None, which is the worst of both worlds: a read then
            # hands None to arithmetic somewhere else entirely (is_moving
            # does abs(None - goal)), and a write is simply dropped, so a
            # body that never moves looks mechanical rather than
            # electrical. Say so here, where the id and the register are
            # still known - the thread framework catches it, records it
            # against the thread that asked, and shows it in the web UI.
            message = (
                f"{func.__name__} gave up on dxl {dxl_id} after {ATTEMPTS} "
                f"attempts: {last_error}"
            )
            self.log(message)
            if refusal.NO_STATUS_PACKET in str(last_error):
                # Silence, not a garbled answer: the press that met it
                # lands on a page saying what to check (2026-12-08).
                role = self.role_of(dxl_id)
                raise NoServoReply(
                    f"{role} did not answer - {message}",
                    refusal.no_servo_reply_steps([role], [dxl_id]),
                )
            raise U2D2Error(message)

    return wrapper


class U2D2(Base):
    def __init__(self, owner, **kwargs):
        super().__init__(owner=owner)

        # self._path = Path("dxl manager")
        self._was_open = None
        # Latched by the first open() that succeeds and never cleared.
        # Not the same question as is_open, which flickers - see
        # ever_opened below.
        self._ever_opened = False
        self._context_depth = 0
        self._is_open = False

        # port_name = kwargs["communication port"]
        self._lock = Lock()
        self._baudrate = 57600
        self._port_handler = None  # port_handler(port_name)
        self._packet_handler = None  # PacketHandler(2.0)
        self._com_port = ComPort(owner=self)
        self[self.com_port.name] = self.com_port
        self._dxl_list = [DXL(owner=self, dynamixel_id=i + 1) for i in range(9)]
        for dxl in self.dxl_list:
            self[dxl.name] = dxl
        self._dxls = {}
        self._dxls["female1"] = self._dxl_list[0]
        self._dxls["female2"] = self._dxl_list[2]
        self._dxls["female3"] = self._dxl_list[4]
        self._dxls["male1"] = self._dxl_list[6]
        self._dxls["male2"] = self._dxl_list[7]
        self._dxls["bar"] = self._dxl_list[8]
        # The gaps between the females: ids 2, 4 and 6 have always been
        # built here and mapped to nothing. They are the mirrors, one per
        # female.
        self._dxls["mirror1"] = self._dxl_list[1]
        self._dxls["mirror2"] = self._dxl_list[3]
        self._dxls["mirror3"] = self._dxl_list[5]
        # The page names each servo by what it moves, so `drivers > u2d2 >
        # female1` is an address as well as a label. The `dxl_N` keys stay
        # (a body reaches its servo by that name).
        for role, dxl in self._dxls.items():
            self[role] = dxl
        self["open the servo bus"] = self.open_the_servo_bus

    # The page's order: the six wired servos, then the mirrors.
    PAGE_ORDER = (
        "female1", "female2", "female3", "male1", "male2", "bar",
        "mirror1", "mirror2", "mirror3",
    )

    @property
    def snapshot_children(self):
        children = {self.com_port.name: self.com_port}
        if not self._is_open:
            children["open the servo bus"] = self.open_the_servo_bus
        children.update({role: self._dxls[role] for role in self.PAGE_ORDER})
        return children

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        leaf("port", self.port_name or "not set")
        leaf("opened this run", "yes" if self._ever_opened else "no")
        return states

    # `with u2d2:` holds the bus for as long as the block: opened on entry
    # if it was closed, and closed on the way out only if this opened it.
    # Every transaction does it (handle_error); a press or a test that
    # makes many does it around all of them, so the port is not opened
    # and closed once per servo (BaseThread.uses_the_servo_bus).
    def __enter__(self):
        with self.lock:
            if self._context_depth == 0:
                self._was_open = self.is_open
                if not self._was_open:
                    self.open()
            self._context_depth += 1

    def __exit__(self, *args, **kwargs):
        with self.lock:
            self._context_depth -= 1
            if self._context_depth == 0 and not self._was_open:
                self.close()

    @property
    def packet_handler(self):
        if self._packet_handler is None:
            # self._packet_handler = VirtualPacketHandler(owner=self.virtual_drivers)
            if not self.is_simulated:
                self._packet_handler = PacketHandler(2.0)
            else:
                self._packet_handler = (
                    self.colloquy.virtual_drivers.u2d2_packet_handler
                )

        return self._packet_handler

    @property
    def virtual_drivers(self):
        return self.colloquy.virtual_drivers

    @property
    def lock(self):
        return self._lock

    @property
    def dxl_list(self):
        return self._dxl_list

    @property
    def ever_opened(self):
        """Did an open() on this bus ever succeed this run?

        Asked instead of the port name by everything that wants to know
        whether there are servos to talk to. The name is set by `main.py`
        *before* the port is opened, so a bus whose open() raised has a
        name and no link - which used to be indistinguishable, back when
        a failed open ended the process and the question never came up.
        Now that startup survives one (see colloquy/startup/), a shutdown
        that trusted the name would set off to home five bodies over a bus
        that was never there.

        Not `is_open`, which flickers: `__enter__`/`__exit__` open and
        close the port around each transaction.
        """
        return self._ever_opened

    @property
    def dxls(self):
        return self._dxls

    # The five bodies and the bar: the six that are wired on every
    # installation, in the order somebody reads them on the page.
    BODY_NAMES = ("female1", "female2", "female3", "male1", "male2", "bar")

    @property
    def body_dxls(self):
        """The six always-wired servos, by name. Mirrors deliberately absent.

        Startup iterates this rather than `dxl_list`, which is all nine.
        Nothing drives a mirror yet and the three of them may not be wired
        at all, so nothing may enable torque on one until somebody asks for
        it by hand - "init hardware" on the dxl node is that asking
        (drivers/mirror/). Initialising all nine contradicted that, and an
        unwired mirror then took the whole process down on the first write
        it did not answer (docs/errors/2026-08-27-01.txt).

        Keyed by body name because "dxl_2" is not what somebody reading a
        startup failure needs to be told.
        """
        return {name: self._dxls[name] for name in self.BODY_NAMES}

    @property
    def colloquy(self):
        return self.owner.colloquy

    @property
    def port_name(self):
        return self.com_port.value

    @property
    def com_port(self):
        return self._com_port

    @property
    def is_open(self):
        return self._is_open

    @property
    def port_handler(self):
        return self._port_handler

    @property
    def name(self):
        return "u2d2"

    @handle_error
    def read_1_byte(self, dxl_id, register_address):
        value, dxl_comm_result, dxl_error = self.packet_handler.read1ByteTxRx(
            self.port_handler,
            dxl_id,
            register_address,
        )
        return value, dxl_comm_result, dxl_error

    @handle_error
    def write_1_byte(self, dxl_id, register_address, value):
        dxl_comm_result, dxl_error = self.packet_handler.write1ByteTxRx(
            self.port_handler, dxl_id, register_address, value
        )

        return None, dxl_comm_result, dxl_error

    @handle_error
    def read_4_bytes(self, dxl_id, register_address):
        value, dxl_comm_result, dxl_error = self.packet_handler.read4ByteTxRx(
            self.port_handler,
            dxl_id,
            register_address,
        )
        return value, dxl_comm_result, dxl_error

    @handle_error
    def write_4_bytes(self, dxl_id, register_address, value):
        dxl_comm_result, dxl_error = self.packet_handler.write4ByteTxRx(
            self.port_handler, dxl_id, register_address, value
        )

        return None, dxl_comm_result, dxl_error

    @handle_error
    def _read_2_bytes_at(self, dxl_id, register_address):
        value, dxl_comm_result, dxl_error = self.packet_handler.read2ByteTxRx(
            self.port_handler,
            dxl_id,
            register_address,
        )
        return value, dxl_comm_result, dxl_error

    @handle_error
    def _write_2_bytes_at(self, dxl_id, register_address, value):
        dxl_comm_result, dxl_error = self.packet_handler.write2ByteTxRx(
            self.port_handler, dxl_id, register_address, value
        )

        return None, dxl_comm_result, dxl_error

    def close(self):
        self.port_handler.closePort()
        self._is_open = False

    # --- which lead ---------------------------------------------------------

    @property
    def remembered_port(self):
        """The lead params remember for the next start, or None. Read
        defensively: it is drawn, and params can be edited by hand."""
        try:
            section = self.colloquy.params["u2d2"]
            port = section.get("communication port") if isinstance(section, dict) else None
        except Exception:  # noqa: BLE001 - a render must not raise
            return None
        return port if isinstance(port, str) and port else None

    def _motors_note(self):
        """When the motors are noted unplugged, since when; else None."""
        try:
            motors = self.colloquy.hardware.motors
            if motors.is_plugged_in:
                return None
            return motors.unplugged_at or "an unknown time"
        except Exception:  # noqa: BLE001 - only ever used to word a message
            return None

    def role_of(self, dxl_id):
        """What servo `dxl_id` moves ("female1"), or "dxl <id>"."""
        for role, dxl in self._dxls.items():
            if getattr(dxl, "_id", None) == dxl_id:
                return role
        return f"dxl {dxl_id}"

    def _why_no_port(self):
        """Why the bus has no lead, as a sentence with its steps."""
        unplugged_since = self._motors_note()
        if unplugged_since is not None:
            return Reason(
                "the servo bus was never opened: hardware > motors notes the "
                f"chain as unplugged (since {unplugged_since}), so this start "
                "left it closed. With the chain back on, press 'the motors "
                "are back' on hardware > motors, which opens the bus now, or "
                f"pick the U2D2's lead under {NoServoPort.WHERE}.",
                refusal.motors_unplugged(unplugged_since).steps,
            )
        return Reason(
            "the servo bus was never opened: no lead is named for the U2D2. "
            f"Pick it under {NoServoPort.WHERE} (it is the FTDI device), "
            "which opens the bus now and remembers it for the next start.",
            (refusal.Step("Switch on the servo supply on J7."),)
            + refusal.port_steps(
                None, self._usb_labels(), "the U2D2 (an FTDI device)",
                refusal.U2D2_PICKER, "drivers > u2d2 > com port",
            ),
        )

    @staticmethod
    def _usb_labels():
        try:
            return [board.label for board in boards.detect()]
        except Exception:  # noqa: BLE001 - only ever used to word a refusal
            return []

    def _absent_port(self, error):
        """The refusal for a lead that would not open, if the reason is
        that it is not on this machine; else None (the error stands)."""
        try:
            found = boards.detect()
        except Exception:  # noqa: BLE001
            return None
        if self.port_name in {board.device for board in found}:
            return None
        return ServoPortAbsent(
            f"the U2D2's lead {self.port_name} is not on this computer ({error})",
            refusal.port_steps(
                self.port_name, [board.label for board in found],
                "the U2D2 (an FTDI device)", refusal.U2D2_PICKER,
                "drivers > u2d2 > com port",
            ),
        )

    def use_port(self, com_port):
        """Remember `com_port`, and open the bus on it now."""
        self.colloquy.params["u2d2"]["communication port"] = com_port
        if self._is_open:
            self.close()
        self.com_port.set(com_port)
        self.open()
        return f"the servo bus is open on {com_port}"

    def open_the_servo_bus(self, request=None):
        """Open the bus on the lead already named, or the remembered one."""
        port = self.port_name or self.remembered_port
        if not port:
            raise NoServoPort(self._why_no_port())
        return self.use_port(port)

    def open(self):
        """Open the servo bus. Raises U2D2Error if there is no port to open.

        This used to be a bare `assert self.port_name`, which is the least
        useful exception in the file: no message, and the caller learns
        only that *something* was falsy. It also disappears under
        `python -O`, so a check meant to stop a nameless port being opened
        would have stopped nothing.

        Raising a U2D2Error instead is not cosmetic. Every caller that
        already copes with a servo that will not answer copes with this
        one - `Drivers.disable_torque` catches U2D2Error per servo so one
        dead servo cannot leave the other eight powered, and an
        AssertionError went straight past it.

        An empty name means startup never named a lead: `main.py` skips
        the bus while the motors are noted unplugged (and everything while
        the main PCB is out). `NoServoPort` says which, and where on the
        page the lead is picked - which opens the bus with no restart.

        With no lead named, the remembered one is taken (unless the motors
        are noted unplugged): a test or a press that needs the bus opens it
        itself rather than refusing because startup did not (2026-12-08:
        the laptop's own restart found COM4 still held by the process it
        replaced, and every later press refused).
        """
        if not self.port_name and self._motors_note() is None:
            if self.remembered_port:
                self.com_port.set(self.remembered_port)
        if not self.port_name:
            raise NoServoPort(self._why_no_port())

        if not self.is_simulated:
            self._port_handler = PortHandler(self.port_name)
        else:
            if self._port_handler is not None:
                assert not self._port_handler.is_open
            self._port_handler = self.colloquy.virtual_drivers.u2d2_port_handler(
                self.port_name
            )
        # PortHandler(self.port_name)
        try:
            self.port_handler.setBaudRate(self._baudrate)
        except (serial.SerialException, OSError) as error:
            # Asked only after the failure: open() runs around every
            # transaction that finds the bus closed, and listing the USB
            # bus each time would cost every one of them.
            absent = self._absent_port(error)
            if absent is not None:
                raise absent from error
            raise
        self._is_open = True
        self._ever_opened = True
