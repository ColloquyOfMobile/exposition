"""Shared fixtures/doubles for the pure-logic unit test suite.

Rules for every test in this suite:
- Never call .start()/.start_command()/.stop_command() on a BaseThread.
- Never construct real U2D2/Arduino/VirtualDrivers/DXL objects, and never
  construct the real Colloquy/Drivers/Female/Male object graph:
  Colloquy() does filesystem I/O at construction (Params.load() reads
  local/params.json), and Female/Male/Drives construction requires a
  working params["drive start values"][<body name>] entry - real
  construction is slow, filesystem/CWD-dependent, and can side-effect-
  spawn a background thread the moment goal_position is written through
  the real virtual DXL chain (VirtualDXL.set() spawns a bare
  threading.Thread when torque is enabled).
- Prefer small hand-built doubles (below) over the real object graph.
- For instance methods on classes that are expensive/impossible to
  construct standalone, call the method **unbound** against a small
  duck-typed double exposing only the attributes the method body
  touches, e.g.:
      fake = SimpleNamespace(
          _dxl_origin=SimpleNamespace(get=lambda: 1000),
          _motion_range=2000,
          dxl=SimpleNamespace(goal_position=SimpleNamespace(write=lambda v: None)),
          _position_memory=None,
      )
      Female.turn_to_max_position(fake)
      assert fake._position_memory == "max"

Gotcha: if you construct a REAL Base/BaseThread subclass with a
stub_factory()-built owner (rather than using the unbound-method
pattern above), Base.__init__ asserts `owner is not self.owners`,
which computes `[self.owner] + self.owner.owners` - so the owner you
pass needs an `.owners` attribute too, or construction raises
AttributeError. stub_factory() defaults `owners=[]` for exactly this
reason; only override it if a test specifically needs a non-empty
ancestor chain.
"""
import contextlib
import faulthandler
import os
import sys
import threading
from types import SimpleNamespace

import matplotlib
import pytest

# Before anything imports pyplot. Several of these tests call the plotting
# helpers under colloquy/tests/test_light_sensor_values/, and matplotlib
# picks a backend on the first figure - TkAgg if tkinter merely imports,
# which then fails at figure creation on a machine whose tk is not fully
# installed. Which test hits it first depends on collection order, so it
# arrives as a mystery failure somewhere else entirely. main.py sets the
# same thing for the neighbouring reason: the plots there are built in
# background threads, and the GUI backends are not thread-safe.
matplotlib.use("Agg")


# --- the slow group: what `--fast` leaves out -------------------------------
#
# Test review, 2026-12-08: the whole suite runs before a commit; while
# working, the module the change is about and then `--fast`. The slow group
# is every test that takes the real `checkouts` (git, ~65 ms a call), plus
# these, each over 0.2 s on its own: a real wait, or a whole board parsed.
# Paths are relative to this folder; no "::" means the whole module.
SLOW = (
    "hardware/test_shields_pinout.py",
    "hardware/test_shields_diagram.py",
    "hardware/test_mega_pinout.py",
    "hardware_tests/test_teensy.py::test_the_tone_pins_are_the_adapters_copper",
    "hardware_tests/test_teensy.py::test_the_pixel_and_sensor_pins_are_the_adapters_copper",
    "hardware_tests/test_light_sensor_results_graph.py::test_no_chart_data_is_serialised_into_the_page",
    "hardware_tests/test_installation_sol2.py::test_nothing_raises_outside_a_repository",
    # Real git, its own repository: ~2.5 s (test review, 2026-12-16).
    "hardware_tests/test_microphone_recording.py::test_a_run_lands_on_its_branch_and_the_checkout_never_moves",
    "ui/test_live.py::test_a_held_command_lock_is_never_waited_on",
    "test_exclusive_port.py::test_the_claim_waits_for_a_port_being_let_go",
)


def pytest_addoption(parser):
    parser.addoption(
        "--fast", action="store_true",
        help="leave out the slow group (real git, real waits, whole boards parsed)",
    )


