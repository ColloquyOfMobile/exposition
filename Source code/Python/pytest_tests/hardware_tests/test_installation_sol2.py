"""`installation PCB solution 2`: the steps, the record, and the branch it
is shared on.

The git half runs against a real, throwaway origin in tmp_path: plumbing
is easy to get subtly wrong, and only git can say a commit is right. No
port is opened and nothing is started.
"""
import re
import shutil
import subprocess

import pytest

from colloquy.repository.git import Git
from colloquy.tests.installation_sol2 import InstallationSol2, progress, shared, steps


# --- the steps -----------------------------------------------------------


def test_every_key_is_unique_and_the_first_checks_the_present_state():
    assert len(set(steps.KEYS)) == len(steps.KEYS)
    assert steps.KEYS[0] == "check the present state"
    assert steps.KEYS[-1] == "firmware 5"


def test_every_body_is_plugged_in_by_a_step_of_its_own():
    for body in ("female1", "female2", "female3"):
        assert f"plug in {body}" in steps.KEYS
    for body in ("male1", "male2"):
        assert f"mount and plug in {body}" in steps.KEYS


def test_first_power_offers_both_inputs_before_the_shared_checks():
    guide = node()
    while guide._current().key != "power the bare backplane":
        guide.done_current()
    step_html = guide._current()._snapshot_if_opened(())["what to do"]["html"]
    assert where_you_left_off(guide) == step_html
    warning = step_html.index("Never 12 V into")
    screw = step_html.index('<details name="rack-input" open>')
    jack = step_html.index('<details name="rack-input">')
    checks = step_html.index("With the bare backplane powered")
    assert warning < screw < jack < checks
    assert "J6 screw terminal" in step_html[screw:jack]
    assert "J2 board-mounted DC jack" in step_html[jack:checks]
    assert "4.75-5.25 V" in step_html[checks:]


def test_the_j7_lead_is_metered_with_the_u2d2_unpowered():
    """Pin 3 is the U2D2's data line: with its USB in it may sit at a logic
    level nobody has documented, so "nothing on pin 3" would read as a
    fault. What the step looks for is the servo supply on the data line
    (2026-11-27)."""
    text = dict((s.key, s.text) for s in steps.STEPS)["servo supply through J7"]
    assert "**the U2D2's USB out**" in text
    assert "pin 3 to pin 1: **not 12 V**" in text
    assert "nothing on pin 3" not in text


def test_the_amplifier_limit_quoted_is_the_recorded_one():
    from colloquy.params import DEFAULTS

    limit = DEFAULTS["audio"]["amplifier max supply volts"]
    assert f"{limit:.1f} V maximum" in steps.NEVER_12V_ON_J2


def test_every_link_points_at_a_tree_path():
    for step in steps.STEPS:
        for target in re.findall(r"\]\((/app/[^)]*)\)", step.text):
            assert " " not in target, target


# --- the record ----------------------------------------------------------


def test_a_record_round_trips_and_is_ascii():
    record = {"a": progress.Entry(True, "2026-11-24T10:00:00", "câble réparé", "2026-11-24T10:01:00")}
    text = progress.dump(record)

    assert text.isascii()
    assert progress.parse(text) == record


def test_nonsense_reads_as_an_empty_record():
    assert progress.parse("") == {}
    assert progress.parse("not json") == {}
    assert progress.parse('{"steps": []}') == {}
    assert progress.parse('{"steps": {"a": 3, "b": {"done": "yes"}}}') == {"b": progress.Entry()}


def test_the_later_word_wins_half_by_half():
    ticked = progress.mark({}, "a", True, "2026-11-24T10:00:00")
    noted = progress.annotate({}, "a", "loose screw", "2026-11-24T09:00:00")
    unticked = progress.mark({}, "a", False, "2026-11-24T11:00:00")

    merged = progress.merge(ticked, noted)
    assert merged["a"].done and merged["a"].note == "loose screw"
    merged = progress.merge(merged, unticked)
    assert not merged["a"].done and merged["a"].note == "loose screw"
    # Order of the copies does not matter.
    assert progress.merge(unticked, noted, ticked) == merged


def test_the_next_step_is_the_first_not_done():
    record = progress.mark({}, steps.KEYS[0], True, "2026-11-24T10:00:00")
    assert progress.next_step(record, steps.KEYS) == steps.KEYS[1]
    assert progress.next_step({}, steps.KEYS) == steps.KEYS[0]


# --- the branch ----------------------------------------------------------


