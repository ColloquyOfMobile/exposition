# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/installation_sol2/__init__.py

"""`installation PCB solution 2`: the new PCB put in, a step at a time.

A manual test in the plainest sense: the person does every step and is
the instrument for every check, and the page keeps the list, the order,
what each step must show, and what was found. Sol2 is the shields
backplane with the Teensy adapter (see `steps.py` for what that leaves
for firmware 5).

**The guide's own page is "resume where you left off".** It shows the
first step not done - its picture, what to do, its note - with `done:
next step` beside it. A tree command re-renders the node it was pressed
on (`ui/tree.update`), and that is exactly what makes `done` go on: the
guide re-drawn after the press shows the step after. Below it, the whole
list, ticked. Every step also has a page of its own under `all steps`,
for going back to one; once done, it links on to the step after.

**The record is shared.** Each `done`, `failed`, `not done after all`
and note is committed and pushed by the Colloquy laptop or the bench to a
branch of its own, so every checkout shows the same progress; elsewhere
the page is read only. `failed` is a step tried and given up on for now:
the guide goes on past it, and the list marks it with a cross.
`shared.py` says why it is a branch of its own and how it is written.

A plain `Base`, not a `BaseThread`: there is nothing to start, and a
started node under `tests` would hold off the laptop's automatic restart
for as long as it ran (`Repository.threads_in_the_way`).
"""
from html import escape
from urllib.parse import quote

from colloquy.base import Base
from colloquy.markdown_document import render_markdown
from colloquy.ui import leaves

from ..test_females_together import ADD_LOG, TestFemalesTogether
from ..test_males_together import TestMalesTogether
from ..test_bar_origin import TestBarOrigin
from ..test_male_voices import TestMaleVoices
from ..test_male_speakers import TestMaleSpeakers
from ..test_sound_patterns import TestSoundPatterns
from ..test_teensy import TestTeensy
from . import pictures, progress, steps
from .shared import SharedRecord, now

# What a step's `tool` may offer, by the test's name. Fixed here because a
# node's dispatch is filled in `__init__`, before the tests beside the
# guide are in their group.
TOOL_PRESSES = {
    "test teensy": TestTeensy.GUIDE_PRESSES,
    "test females together": TestFemalesTogether.GUIDE_PRESSES,
    "test males together": TestMalesTogether.GUIDE_PRESSES,
    "test bar origin": TestBarOrigin.GUIDE_PRESSES,
    "test male voices": TestMaleVoices.GUIDE_PRESSES,
    "test male speakers": TestMaleSpeakers.GUIDE_PRESSES,
    "test sound patterns": TestSoundPatterns.GUIDE_PRESSES,
}


def _press_name(tool, press):
    return f"{tool}: {press}"


def _when(at):
    return at.replace("T", " ")


def _status(entry):
    if entry.done:
        return f"done ({_when(entry.done_at)})"
    if entry.failed:
        return f"FAILED ({_when(entry.done_at)})"
    return "not done"


def _href(node):
    """The page of a node, as the console addresses it."""
    try:
        return "/app/" + quote(node.path.as_posix())
    except Exception:  # noqa: BLE001 - a link must not stop a render
        return "#"


def _step_html(number, step, entry):
    """Title, picture and instructions of one step, as one block."""
    title = f"{number:02d} {escape(step.key)}"
    if entry.done:
        status = "&#10003; " + escape(_status(entry))
    elif entry.failed:
        status = "&#10007; " + escape(_status(entry)) + " - " + escape(step.phase)
    else:
        status = escape(step.phase)
    return (
        f"<h3>{title}</h3><p><em>{status}</em></p>"
        f"{render_markdown(step.before_picture) if step.before_picture else ''}"
        f"{pictures.picture(step.key)}"
        f"{render_markdown(step.text)}"
    )


