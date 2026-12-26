# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/test_male_speakers/speakers.py

"""Which male has which speaker: a fact about the room, said by the
person who looked, kept in git. Pure.

The two males have different speakers, a big open one and a small
enclosed one. Nothing in the repository said which is which (2026-12-18),
so `test male speakers` asks: `male1 has the big open speaker` or
`male2 ...`, and the other has the small enclosed one.

It is kept as `male speakers.json` on the `test-results` branch, beside
the sweeps it labels, written by `ResultsBranch` (plumbing: never the
running branch, so the laptop does not restart for it). Two copies meet
there as everywhere else on such a branch - the local one and origin's -
and the later `said at` wins. Read defensively: anybody can push to it.
"""
import json
from collections.abc import Mapping
from typing import Final, NamedTuple

FILE_NAME: Final = "male speakers.json"
BIG: Final = "big open speaker"
SMALL: Final = "small enclosed speaker"
MALES: Final = ("male1", "male2")


class Said(NamedTuple):
    big: str        # the male with the big open speaker
    at: str         # ISO time, sorts as text


def other(male: str) -> str:
    return MALES[1] if male == MALES[0] else MALES[0]


def kind_of(said: Said | None, male: str) -> str | None:
    """`BIG` or `SMALL` for this male, or None while nobody has said."""
    if said is None:
        return None
    return BIG if said.big == male else SMALL


def parse(text: str | None) -> Said | None:
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, Mapping):
        return None
    big, at = data.get(BIG), data.get("said at")
    if big not in MALES or not isinstance(at, str):
        return None
    return Said(big, at)


def dump(said: Said) -> str:
    return json.dumps(
        {BIG: said.big, SMALL: other(said.big), "said at": said.at}, indent=2, sort_keys=True,
    ) + "\n"


def latest(*copies: Said | None) -> Said | None:
    """The copy said last, or None when none says anything."""
    found = [said for said in copies if said is not None]
    return max(found, key=lambda said: said.at) if found else None
