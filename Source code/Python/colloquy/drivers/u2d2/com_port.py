# -*- coding: utf-8 -*-
# Source code/Python/colloquy/drivers/u2d2/com_port.py

from functools import partial

from colloquy.drivers.arduino import boards
from colloquy.drivers.com_port import SIMULATED_U2D2_PORT, ComPort
from colloquy.ui import leaves


class ComPort(ComPort):
    """Which lead the U2D2 is on.

    `set` only names the port (main.py calls it at startup with the one
    remembered in params). Picking a lead on the page goes through
    `choose`, which remembers it and opens the bus on it at once - so a
    servo can be asked without a restart (2026-11-30: the sol2 guide's
    'check female1' hit a bus that startup had never opened, and the page
    had nowhere to say which lead to open).
    """

    def __init__(self, owner, value=None):
        super().__init__(owner=owner, value=None)
        self._devices = {}

    def set(self, com_port, *args, **kwargs):
        self._value = com_port

    def choose(self, com_port, request=None):
        return self.owner.use_port(com_port)

    @property
    def ports(self):
        """Every lead on this machine, named by its USB bridge (the U2D2
        reads as an FTDI device), and the stand-in where the piece is
        simulated."""
        for name in self._ports:
            self._dict.pop(name, None)

        self._devices = {board.label: board.device for board in boards.detect()}
        if self.is_simulated:
            self._devices[SIMULATED_U2D2_PORT] = SIMULATED_U2D2_PORT

        self._ports = list(self._devices)
        for name, device in self._devices.items():
            self[name] = partial(self.choose, device)
        return self._ports

    @property
    def snapshot_children(self):
        return {name: self[name] for name in self.ports}

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        leaf = leaves.into(states, path)
        leaf("currently", self.value or "not set")
        leaf("remembered for the next start", self.owner.remembered_port or "not set")
        return states