class StepNode(Base):
    """One step: what to do, whether it is done, and the note."""

    def __init__(self, owner, number, step):
        super().__init__(owner=owner)
        self._number = number
        self._step = step
        self["done"] = self.done
        self["failed"] = self.fail
        self["not done after all"] = self.undo
        self["save"] = self.save
        self.tool_commands = {
            _press_name(step.tool, press): self._forward(press)
            for press in TOOL_PRESSES.get(step.tool, ())
            if not step.presses or press in step.presses
        }
        for name, command in self.tool_commands.items():
            self[name] = command

    @property
    def name(self):
        return f"{self._number:02d} {self._step.key}"

    # --- the test the step carries ------------------------------------

    def _tool(self):
        """The test named by the step's `tool`, or None."""
        if not self._step.tool:
            return None
        try:
            return self._guide.owner[self._step.tool]
        except Exception:  # noqa: BLE001 - a render must not raise
            return None

    def _forward(self, press):
        def command(request=None):
            tool = self._tool()
            if tool is None:
                return f"refused: {self._step.tool} is not beside this guide"
            if press == ADD_LOG:
                return self.add_the_log(tool)
            return tool.press(press)

        return command

    def add_the_log(self, tool):
        """The tool's log appended to this step's note: the note is what
        travels from the laptop through git, so a run nobody else saw can
        be read where the step is being fixed."""
        try:
            log = tool.log_text()
        except Exception as error:  # noqa: BLE001
            log = f"(the log could not be read: {error!r})"
        note = self._entry().note
        added = f"{self._step.tool} log, {now().replace('T', ' ')}:\n{log}"
        return self.save(f"{note}\n\n{added}" if note else added)

    def tool_children(self):
        """The tool's presses that make sense now, under this step's names."""
        tool = self._tool()
        if tool is None:
            return {}
        try:
            offered = tool.offered_presses()
        except Exception:  # noqa: BLE001 - a render must not raise
            return {}
        return {
            name: command
            for name, command in self.tool_commands.items()
            if name.split(": ", 1)[1] in offered
        }

    def tool_readings(self, states, path):
        """The tool's readings, each prefixed by its name."""
        tool = self._tool()
        if tool is None:
            return
        leaf = leaves.into(states, path)
        try:
            found = tool.readings()
        except Exception as error:  # noqa: BLE001 - a render must not raise
            found = [("readings", f"could not be read - {error}")]
        for label, text in found:
            leaf(_press_name(self._step.tool, label), text)
        # Pictures the tool has for this step's presses (the light sensor
        # recording's graphs), drawn under its readings.
        try:
            pictures = tool.pictures(self._step.presses) if hasattr(tool, "pictures") else ()
        except Exception:  # noqa: BLE001 - a render must not raise
            pictures = ()
        for label, picture in pictures:
            key = _press_name(self._step.tool, label)
            states[key] = leaves.image(path, key, picture)

    @property
    def key(self):
        return self._step.key

    @property
    def number(self):
        return self._number

    @property
    def step(self):
        return self._step

    @property
    def _guide(self):
        return self.owner.owner

    @property
    def _shared(self):
        return self._guide.shared

    def _entry(self):
        return self._shared.read().get(self.key, progress.Entry())

    def done(self, request=None):
        return self._guide.mark(self.key, True)

    def fail(self, request=None):
        return self._guide.mark(self.key, False, failed=True)

    def undo(self, request=None):
        return self._guide.mark(self.key, False)

    def save(self, content):
        return self._guide.annotate(self.key, content)

    @property
    def snapshot_children(self):
        # The tool's presses run a test, not the record: offered everywhere.
        children = self.tool_children()
        if not self._shared.is_writer:
            return children
        entry = self._entry()
        if entry.done or entry.failed:
            children["not done after all"] = self.undo
        else:
            children["done"] = self.done
            children["failed"] = self.fail
        return children

    def _snapshot_if_opened(self, path):
        # Read first, buttons after: the children (`done`) are drawn in
        # the order they are put in.
        children = super()._snapshot_if_opened(path)
        states = {}
        entry = self._entry()
        states["what to do"] = leaves.html(
            path, "what to do", _step_html(self._number, self._step, entry)
        )
        self.tool_readings(states, path)
        if self._shared.is_writer:
            states["note"] = leaves.editor(path, "note", entry.note)
        else:
            leaves.into(states, path)("note", entry.note or "none")
        states.update(children)
        if entry.done or entry.failed:
            states["go on"] = leaves.html(path, "go on", self._guide.go_on_html())
        return states