def git(folder, *args):
    return subprocess.run(
        ("git", *args), cwd=folder, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture(scope="session")
def _checkouts_template(tmp_path_factory):
    """Built once: seven git calls at ~65 ms each, which every test that
    needs checkouts paid again (test review, 2026-12-08)."""
    root = tmp_path_factory.mktemp("sol2 checkouts")
    origin = root / "origin.git"
    git(root, "init", "--bare", "--quiet", str(origin))
    for name in ("laptop", "bench"):
        folder = root / name
        git(root, "clone", "--quiet", str(origin), str(folder))
        git(folder, "config", "user.name", "test")
        git(folder, "config", "user.email", "test@example.invalid")
    return root


@pytest.fixture
def checkouts(tmp_path, _checkouts_template):
    """A bare origin and two clones: the laptop and the bench."""
    origin = tmp_path / "origin.git"
    shutil.copytree(_checkouts_template / "origin.git", origin)
    folders = []
    for name in ("laptop", "bench"):
        folder = tmp_path / name
        shutil.copytree(_checkouts_template / name, folder)
        # Point the copy at its own origin, not the template's. The config
        # file writes a backslash doubled.
        config = folder / ".git" / "config"
        def quoted(path):
            return str(path).replace("\\", "\\\\")
        text = config.read_text(encoding="utf-8")
        assert quoted(_checkouts_template / "origin.git") in text
        config.write_text(
            text.replace(quoted(_checkouts_template / "origin.git"), quoted(origin)),
            encoding="utf-8",
        )
        folders.append(folder)
    return origin, folders[0], folders[1]


def test_the_laptop_pushes_and_the_bench_reads_it(checkouts):
    _, laptop_folder, bench_folder = checkouts
    laptop = shared.SharedRecord(git=Git(laptop_folder), writer=True)
    bench = shared.SharedRecord(git=Git(bench_folder), writer=False)

    record = progress.mark({}, "check the present state", True, "2026-11-24T10:00:00")
    report = laptop.publish(record, "'check the present state' done")
    assert report.startswith("recorded and pushed"), report

    git(bench_folder, "fetch", "--quiet")
    assert bench.read()["check the present state"].done
    assert "as on origin" in bench.where()
    # The laptop's checkout was never touched: no branch moved, nothing dirty.
    assert git(laptop_folder, "status", "--porcelain") == ""
    assert git(laptop_folder, "log", "--oneline", "-1", shared.BRANCH).endswith(
        "Installation sol2: 'check the present state' done"
    )


def test_a_reader_cannot_write(checkouts):
    _, _, bench_folder = checkouts
    bench = shared.SharedRecord(git=Git(bench_folder), writer=False)

    assert bench.write({}, "x").startswith("refused")


def test_a_rejected_push_is_merged_and_pushed_again(checkouts):
    origin, laptop_folder, bench_folder = checkouts
    first = shared.SharedRecord(git=Git(laptop_folder), writer=True)
    first.publish(progress.mark({}, "a", True, "2026-11-24T10:00:00"), "a")

    # Another writer (an older laptop clone) pushes a note meanwhile.
    other = shared.SharedRecord(git=Git(bench_folder), writer=True)
    git(bench_folder, "fetch", "--quiet")
    other.publish(progress.annotate({}, "b", "broken wire", "2026-11-24T10:05:00"), "b")

    report = first.publish(progress.mark({}, "c", True, "2026-11-24T10:10:00"), "c")
    assert report.startswith("recorded and pushed"), report

    text = git(origin, "show", f"{shared.BRANCH}:{progress.FILE_NAME}")
    record = progress.parse(text)
    assert record["a"].done and record["c"].done and record["b"].note == "broken wire"


def test_an_unchanged_record_makes_no_commit(checkouts):
    _, laptop_folder, _ = checkouts
    laptop = shared.SharedRecord(git=Git(laptop_folder), writer=True)
    record = progress.mark({}, "a", True, "2026-11-24T10:00:00")
    laptop.publish(record, "a")
    before = git(laptop_folder, "rev-parse", shared.BRANCH)

    assert "nothing new" in laptop.publish(record, "a again")
    assert git(laptop_folder, "rev-parse", shared.BRANCH) == before


def test_offline_the_record_stays_on_the_laptop(checkouts, tmp_path):
    _, laptop_folder, _ = checkouts
    git(laptop_folder, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
    laptop = shared.SharedRecord(git=Git(laptop_folder), writer=True)

    report = laptop.publish(progress.mark({}, "a", True, "2026-11-24T10:00:00"), "a")

    assert report.startswith("recorded on this laptop, not pushed")
    assert laptop.read()["a"].done
    assert "not pushed yet" in laptop.where()


def test_nothing_raises_outside_a_repository(tmp_path):
    record = shared.SharedRecord(git=Git(tmp_path), writer=True)

    assert record.read() == {}
    assert record.publish({}, "x").startswith("not recorded")
    assert "nothing on origin" in record.where()


# --- the page ------------------------------------------------------------


class FakeShared:
    def __init__(self, writer=True):
        self.is_writer = writer
        self.record = {}
        self.report = None
        self.written = []

    def read(self):
        return self.record

    def where(self):
        return "here"

    def write(self, record, summary):
        self.record = record
        self.written.append(summary)


def node(writer=True):
    from pathlib import Path
    from types import SimpleNamespace

    owner = SimpleNamespace(
        owners=[], name="manual tests", is_simulated=True, path=Path("tests/manual tests")
    )
    return InstallationSol2(owner=owner, shared=FakeShared(writer))


FIRST = "01 check the present state"


def where_you_left_off(guide):
    return guide._snapshot_if_opened(())["where you left off"]["html"]


def test_the_guide_opens_on_the_first_step_not_done():
    guide = node()
    states = guide._snapshot_if_opened(())

    assert states["progress"]["value"] == f"0 of {len(steps.KEYS)} steps done"
    assert FIRST in where_you_left_off(guide)
    assert "done: next step" in guide.snapshot_children
    # Read first, press after: the step is drawn above its button.
    keys = list(states)
    assert keys.index("where you left off") < keys.index("done: next step") < keys.index("steps")


def test_done_goes_on_to_the_next_step_and_back_one_returns():
    guide = node()

    guide.done_current()
    assert guide.shared.record["check the present state"].done
    assert "02 record the configuration" in where_you_left_off(guide)
    table = guide._snapshot_if_opened(())["steps"]["html"]
    assert "&#10003;</td><td><a href='/app/tests/manual%20tests/installation%20PCB%20solution%202/all%20steps/01%20check" in table
    assert "&#8594;</td><td><a" in table and "<strong>02 record the configuration</strong>" in table

    guide.back_one()
    assert FIRST in where_you_left_off(guide)


def test_the_note_box_writes_the_current_steps_note():
    guide = node()
    guide.save("Cable broken between the microphone and the female1 base\r\n")

    assert guide.shared.record["check the present state"].note == (
        "Cable broken between the microphone and the female1 base"
    )


def test_a_step_page_ticks_unticks_and_then_points_on():
    guide = node()
    step = guide["all steps"][FIRST]

    assert "done" in step.snapshot_children
    step.done()
    assert "not done after all" in step.snapshot_children
    go_on = step._snapshot_if_opened(())["go on"]["html"]
    assert "02%20record%20the%20configuration" in go_on and "resume where you left off" in go_on
    step.undo()
    assert not guide.shared.record["check the present state"].done
    assert "editor" in step._snapshot_if_opened(())["note"]


def test_when_every_step_is_done_the_guide_says_so():
    guide = node()
    for key in steps.KEYS:
        guide.shared.record = progress.mark(guide.shared.record, key, True, "2026-11-24T10:00:00")

    assert "Every step is done" in where_you_left_off(guide)
    assert "done: next step" not in guide.snapshot_children
    assert guide.done_current() == "every step is done"


def test_elsewhere_the_page_is_read_only():
    guide = node(writer=False)
    step = guide["all steps"][FIRST]

    assert step.snapshot_children == {}
    assert "value" in step._snapshot_if_opened(())["note"]
    assert "done: next step" not in guide.snapshot_children
    assert "fetch the record" in guide.snapshot_children


def test_every_picture_is_well_formed_svg():
    from xml.dom import minidom

    from colloquy.tests.installation_sol2 import pictures

    for key in pictures.PICTURES:
        assert key in steps.KEYS, key
        minidom.parseString("<r>" + pictures.picture(key) + "</r>")
    assert pictures.picture("firmware 5") == ""


def test_a_press_is_shown_at_once_and_pushed_by_the_worker(checkouts):
    _, laptop_folder, _ = checkouts
    laptop = shared.SharedRecord(git=Git(laptop_folder), writer=True)

    assert laptop.write(progress.mark({}, "a", True, "2026-11-24T10:00:00"), "a") is None
    assert laptop.read()["a"].done
    laptop._worker.join(30)

    assert laptop.report.startswith("recorded and pushed"), laptop.report
    assert "as on origin" in laptop.where()


class FakeTeensy:
    """`test teensy` as the guide sees it: presses and readings."""

    def __init__(self):
        self.pressed = []

    def offered_presses(self):
        return ("start", "ask the board")

    def press(self, name):
        self.pressed.append(name)

    def readings(self):
        return [("can talk", "yes"), ("check: answers", "ok - teensy_check 1")]


def guide_beside(teensy, writer=True):
    """A guide whose group holds a `test teensy`, at the mounted-rack step."""
    from pathlib import Path

    class Group(dict):
        owners = []
        name = "manual tests"
        is_simulated = True
        path = Path("tests/manual tests")

    guide = InstallationSol2(owner=Group({"test teensy": teensy}), shared=FakeShared(writer))
    at = "2026-11-27T10:00:00"
    record = {}
    for key in steps.KEYS[: steps.KEYS.index("power up the mounted rack")]:
        record = progress.mark(record, key, True, at)
    guide.shared.record = record
    return guide


def test_the_mounted_rack_step_carries_the_teensy_check():
    """2026-11-27, the note on 'power up the mounted rack': the step said
    to run the Teensy test and only linked to it. Its presses and
    readings are on the step now, and on the guide while it is current."""
    teensy = FakeTeensy()
    guide = guide_beside(teensy)

    children = guide.snapshot_children
    assert "test teensy: start" in children
    assert "test teensy: ask the board" in children
    # Offered only when the test offers them.
    assert "test teensy: the tone LEDs lit 1 to 5" not in children
    states = guide._snapshot_if_opened(())
    assert states["test teensy: can talk"]["value"] == "yes"

    guide["test teensy: start"]()
    assert teensy.pressed == ["start"]

    step = next(n for n in guide._nodes if n.key == "power up the mounted rack")
    assert "test teensy: start" in step.snapshot_children
    assert "test teensy: check: answers" in step._snapshot_if_opened(())
    step["test teensy: ask the board"]()
    assert teensy.pressed == ["start", "ask the board"]


def test_a_step_without_its_tool_beside_it_still_renders():
    guide = node()
    step = next(n for n in guide._nodes if n.key == "power up the mounted rack")

    assert "test teensy: start" not in step.snapshot_children
    assert step._snapshot_if_opened(())["what to do"]
    assert step["test teensy: start"]().startswith("refused")


def test_every_tool_named_by_a_step_has_its_presses_listed():
    from colloquy.tests.installation_sol2 import TOOL_PRESSES

    for step in steps.STEPS:
        if step.tool:
            assert step.tool in TOOL_PRESSES, step.key


def test_every_press_a_step_names_is_one_its_tool_offers():
    from colloquy.tests.installation_sol2 import TOOL_PRESSES

    for step in steps.STEPS:
        for press in step.presses:
            assert press in TOOL_PRESSES[step.tool], (step.key, press)


def test_the_two_females_are_compared_once_both_are_checked():
    """2026-11-30, the note on 'check female1': female1's strip stayed dark,
    female2 was plugged in, and a step sets the two side by side."""
    compare = steps.KEYS.index(steps.COMPARE_FEMALES)
    assert steps.KEYS[compare - 1] == steps.BACK_IN_THE_RACK
    assert steps.KEYS[compare + 1] == "plug in female3"
    step = steps.STEPS[compare]
    for body in ("female1", "female2"):
        assert f"light {body}'s NeoPixels" in step.presses
        assert f"hold {body}'s data line high" in step.presses
    assert len(step.presses) == len(set(step.presses))


def test_the_harness_swap_is_safe_on_the_copper():
    """The compare step swaps female1's and female2's harnesses: their
    connectors must carry the same roles, pin for pin, and the NeoPixel and
    GND pins it meters must be the ones it names."""
    import json
    from pathlib import Path

    circuit = Path(steps.__file__).resolve().parents[5] / (
        "CAD/KiCad/proposed-solutions/shields/backplane/circuit.json"
    )
    parts = {c["ref"]: c for c in json.loads(circuit.read_text(encoding="utf-8"))["components"]}

    def roles(ref, body):
        return {pin: net.replace(body + "/", "") for pin, net in parts[ref]["pins"].items()}

    (first, first_j), (second, second_j) = steps.FEMALE_CONNECTORS[:2]
    assert roles(first_j, first) == roles(second_j, second)
    pins = parts[first_j]["pins"]
    assert pins[str(steps.DSUB_NEOPIXEL_PIN)] == f"{first}/neopixel"
    assert pins[str(steps.DSUB_GND_PIN)] == "GND"
    assert pins[str(steps.DSUB_PHOTOSENSOR_PIN)] == f"{first}/photosensor"
    assert pins[str(steps.DSUB_5V_PIN)] == "+5V"
    # The load the check step tells a person to take off, and that it is
    # not fitted (2026-12-03: it held the sensors' output near 0 V).
    assert parts["RP1"]["pins"]["1"] == f"{first}/photosensor"
    assert parts["RP1"]["pins"]["2"] == "AGND"
    assert parts["RP1"]["value"] == "DNP"
    assert parts["RP1"]["assembly"] == "dnp"


def test_each_female_is_checked_right_after_she_is_plugged_in():
    """2026-11-30, the note on 'plug in female1': servo, NeoPixels and light
    sensor checked on female1 before the next body goes in."""
    for body in ("female1", "female2", "female3"):
        plugged = steps.KEYS.index(f"plug in {body}")
        assert steps.KEYS[plugged + 1] == f"check {body}"
        step = steps.STEPS[plugged + 1]
        assert f"(/app/drivers/u2d2/{body})" in step.text
        assert f"light {body}'s NeoPixels" in step.presses
        assert f"hold {body}'s data line high" in step.presses
        assert f"light the next pixel of {body} alone" in step.presses
        assert not any(
            body not in press
            for press in step.presses
            if press.startswith(("light ", "hold "))
        )


def test_the_males_are_set_to_origin_and_blinked_once_both_are_plugged_in():
    """2026-12-08: male1 and male2 mounted and plugged in together (servo,
    body strip and bar ring each), so the next step sets their origins and
    blinks and sways them together, before the bar."""
    from colloquy.tests.test_males_together import SET_ORIGINS, TestMalesTogether

    last_mounted = steps.KEYS.index("mount and plug in male2")
    assert steps.KEYS[last_mounted + 1 : last_mounted + 3] == (
        steps.MALES_TOGETHER, "the bar",
    )
    step = steps.STEPS[last_mounted + 1]
    assert step.tool == "test males together"
    assert f"test males together: {SET_ORIGINS}" in step.text
    assert "test males together: start" in step.text
    assert "older than 8" in step.text
    assert set(TestMalesTogether.GUIDE_PRESSES) >= {SET_ORIGINS, "start", "stop"}


def test_a_check_step_carries_only_its_own_presses():
    from types import SimpleNamespace

    from colloquy.tests.installation_sol2 import StepNode

    owner = SimpleNamespace(owners=[], name="all steps")
    number = steps.KEYS.index("check female1") + 1
    step = StepNode(owner=owner, number=number, step=steps.STEPS[number - 1])

    assert "test teensy: light female1's NeoPixels" in step.tool_commands
    assert "test teensy: light female2's NeoPixels" not in step.tool_commands
    assert "test teensy: start" not in step.tool_commands

    rack = steps.KEYS.index("power up the mounted rack") + 1
    rack_step = StepNode(owner=owner, number=rack, step=steps.STEPS[rack - 1])
    assert "test teensy: start" in rack_step.tool_commands
    assert "test teensy: read the light sensors" not in rack_step.tool_commands


def test_the_teensy_refuses_a_press_it_does_not_offer_a_guide():
    from types import SimpleNamespace

    from colloquy.tests.test_teensy import TestTeensy

    fake = SimpleNamespace(GUIDE_PRESSES=TestTeensy.GUIDE_PRESSES)
    assert TestTeensy.press(fake, "flash firmware").startswith("refused")


def test_its_group_page_renders_with_it_in():
    """The group asks every test whether it is running (2026-11-24: the
    guide had no `is_started`, and opening `manual tests` stopped the
    server)."""
    from types import SimpleNamespace

    from colloquy.tests.group import TestGroup

    group = TestGroup(
        owner=SimpleNamespace(owners=[], name="tests", is_simulated=True),
        name="manual tests",
        summary="...",
    )
    group.fill([InstallationSol2(owner=group, shared=FakeShared())])

    states = group._snapshot_if_opened(("tests", "manual tests"))

    assert "running now" not in states


def test_the_board_plot_is_the_backplane_as_it_is_now():
    """`export_backplane_front.py` writes the plot and its points with the
    `.kicad_pcb`'s digest; a board changed since is a stale plot. Re-run
    the generator (it needs KiCad)."""
    import json

    from colloquy.hardware.pcb_files.gerbers import REPO_FOLDER, digest
    from colloquy.tests.installation_sol2 import pictures

    record = json.loads((pictures.HARDWARE / "backplane-front.json").read_text(encoding="utf-8"))
    assert (pictures.HARDWARE / "backplane-front.svg").is_file()
    assert record["source sha256"] == digest(REPO_FOLDER / record["source"]), (
        "backplane.kicad_pcb changed: run `py export_backplane_front.py`"
    )


def test_every_board_view_names_parts_that_are_on_the_board():
    from colloquy.tests.installation_sol2 import pictures

    parts = pictures._plot()["parts"]
    for key, make in pictures.BOARD_VIEWS.items():
        assert key in steps.KEYS, key
        drawn = make()
        assert pictures.PLOT_URL in drawn, key
    for refs, _ in (
        pictures.POWER_ROW_MARKS + pictures.POWER_LEDS + pictures.TONE_LEDS + pictures.NOT_HERE
    ):
        assert refs in parts, refs


def test_the_power_row_is_where_the_silkscreen_says():
    """The 2026-11-24 mix-up: MEGA 5V's test pin is TPUSB in the power row,
    and TP32 is a bare pad beside JP1, the AGND-GND bond."""
    from colloquy.tests.installation_sol2 import pictures

    parts = pictures._plot()["parts"]
    assert parts["TPUSB"]["pin"] and parts["TP34"]["pin"]
    assert not parts["TP32"]["pin"]
    assert "**`5V`, `12V`, `USB`, `GND`**" in steps.POWER_ROW


def test_the_j6_holes_named_in_the_guide_are_the_copper_s():
    """J6 has no silkscreen, so the guide's table is the only marking: rows
    top then bottom as the front is seen, columns from the power row
    towards the board's edge. 2026-11-26: the jack was not to hand, and a
    screw terminal went in J6 with a RED and a BLACK wire."""
    from colloquy.tests.installation_sol2 import pictures

    holes = pictures._plot()["parts"]["J6"]["holes"]
    rows = sorted({y for _, y, _ in holes})
    columns = sorted({x for x, _, _ in holes})
    power_row = pictures._plot()["parts"]["TP34"]["box"][0]
    assert all(x > power_row for x in columns), "J6 is right of the power row"
    by_place = {(x, y): net for x, y, net in holes}
    assert tuple(tuple(by_place[x, y] for x in columns) for y in rows) == steps.J6_ROWS


def test_the_screw_terminal_step_comes_before_the_first_power():
    assert steps.KEYS.index("solder the screw terminal at J6") + 1 == steps.KEYS.index(
        "power the bare backplane"
    )


# --- failed, and the bench (2026-11-30: 'check female2' failed and the
# backplane went to the bench) ---------------------------------------------


def test_a_failed_step_is_stored_and_merged_with_the_done_half():
    record = progress.mark({}, "check female2", False, "2026-11-30T14:00:00", failed=True)
    entry = record["check female2"]
    assert entry.failed and not entry.done

    again = progress.parse(progress.dump(record))
    assert again == record
    # A later 'not done after all' clears it; an earlier 'done' does not.
    later = progress.mark({}, "check female2", False, "2026-11-30T15:00:00")
    earlier = progress.mark({}, "check female2", True, "2026-11-30T13:00:00")
    assert not progress.merge(record, later)["check female2"].failed
    assert progress.merge(earlier, record)["check female2"].failed


def test_a_record_without_failures_is_written_as_before():
    record = progress.mark({}, "check female1", True, "2026-11-30T13:54:00")
    assert '"failed"' not in progress.dump(record)


def test_the_guide_goes_on_past_a_failed_step():
    guide = node()
    record = {}
    for key in steps.KEYS[: steps.KEYS.index("check female2")]:
        record = progress.mark(record, key, True, "2026-11-30T13:00:00")
    guide.shared.record = record

    assert guide._current().key == "check female2"
    guide["failed: next step"]()

    assert guide.shared.record["check female2"].failed
    assert guide._current().key == "take the backplane to the bench"
    states = guide._snapshot_if_opened(())
    assert states["failed"]["value"] == "check female2"
    assert "&#10007;" in states["steps"]["html"]

    step = next(n for n in guide._nodes if n.key == "check female2")
    assert "not done after all" in step.snapshot_children
    assert "failed" not in step.snapshot_children
    step["not done after all"]()
    assert guide._current().key == "check female2"


def test_the_laptop_and_the_bench_write_and_nothing_else(monkeypatch):
    from colloquy import machines

    for host, writes in (
        (machines.INSTALLATION, True),
        (machines.BENCH, True),
        ("ANOTHER-PC", False),
    ):
        monkeypatch.setattr(machines, "hostname", lambda host=host: host)
        assert shared.SharedRecord(git=object()).is_writer is writes, host


def test_the_bench_steps_come_after_the_failed_check_and_lead_back():
    keys = steps.KEYS
    start = keys.index("take the backplane to the bench")
    assert keys[start - 1] == "check female2"
    bench = [s.key for s in steps.STEPS if s.phase == steps.BENCH]
    assert bench == list(keys[start : start + len(bench)])
    assert bench[-1] == steps.BACK_IN_THE_RACK
    assert "not done after all" in steps.STEPS[keys.index(steps.BACK_IN_THE_RACK)].text
    from colloquy.tests.installation_sol2 import TOOL_PRESSES

    for step in steps.STEPS:
        if step.phase == steps.BENCH:
            for press in step.presses:
                assert press in TOOL_PRESSES[step.tool], (step.key, press)


def test_the_harness_comes_to_the_bench_after_the_backplane_is_cleared():
    """2026-11-30: a known strip on J5 lit every pixel, so the next bench
    step brings female1's harness and base board, before going back."""
    keys = steps.KEYS
    at = keys.index(steps.HARNESS_ON_THE_BENCH)
    assert keys[at + 1] == steps.WIDER_PULSE
    assert keys[at + 2] == steps.RECORD_SENSORS
    assert keys[at + 3] == steps.TAKE_OFF_FIRST_LOAD
    assert keys[at + 4] == steps.TAKE_OFF_THE_OTHER_LOADS
    assert keys[at + 5] == steps.BACK_IN_THE_RACK
    assert keys.index("bench: a strip on the connector") < at


def test_the_photosensor_loads_named_are_the_copper_s():
    """2026-12-03: the 10 K loads held the sensors near 0 V and come off,
    female1's first. Each female's load is on her line, the beep the step
    asks for lands on the pad it names (the lower one), and the board's
    printed names sit where the step says: above their own parts, RP1's
    above and to the right, so the `RP7` under RP1 is the next row's."""
    import json
    from pathlib import Path

    from colloquy.tests.installation_sol2 import pictures

    circuit = Path(steps.__file__).resolve().parents[5] / (
        "CAD/KiCad/proposed-solutions/shields/backplane/circuit.json"
    )
    copper = {c["ref"]: c for c in json.loads(circuit.read_text(encoding="utf-8"))["components"]}
    plot = pictures._plot()["parts"]
    for body, connector in steps.FEMALE_CONNECTORS:
        ref = steps.PHOTOSENSOR_LOADS[body]
        assert copper[ref]["pins"] == {"1": f"{body}/photosensor", "2": "AGND"}
        # The beeps the steps ask for: J5 and J1 (A-J3's pin roles differ).
        if connector in ("J5", "J1"):
            assert copper[connector]["pins"][str(steps.DSUB_PHOTOSENSOR_PIN)] == f"{body}/photosensor"
        lower = max(plot[ref]["holes"], key=lambda hole: hole[1])
        assert lower[2] == f"{body}{{slash}}photosensor"

    places = {ref: plot[ref]["box"] for ref in steps.ALL_LOADS}
    rows = sorted({box[1] for box in places.values()})
    assert len(rows) == 2
    top = sorted((box[0], ref) for ref, box in places.items() if box[1] == rows[0])
    bottom = sorted((box[0], ref) for ref, box in places.items() if box[1] == rows[1])
    assert tuple(ref for _, ref in top) == steps.TOP_ROW
    assert tuple(ref for _, ref in bottom) == steps.ALL_LOADS[len(steps.TOP_ROW):]
    first, below = steps.ALL_LOADS[0], steps.ALL_LOADS[len(steps.TOP_ROW)]
    assert top[0][1] == first, "RP1 is the top row's left end"
    assert places[below][0] == places[first][0], "RP7 is right under RP1"
    for ref in steps.ALL_LOADS:
        x, y = plot[ref]["label"]
        assert y < places[ref][1], f"{ref}'s name is printed above it"
    assert plot[first]["label"][0] > places[first][0], "RP1's name sits to its right"
    # The printed RP7 lies between RP1 and RP7.
    assert places[first][3] < plot[below]["label"][1] < places[below][1]


def test_the_torn_rp4_pad_is_checked_where_its_line_matters():
    """2026-12-03: RP4's pad and track were torn off taking it out. Its
    front track is a stub to the via where male1's sensor A changes layers,
    so male1's step checks that line, on the pins the copper gives it."""
    import json
    import re
    from pathlib import Path

    root = Path(steps.__file__).resolve().parents[5]
    backplane = root / "CAD/KiCad/proposed-solutions/shields/backplane"
    copper = {
        c["ref"]: c
        for c in json.loads((backplane / "circuit.json").read_text(encoding="utf-8"))["components"]
    }
    body, sensor, connector, pin = steps.DAMAGED_LINE
    line = f"{body}/photosensor/{sensor}"
    assert copper[steps.DAMAGED_LOAD]["pins"]["1"] == line
    assert copper[steps.DAMAGED_LOAD]["assembly"] == "dnp"
    pins = copper[connector]["pins"]
    assert pins[str(pin)] == line
    assert pins[str(steps.A_J3_5V_PIN)] == "+5V"
    assert pins[str(steps.A_J3_GND_PIN)] == "GND"
    assert copper["A1"]["pins"]["A8"] == line

    # The only front copper on the line is RP4's stub to the junction via.
    pcb = (backplane / "backplane.kicad_pcb").read_text(encoding="utf-8")
    net = re.search(rf'\n\t\(net (\d+) "{body}{{slash}}photosensor{{slash}}{sensor}"\)', pcb).group(1)
    front = re.findall(
        r'\(segment\s*\(start [-\d.]+ [-\d.]+\)\s*\(end [-\d.]+ [-\d.]+\)\s*\(width [\d.]+\)\s*'
        rf'\(layer "F\.Cu"\)\s*\(net {net}\)',
        pcb,
    )
    assert len(front) == 1

    step = steps.STEPS[steps.KEYS.index(f"mount and plug in {body}")]
    assert f"`{connector}` pin {pin}" in step.text and f"light sensor {body} {sensor}" in step.text
    assert step.tool == "test teensy" and step.presses == ("read the light sensors",)
    other = steps.STEPS[steps.KEYS.index("mount and plug in male2")]
    assert steps.DAMAGED_LOAD not in other.text and not other.tool


def test_the_series_resistors_bridged_are_the_copper_s():
    """2026-12-08: stray pixels with the three females blinking; the 330 R
    in series with every NeoPixel line comes off, bridged. The step's
    column, order, pad sides, printed names and the pull-downs it says to
    leave are the copper's, and it comes before the males are plugged."""
    import json
    from pathlib import Path

    from colloquy.tests.installation_sol2 import pictures

    circuit = Path(steps.__file__).resolve().parents[5] / (
        "CAD/KiCad/proposed-solutions/shields/backplane/circuit.json"
    )
    copper = {c["ref"]: c for c in json.loads(circuit.read_text(encoding="utf-8"))["components"]}
    plot = pictures._plot()["parts"]
    lines = {
        "female1": "female1/neopixel", "female2": "female2/neopixel",
        "female3": "female3/neopixel", "male1": "male1/neopixel",
        "male2": "male2/neopixel", "male1's bar ring": "male1/bar neopixel",
        "male2's bar ring": "male2/bar neopixel",
    }
    for (ref, body), pull_down in zip(steps.SERIES_RESISTORS.items(), steps.PULL_DOWNS):
        line = lines[body]
        assert copper[ref]["pins"] == {"1": f"{line}/driven", "2": line}
        assert copper[ref]["value"] == "330R"
        assert copper[pull_down]["pins"] == {"1": f"{line}/driven", "2": "GND"}
        left, right = sorted(plot[ref]["holes"])
        assert right[2] == line.replace("/", "{slash}"), f"{ref}'s right pad is the connector's"
        box = plot[ref]["box"]
        assert box[1] == box[3], f"{ref} lies flat"
        assert plot[pull_down]["box"][0] == plot[pull_down]["box"][2], f"{pull_down} stands"
        assert plot[pull_down]["box"][0] > box[2], f"{pull_down} is right of {ref}"
        assert plot[ref]["label"][0] > box[2] and plot[ref]["label"][1] == box[1]
    rows = [plot[ref]["box"] for ref in steps.SERIES_RESISTORS]
    assert len({box[0] for box in rows}) == 1, "one column"
    assert [box[1] for box in rows] == sorted(box[1] for box in rows), "RN1 at the top"
    assert {rows[i + 1][1] - rows[i][1] for i in range(len(rows) - 1)} == {5.0}
    assert rows[0][0] > plot["A1"]["box"][2], "right of the computing slot"
    for body, connector in steps.FEMALE_CONNECTORS[:2]:
        assert copper[connector]["pins"][str(steps.DSUB_NEOPIXEL_PIN)] == lines[body]

    keys = steps.KEYS
    bridge = keys.index(steps.BRIDGE_THE_SERIES_RESISTORS)
    assert keys[bridge - 1] == "blink the females and turn them to origin"
    assert bridge < keys.index("mount and plug in male1")
    step = steps.STEPS[bridge]
    assert "`J5` pin 13 (female1) to `RN1`'s **right** pad" in step.text
    assert "`J1` pin 13 (female2) to `RN2`'s **right** pad" in step.text
    # The real board beside it: the seven ringed with whose each is, the
    # pull-downs marked to keep.
    drawn = pictures.picture(steps.BRIDGE_THE_SERIES_RESISTORS)
    assert pictures.PLOT_URL in drawn
    assert "RN1 female1" in drawn and "RN7 male2 bar" in drawn
    assert "RND1-RND7, standing - keep" in drawn


def test_the_first_load_step_rings_rp1_and_marks_its_neighbours():
    from colloquy.tests.installation_sol2 import TOOL_PRESSES, pictures

    step = steps.STEPS[steps.KEYS.index(steps.TAKE_OFF_FIRST_LOAD)]
    assert "**female1's alone first** (`RP1`)" in step.text
    assert "`J5` pin 5" in step.text and "**lower** pad" in step.text
    assert set(step.presses) <= set(TOOL_PRESSES[step.tool])
    drawn = pictures.picture(steps.TAKE_OFF_FIRST_LOAD)
    assert "RP1: off" in drawn and pictures.PLOT_URL in drawn
    assert drawn.count(">no</text>") == 2
    assert "RP2 and RP7: silent" in drawn


def test_the_light_sensor_recording_step_carries_the_recorder():
    """2026-12-03: the sensors stuck at 16 get three minutes of reads,
    female1 first, from the step itself."""
    from colloquy.tests.test_teensy import TestTeensy

    step = steps.STEPS[steps.KEYS.index(steps.RECORD_SENSORS)]
    assert step.tool == "test teensy"
    assert set(step.presses) <= set(TestTeensy.GUIDE_PRESSES)
    assert "start recording the light sensors" in step.presses
    assert "stop recording the light sensors" in step.presses
    assert "**female1 first**, then female2" in step.text
    assert steps.RECORDINGS in step.text
    assert "record%20the%20light%20sensors/recordings" in steps.RECORDINGS


def test_the_wider_pulse_step_asks_for_the_firmware_that_sends_it():
    """2026-12-01: past 1.5 m a strip lit its first pixel only; the step
    after the harness checks teensy_check's longer pulses."""
    from colloquy.tests.test_teensy import sketch

    step = steps.STEPS[steps.KEYS.index(steps.WIDER_PULSE)]
    assert f"firmware={sketch.firmware_version()}" in step.text
    assert sketch._define("T0H_NS") in step.text.replace(" ns", "")


def test_the_female_base_sockets_named_on_the_bench_are_its_copper():
    from colloquy.hardware.electronics import harness

    board = {c.ref: c.pins for c in harness.read("female base")}
    roles = {
        steps.FEMALE_BASE_NEOPIXEL_JST: "/neopixel input",
        steps.FEMALE_BASE_PHOTOSENSOR_JST: "/photo sensor output",
    }
    for ref, signal in roles.items():
        pins = board[ref]
        assert pins[str(steps.FEMALE_BASE_JST_PINS["GND"])] == "GND"
        assert pins[str(steps.FEMALE_BASE_JST_PINS["5V"])] == "/5V"
        assert pins[str(steps.FEMALE_BASE_JST_PINS["signal"])] == signal


def test_female3_is_plugged_in_through_center():
    """2026-12-03: 'plug in female3' named only `A-J3`, but her signals
    reach her through `center` on the bar, which has to be plugged in too."""
    from colloquy.hardware.electronics import harness

    center = {c.ref: c for c in harness.read("center")}
    named = (steps.CENTER_FROM_A, steps.CENTER_TO_FEMALE3,
             steps.CENTER_SERVO_TAP, *steps.CENTER_LATER)
    for ref, label in named:
        assert center[ref].label == label, ref

    # Everything on her cable comes from A: B only shares a spare with her.
    from_a = set(center[steps.CENTER_FROM_A[0]].pins.values())
    for pin, net in center[steps.CENTER_TO_FEMALE3[0]].pins.items():
        assert harness._is_spare(net) or net in from_a, (pin, net)

    step = steps.STEPS[steps.KEYS.index("plug in female3")]
    for ref, _ in (steps.CENTER_FROM_A, steps.CENTER_TO_FEMALE3):
        assert f"`center` `{ref}`" in step.text
    for body, ref in (("male1", "J4"), ("male2", "J7")):
        step = steps.STEPS[steps.KEYS.index(f"mount and plug in {body}")]
        assert f"`center` `{ref}`" in step.text


def test_the_rack_cables_swap_sides_between_the_backplane_and_center():
    """What 'plug in female3' and its picture warn about, on both boards'
    copper: A left of B at the rack, right of B on center, both on a
    bottom edge, and both of center's the same kind of socket."""
    from colloquy.hardware.electronics import harness
    from colloquy.tests.installation_sol2 import pictures

    rack = pictures._plot()["parts"]
    assert rack["A-J3"]["box"][0] < rack["B-J4"]["box"][0]
    assert rack["A-J3"]["box"][1] == rack["B-J4"]["box"][1]

    boxes = harness.pad_boxes("center")
    a, b = boxes[steps.CENTER_FROM_A[0]], boxes[steps.CENTER_LATER[0][0]]
    _, _, _, bottom = harness.edges("center")
    assert a[0] > b[0]
    assert bottom - a[3] < 20 and bottom - b[3] < 20
    kinds = {c.ref: c.kind for c in harness.read("center")}
    assert kinds[steps.CENTER_FROM_A[0]] == kinds[steps.CENTER_LATER[0][0]] == "DSUB-15 female"
    assert any(words == "Center" for words, _, _ in harness.silkscreen("center"))

    for key in ("plug in female3", "mount and plug in male1", "mount and plug in male2"):
        svg = pictures.PICTURES[key]()
        assert "<script" not in svg, key
        assert "swap sides" in steps.STEPS[steps.KEYS.index(key)].text, key
    # The new rack cable rides a dot; male2 plugs no rack cable.
    for key in ("plug in female3", "mount and plug in male1"):
        assert "<animateMotion" in pictures.PICTURES[key](), key


def test_each_center_picture_marks_only_its_own_steps_plugs_as_new():
    """female3: A-J3, J3, J1. male1: B-J4, J6, J4. male2: J7. Earlier
    ones are in already, later ones not yet - the steps' own order."""
    from colloquy.tests.installation_sol2 import pictures

    a, out_f3 = steps.CENTER_FROM_A[0], steps.CENTER_TO_FEMALE3[0]
    (b, _), (out_m1, _), (out_m2, _) = steps.CENTER_LATER
    order = ("female3", "male1", "male2")
    new = {"female3": {"A-J3", a, out_f3}, "male1": {"B-J4", b, out_m1}, "male2": {out_m2}}
    keys = [steps.KEYS.index(k) for k in
            ("plug in female3", "mount and plug in male1", "mount and plug in male2")]
    assert keys == sorted(keys)
    for body in order:
        plan = pictures._center_plan(body)
        assert {k for k, v in plan.items() if v == "now"} == new[body], body
        for other in order:
            want = "now" if other == body else (
                "in" if order.index(other) < order.index(body) else "later")
            assert all(plan[k] == want for k in new[other]), (body, other)


def test_the_translator_pins_named_on_the_bench_are_the_adapters_copper():
    import json
    from pathlib import Path

    circuit = Path(steps.__file__).resolve().parents[5] / (
        "CAD/KiCad/proposed-solutions/shields/teensy-adapter/circuit.json"
    )
    parts = {c["ref"]: c for c in json.loads(circuit.read_text(encoding="utf-8"))["components"]}
    pins = parts["U2"]["pins"]

    from colloquy.tests.test_teensy import sketch

    for number, (body, (pin_in, pin_out)) in enumerate(steps.U2_NEOPIXEL_CHANNELS.items()):
        assert pins[str(pin_out)] == f"{body}/neopixel/driven"
        assert pins[str(pin_in)] == f"gpio/{sketch.pixel_pins()[number]}"
    assert pins[str(steps.U2_SUPPLY_PIN)] == "VIN_USB"


def test_switching_step_stops_a_test_the_step_started():
    """2026-12-10: females, males and the bar swaying on after `done`.
    Every way of changing step stops what is running beside the guide; a
    tool without `leave_the_step` (test teensy) is left alone."""
    from pathlib import Path

    class Running:
        def __init__(self):
            self.left = []

        def leave_the_step(self, why):
            self.left.append(why)

    class Group(dict):
        owners = []
        name = "manual tests"
        is_simulated = True
        path = Path("tests/manual tests")

    tools = {
        "test females together": Running(),
        "test males together": Running(),
        "test bar origin": Running(),
    }
    teensy = FakeTeensy()
    guide = InstallationSol2(
        owner=Group(tools, **{"test teensy": teensy}), shared=FakeShared()
    )

    guide.done_current()
    guide.fail_current()
    guide.back_one()
    guide._nodes[0].undo()
    for tool in tools.values():
        assert len(tool.left) == 4
        assert tool.left[0] == "the guide left 'check the present state'"
    assert teensy.pressed == []
    # A note is not a change of step.
    guide.save("a note")
    assert all(len(tool.left) == 4 for tool in tools.values())