def is_slow(nodeid, fixturenames=()):
    """`nodeid` as pytest gives it, from the repository root."""
    if "checkouts" in fixturenames:
        return True
    tail = nodeid.replace("\\", "/").split("pytest_tests/", 1)[-1]
    module, _, name = tail.partition("::")
    name = name.split("[", 1)[0]
    return any(
        entry == module or entry == f"{module}::{name}" for entry in SLOW
    )


# --- the ceiling: no test may hang the run -----------------------------------
#
# Test review, 2026-12-16: a new test looped forever (a recorder's loop()
# called until a stop event that a never-started thread never sets) and the
# run sat for 300 s, until the shell gave up, a third of all test time that
# week. The slowest test takes ~4 s. Past CEILING the process prints every
# thread's stack, then the hung test's name last (where `| tail` sees it),
# and exits; under pytest-xdist the worker dies and xdist names the test.
# faulthandler is the backstop for a hang that never lets the timer run.
CEILING = 60
_real_stderr = None


def _hung(nodeid):
    faulthandler.dump_traceback(file=_real_stderr, all_threads=True)
    _real_stderr.write(f"\nHUNG: {nodeid} ran past {CEILING} s (conftest.CEILING)\n")
    _real_stderr.flush()
    os._exit(1)


def pytest_configure(config):
    # A copy of the real stderr, taken while capture is suspended: during a
    # test fd 2 is pytest's capture file, and a dump there dies with it.
    global _real_stderr
    _real_stderr = os.fdopen(os.dup(sys.stderr.fileno()), "w")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    if item.config.getoption("usepdb", False) or _real_stderr is None:
        return (yield)
    timer = threading.Timer(CEILING, _hung, (item.nodeid,))
    timer.daemon = True
    timer.start()
    faulthandler.dump_traceback_later(CEILING + 10, exit=True, file=_real_stderr)
    try:
        return (yield)
    finally:
        timer.cancel()
        faulthandler.cancel_dump_traceback_later()


def pytest_collection_modifyitems(config, items):
    kept, left_out = [], []
    for item in items:
        if item.get_closest_marker("slow") or is_slow(item.nodeid, item.fixturenames):
            item.add_marker(pytest.mark.slow)
            if config.getoption("--fast"):
                left_out.append(item)
                continue
        kept.append(item)
    if left_out:
        config.hook.pytest_deselected(items=left_out)
        items[:] = kept


class FakeDrive:
    """Duck-typed stand-in for colloquy.drivers.drive.Drive - exposes only
    what Drives.which_is_frustated() touches (.value/.is_satisfied/
    .is_frustated/.lock)."""

    def __init__(self, value, satisfaction_lim=30, frustrated_lim=180):
        self.value = value
        self._satisfaction_lim = satisfaction_lim
        self._frustrated_lim = frustrated_lim
        self.lock = contextlib.nullcontext()

    @property
    def is_satisfied(self):
        return self.value < self._satisfaction_lim

    @property
    def is_frustated(self):
        return self.value > self._frustrated_lim


@pytest.fixture
def fake_drive():
    return FakeDrive


class FakeArduino:
    """Duck-typed stand-in for Arduino - supports `with arduino:` and
    `.send(path) -> str`, as used by LightSensor.read()."""

    def __init__(self, response="0"):
        self.response = response
        self.sent_paths = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def send(self, path):
        self.sent_paths.append(path)
        return self.response


@pytest.fixture
def fake_arduino():
    return FakeArduino


def make_stub(**attrs):
    """Build a throwaway SimpleNamespace exposing exactly the given
    attributes - for duck-typed doubles passed to unbound methods, or as
    the `owner` for a real Base/BaseThread subclass under test (see the
    "Gotcha" note above re: the default `owners=[]`)."""
    attrs.setdefault("owners", [])
    return SimpleNamespace(**attrs)


@pytest.fixture
def stub_factory():
    return make_stub