class AllSteps(Base):
    """Every step's own page, in order. Here so the guide's page can draw
    the list once, ticked, instead of a second time as bare links."""

    def __init__(self, owner, nodes):
        super().__init__(owner=owner)
        self._nodes = nodes
        for node in nodes:
            self[node.name] = node

    @property
    def name(self):
        return "all steps"

    @property
    def snapshot_children(self):
        return {node.name: node for node in self._nodes}

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        states["steps"] = leaves.html(path, "steps", self.owner.table_html())
        return states


class InstallationSol2(Base):
    """The guide: where you left off, then every step, ticked."""

    def __init__(self, owner, shared=None):
        super().__init__(owner=owner)
        self.shared = shared if shared is not None else SharedRecord()
        self._nodes = []
        self._all = AllSteps(owner=self, nodes=self._nodes)
        for number, step in enumerate(steps.STEPS, start=1):
            node = StepNode(owner=self._all, number=number, step=step)
            self._nodes.append(node)
            self._all[node.name] = node
        self[self._all.name] = self._all
        self["done: next step"] = self.done_current
        self["failed: next step"] = self.fail_current
        self["back one step"] = self.back_one
        self["save"] = self.save
        self["push the record now"] = self.push_now
        self["fetch the record"] = self.fetch
        # The current step's tool presses, pressed from "where you left
        # off": each forwards to the step that carries it.
        for node in self._nodes:
            for name, command in node.tool_commands.items():
                if name not in self:
                    self[name] = command

    @property
    def name(self):
        return "installation PCB solution 2"

    # Its group lists which of its tests are running (`TestGroup`), and
    # asks every one. A guide never runs: there is nothing to start.
    is_started = False

    # --- the record ----------------------------------------------------

    def _current(self, record=None):
        """The node of the first step not done, or None when all are."""
        record = self.shared.read() if record is None else record
        key = progress.next_step(record, steps.KEYS)
        return None if key is None else self._nodes[steps.KEYS.index(key)]

    def mark(self, key, done, failed=False):
        # Every change of step comes through here (`done`, `failed`, `back
        # one step`, `not done after all`): a sway left running would go on
        # under a step that says nothing of it.
        self.stop_the_running_tools(f"the guide left '{key}'")
        record = progress.mark(self.shared.read(), key, done, now(), failed=failed)
        what = "failed" if failed else "done" if done else "not done after all"
        return self.shared.write(record, f"'{key}' {what}")

    def stop_the_running_tools(self, why):
        """Stop every test beside the guide that a step started with
        `start` and that is still running (`test females together`, `test
        males together`, `test bar origin`). Never raises: the step is
        still marked."""
        for name in TOOL_PRESSES:
            try:
                tool = self.owner[name]
            except Exception:  # noqa: BLE001 - not beside this guide
                continue
            leave = getattr(tool, "leave_the_step", None)
            if leave is None:
                continue
            try:
                leave(why)
            except Exception:  # noqa: BLE001
                pass

    def annotate(self, key, content):
        text = (content or "").replace("\r\n", "\n").strip()
        record = progress.annotate(self.shared.read(), key, text, now())
        return self.shared.write(record, f"note on '{key}'")

    # --- presses -------------------------------------------------------

    def done_current(self, request=None):
        current = self._current()
        if current is None:
            return "every step is done"
        return self.mark(current.key, True)

    def fail_current(self, request=None):
        """The current step tried and given up on for now: the guide goes
        on to the next, and the step stays marked until `not done after
        all` on its own page."""
        current = self._current()
        if current is None:
            return "every step is done"
        return self.mark(current.key, False, failed=True)

    def back_one(self, request=None):
        """Untick the step before the current one, which brings it back as
        the current step: for a `done` pressed too soon."""
        record = self.shared.read()
        current = self._current(record)
        index = len(self._nodes) if current is None else current.number - 1
        for node in reversed(self._nodes[:index]):
            entry = record.get(node.key, progress.Entry())
            if entry.done or entry.failed:
                return self.mark(node.key, False)
        return "nothing before this step is done"

    def save(self, content):
        current = self._current()
        if current is None:
            return "every step is done - open the step under 'all steps' to change its note"
        return self.annotate(current.key, content)

    def push_now(self, request=None):
        return self.shared.push_now()

    def fetch(self, request=None):
        return self.shared.fetch()

    # --- drawing -------------------------------------------------------

    def table_html(self):
        record = self.shared.read()
        current = self._current(record)
        rows = []
        phase = None
        for node in self._nodes:
            if node.step.phase != phase:
                phase = node.step.phase
                rows.append(f"<tr><th colspan='3'>{escape(phase)}</th></tr>")
            entry = record.get(node.key, progress.Entry())
            if entry.done:
                mark = "&#10003;"
            elif entry.failed:
                mark = "&#10007;"
            elif node is current:
                mark = "&#8594;"
            else:
                mark = ""
            name = escape(node.name)
            if node is current:
                name = f"<strong>{name}</strong>"
            note = f"<span title='{escape(entry.note)}'>&#9998;</span>" if entry.note else ""
            rows.append(
                f"<tr><td>{mark}</td><td><a href='{_href(node)}'>{name}</a></td>"
                f"<td>{note}</td></tr>"
            )
        return "<table>" + "".join(rows) + "</table>"

    def go_on_html(self):
        current = self._current()
        guide = f"<a href='{_href(self)}'>resume where you left off</a>"
        if current is None:
            return f"<p>Every step is done. {guide}.</p>"
        return (
            f"<p>Next: <a href='{_href(current)}'>{escape(current.name)}</a> "
            f"&#183; {guide}</p>"
        )

    @property
    def snapshot_children(self):
        children = {}
        current = self._current()
        if current is not None:
            children.update(current.tool_children())
        if self.shared.is_writer:
            if current is not None:
                children["done: next step"] = self.done_current
                children["failed: next step"] = self.fail_current
            children["back one step"] = self.back_one
        children[self._all.name] = self._all
        if self.shared.is_writer:
            children["push the record now"] = self.push_now
        else:
            children["fetch the record"] = self.fetch
        return children

    def _snapshot_if_opened(self, path):
        children = super()._snapshot_if_opened(path)
        states = {}
        leaf = leaves.into(states, path)
        record = self.shared.read()
        current = self._current(record)
        done = sum(1 for key in steps.KEYS if record.get(key, progress.Entry()).done)
        failed = [key for key in steps.KEYS if record.get(key, progress.Entry()).failed]
        leaf("progress", f"{done} of {len(steps.KEYS)} steps done")
        if failed:
            leaf("failed", ", ".join(failed))
        leaf("record", self.shared.where())
        if self.shared.report:
            leaf("last write", self.shared.report)

        if current is None:
            states["where you left off"] = leaves.html(
                path, "where you left off", "<p>&#10003; Every step is done.</p>"
            )
        else:
            entry = record.get(current.key, progress.Entry())
            states["where you left off"] = leaves.html(
                path, "where you left off", _step_html(current.number, current.step, entry)
            )
            current.tool_readings(states, path)
            if self.shared.is_writer:
                states["note"] = leaves.editor(path, "note", entry.note)
            elif entry.note:
                leaf("note", entry.note)
        states.update(children)
        states["steps"] = leaves.html(path, "steps", self.table_html())
        return states
