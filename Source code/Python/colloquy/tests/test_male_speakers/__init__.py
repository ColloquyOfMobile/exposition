# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_male_speakers/__init__.py

"""`test male speakers`: each male's speaker swept through the band the
microphones hear, on female2's microphone, the two face to face - one
graph per speaker, the big open one and the small enclosed one.

Made 2026-12-18 as a copy of `test male voices` (the sol2 step 'hear
each male on female2's microphone'): no filters are fitted, and the two
males' speakers differ, so before any pitch is fixed it is worth seeing
what each can say. As there, the bodies and the bar are turned **by
hand** and nothing here turns a servo:

- **`light male1`** / **`light male2`** / **`lights off`**: as in `test
  male voices` (this class is that one with its recordings swapped).
- **`male1 has the big open speaker`** / **`male2 ...`**: which is which,
  said once by the person who looked, kept on `test-results`
  (`speakers.py`), so the graphs are named for the speaker on every
  machine.
- **`start the sweep of maleN's speaker on female2's microphone`** and
  the rest: `test teensy`'s sweeps (`test_teensy/frequency_sweep.py`,
  teensy_check 13).
- **`start the five-pitch sweep of ...`** and the rest: the same over
  `frequency_sweep.FIVE_PITCHES` (510-5340 Hz, five pitches), for the sol2
  step after the first sweep.

The two graphs - the last sweep of each male - are drawn on this page and
on the step, titled by his speaker.
"""
from datetime import datetime
from threading import Lock
from time import monotonic

from colloquy.refusal import Reason, Refused, Step
from colloquy.ui import leaves

from ..test_male_voices import LIGHTS_OFF, MALES, TestMaleVoices, light_link
from ..test_teensy.frequency_sweep import FEMALE, FIVE_PITCHES, PITCH_SETS, THIRD_OCTAVES, guide_links
from . import speakers

# How long a read of the speakers' record is trusted: a render asks, and
# each read is two `git show`s.
READ_EVERY = 5.0


def say_link(male):
    return f"{male} has the {speakers.BIG}"


def now():
    """When something is said: local, to the second, sortable."""
    return datetime.now().isoformat(timespec="seconds")


SAY_PRESSES = tuple(say_link(male) for male in MALES)


def sweep_presses(pitches):
    """One set's sweep presses, as `test teensy` names them, in step
    order."""
    return tuple(link for male in MALES for link in guide_links(male, pitches))


SWEEP_PRESSES = sweep_presses(THIRD_OCTAVES)
FIVE_PITCH_PRESSES = sweep_presses(FIVE_PITCHES)
ALL_SWEEP_PRESSES = tuple(link for pitches in PITCH_SETS for link in sweep_presses(pitches))


def speaker_title(said, male):
    """The heading of one male's graph."""
    kind = speakers.kind_of(said, male)
    if kind is None:
        return f"{male}'s speaker (which one not said yet)"
    return f"{kind} ({male})"


class TestMaleSpeakers(TestMaleVoices):
    """Lights, which speaker is whose, and the sweeps; nothing of its own
    runs."""

    GUIDE_PRESSES = (
        *(light_link(male) for male in MALES), LIGHTS_OFF, *SAY_PRESSES, *ALL_SWEEP_PRESSES,
    )

    def __init__(self, owner, teensy):
        super().__init__(owner=owner, teensy=teensy)
        self._read_lock = Lock()
        self._read_at = None
        self._read = None
        self._said_here = None
        for male in MALES:
            self[say_link(male)] = self._sayer(male)

    @property
    def name(self):
        return "test male speakers"

    # --- which speaker is whose -------------------------------------------

    def _branch(self):
        return self._teensy.results_branch

    def said(self):
        """Who has which speaker (`speakers.Said`), or None. Never raises."""
        try:
            with self._read_lock:
                if self._read_at is None or monotonic() - self._read_at > READ_EVERY:
                    local, remote = self._branch().read(speakers.FILE_NAME)
                    self._read = speakers.latest(speakers.parse(local), speakers.parse(remote))
                    self._read_at = monotonic()
                return speakers.latest(self._read, self._said_here)
        except Exception:  # noqa: BLE001 - a render must not raise
            return self._said_here

    def _sayer(self, male):
        def say(request=None):
            return self.say(male)

        return say

    def say(self, big):
        """`big` has the big open speaker, the other the small enclosed
        one: kept here at once, and added to `test-results` and pushed."""
        said = speakers.Said(big, now())
        reply = self._branch().add({speakers.FILE_NAME: speakers.dump(said)}, f"{big} has the {speakers.BIG}")
        if reply.startswith("refused"):
            raise Refused(Reason(
                "git is still adding the previous run",
                (Step("Wait a few seconds for it, then press again."),),
            ))
        self._said_here = said
        return f"{speaker_title(said, 'male1')}, {speaker_title(said, 'male2')} - {reply}"

    def _speakers_reading(self):
        said = self.said()
        if said is None:
            return f"not said yet - press '{say_link('male1')}' or '{say_link('male2')}'"
        return (
            f"male1: {speakers.kind_of(said, 'male1')}, male2: {speakers.kind_of(said, 'male2')} "
            f"(said {said.at.replace('T', ' ')})"
        )

    # --- for a guide's step -------------------------------------------

    def offered_presses(self):
        try:
            teensy = set(self._teensy.offered_presses())
        except Exception:  # noqa: BLE001 - a render must not raise
            return ()
        sweeping = [press for press in ALL_SWEEP_PRESSES if press in teensy]
        if any(press.startswith("stop the ") for press in sweeping):
            return tuple(sweeping)  # the lead is the sweep's
        lights = [light_link(male) for male in MALES] + [LIGHTS_OFF]
        return (*lights, *SAY_PRESSES, *sweeping)

    def press(self, name):
        if name in ALL_SWEEP_PRESSES:
            return self._teensy.press(name)
        if name not in self.GUIDE_PRESSES:
            return f"refused: {name!r} is not offered to a guide"
        return self[name]()

    def readings(self):
        """(label, text) for this page and the step. Never raises."""
        found = [("lights", self._lit_reading() or "dark"), ("speakers", self._speakers_reading())]
        try:
            teensy = self._teensy.readings()
        except Exception as error:  # noqa: BLE001 - a render must not raise
            teensy = [("can talk", f"not read - {error}")]
        prefixes = tuple(
            f"{pitches.prefix}sweep of {male}'s speaker on {FEMALE}'s microphone"
            for pitches in PITCH_SETS for male in MALES
        )
        found += [(label, text) for label, text in teensy
                  if label.startswith(prefixes) or label in ("can talk", "firmware")]
        return found

    def pictures(self, presses=()):
        """Two graphs per set of pitches the step's presses sweep (every
        set when they name none), each male's last sweep, titled by his
        speaker: the big open one first once it is known. Never raises."""
        said = self.said()
        males = list(MALES)
        if said is not None:
            males.sort(key=lambda male: male != said.big)
        sets = [pitches for pitches in PITCH_SETS if set(sweep_presses(pitches)) & set(presses)]
        found = []
        for pitches in sets or PITCH_SETS:
            for male in males:
                try:
                    run = self._teensy.sweep_of(male, pitches).last_run()
                    title = speaker_title(said, male)
                    if pitches.folder:
                        title += f", {pitches.folder}"
                    picture = None if run is None else run.picture(title)
                except Exception:  # noqa: BLE001 - a render must not raise
                    continue
                if picture is not None:
                    found.append((f"{title}, {pitches.prefix}sweep {run.name}", picture))
        return found

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        for label, picture in self.pictures():
            states[label] = leaves.image(path, label, picture)
        return states
