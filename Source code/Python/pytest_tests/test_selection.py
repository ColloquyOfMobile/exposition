"""What `--fast` leaves out, and that the parallel run stays available.

See conftest.py's SLOW and AGENTS.md's "Which tests, when".
"""
import re
from pathlib import Path

import conftest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def test_every_slow_entry_still_names_a_test_that_exists():
    for entry in conftest.SLOW:
        module, _, name = entry.partition("::")
        path = HERE / module
        assert path.is_file(), entry
        if name:
            assert re.search(rf"^def {re.escape(name)}\(", path.read_text(encoding="utf-8"), re.M), entry


def test_a_listed_module_or_test_is_slow_and_its_neighbours_are_not():
    prefix = "Source code/Python/pytest_tests/"
    assert conftest.is_slow(prefix + "hardware/test_shields_pinout.py::test_anything")
    assert conftest.is_slow(prefix + "ui/test_live.py::test_a_held_command_lock_is_never_waited_on")
    assert not conftest.is_slow(prefix + "ui/test_live.py::test_the_stream_sends_the_tree_the_page_would_draw")
    assert not conftest.is_slow(prefix + "hardware/test_shields_pinout_other.py::test_x")


def test_a_parametrised_test_is_matched_by_its_name():
    nodeid = "Source code/Python/pytest_tests/ui/test_live.py::test_a_held_command_lock_is_never_waited_on[1]"
    assert conftest.is_slow(nodeid)


def test_a_test_on_real_git_checkouts_is_slow_wherever_it_is():
    assert conftest.is_slow("x/pytest_tests/test_new.py::test_y", fixturenames=("tmp_path", "checkouts"))
    assert not conftest.is_slow("x/pytest_tests/test_new.py::test_y", fixturenames=("tmp_path",))


def test_the_parallel_runner_is_a_listed_dependency():
    """`py -m pytest -n 4` is how the whole suite runs (pytest-xdist)."""
    assert "pytest-xdist" in (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").split()
