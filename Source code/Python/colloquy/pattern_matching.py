# -*- coding: utf-8 -*-
# Source code/Python/colloquy/pattern_matching.py

"""Which male's pattern a run of on/off samples holds: the decoding half
of the exchange, with no sensor behind it.

Lifted out of `ReadPattern._try_match` (2026-12-18) so the light a female
reads and the sound `test sound patterns` hears are read by the same rule:
a female does not care whether a 1 was a lit ring or a sung pitch, and a
second copy would drift from the first.

Pure: (seconds, 0 or 1) samples in, `(male, drive)` or None out.
"""
from bisect import bisect_left

from colloquy.light_pattern_timing import BIT_DURATION, BITS

# How many bit-differences are tolerated.
MAX_MISMATCHES = 1
# How many start-time offsets are tried inside one bit.
OFFSET_SUBSTEPS = 10


def match(samples, patterns, step_duration=BIT_DURATION, steps=BITS,
          offset_substeps=OFFSET_SUBSTEPS, max_mismatches=MAX_MISMATCHES, rotations=True):
    """The `(male, drive)` whose pattern the last `steps` bits of
    `samples` hold, or None.

    `samples`: (seconds, 0 or 1), oldest first. `patterns`: {male: {drive:
    bits}}, as `Colloquy.readable_light_patterns` gives them.

    `rotations=False` compares each pattern only as sent, first bit first:
    for a listener that waits for the silence to frame a whole burst
    rather than one that may start mid-burst. Otherwise a burst's start
    after the gap already reads as a rotated pattern (`test sound
    patterns`, 2026-12-18: a ringing note's first 1s after the silence
    read as O, 0.75 s into every burst).

    Tries different start-time offsets (rather than sample-count offsets,
    which drift out of sync with real bit boundaries once a loop can't keep
    its rate exactly), bins each candidate's samples by majority vote per
    step, then compares with every pattern and every rotation.
    """
    if not samples:
        return None
    timestamps = [t for t, _bit in samples]
    bits = [bit for _t, bit in samples]
    t_end = timestamps[-1]
    needed_duration = step_duration * steps
    sub_step = step_duration / offset_substeps

    # For each start-time offset inside one step (handles unknown alignment)
    for offset_index in range(offset_substeps):
        t0 = t_end - needed_duration - offset_index * sub_step

        candidate = []
        for i in range(steps):
            bin_start = t0 + i * step_duration
            bin_end = bin_start + step_duration
            lo = bisect_left(timestamps, bin_start)
            hi = bisect_left(timestamps, bin_end)
            if hi <= lo:
                candidate = None
                break
            bin_bits = bits[lo:hi]
            avg = sum(bin_bits) / len(bin_bits)
            candidate.append(1 if avg > 0.5 else 0)

        if candidate is None:
            continue

        # Compare the candidate with every pattern a male can actually send,
        # and all rotations. The gap between bursts is what really settles
        # the phase - a window that straddles the silence reads dark where
        # the pattern says lit and fails - but she can still start sampling
        # mid-burst, and the patterns carry no start marker of their own
        # (all six open on the same 1,1,0,0), so every rotation is still
        # worth testing. TJ covers the same ground one alignment per tick
        # through his circular buffer.
        for male, by_drive in patterns.items():
            for drive, ref in by_drive.items():
                ref_list = list(ref)
                for rot in range(steps if rotations else 1):
                    rotated = ref_list if rot == 0 else ref_list[-rot:] + ref_list[:-rot]
                    mismatches = sum(1 for a, b in zip(candidate, rotated) if a != b)
                    if mismatches <= max_mismatches:
                        return (male, drive)

    return None
