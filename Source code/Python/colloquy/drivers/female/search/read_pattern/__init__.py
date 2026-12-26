# -*- coding: utf-8 -*-
# ../workspace2/Colloquy/exposition/Source code/Python/colloquy/drivers/female/light_sensor/emulate_read_pattern/__init__.py

from colloquy.base_thread import BaseThread
from colloquy.light_pattern_timing import BIT_DURATION, BITS, CYCLE_DURATION
from threading import Lock
from collections import deque
from time import time
from colloquy.pattern_matching import match
from colloquy.ui import leaves


class ReadPattern(BaseThread):
    def __init__(self, owner):
        super().__init__(owner=owner)
        self._lock = Lock()

        self.sample_rate = 0.01  # nominal seconds between internal samples
        # One bit of the pattern, and how many of them there are - the
        # male's clock, not a number of her own (light_pattern_timing.py).
        # She samples as fast as the Arduino will answer rather than at
        # TJ's 50ms: the binning below is by wall clock, so more samples
        # per bit is only ever a better vote.
        self.step_duration = BIT_DURATION
        self.steps = BITS
        self.max_mismatches = 1  # how many bit-differences we tolerate
        self.detection_cooldown = 2.0  # seconds before reporting same pattern again
        self.offset_substeps = 10  # how many start-time offsets to try per step

        # Samples are timestamped and binned by measured wall-clock time
        # rather than by a fixed samples-per-step count: the thread loop
        # can't actually sustain `sample_rate` exactly (loop overhead, the
        # blocking arduino round-trip), and that drift accumulates enough
        # over one full pattern (steps * step_duration) to desync a
        # fixed-count binning from the real bit boundaries.
        self._buffer_seconds = self.step_duration * (self.steps + 1)
        self.sample_buffer = deque()  # stores (timestamp, 0/1) samples

        self._last_sample_time = 0.0
        self._last_detection_time = 0.0
        self._last_match = None
        self.last_match_time = None

    @property
    def match_validity(self):
        """How long a detection stays current. A match describes what the
        sensor saw over the preceding few seconds, so it goes stale as soon
        as the female (or the bar) has moved on.

        Two burst cycles, not two pattern lengths: a male sends for 2s and
        is then dark for 2.35s, so a match can only be refreshed once every
        4.35s. Expiring sooner than that would blank her answer for most of
        every gap and report "nothing seen" at a male who is transmitting
        perfectly well."""
        return CYCLE_DURATION * 2

    @property
    def last_match(self):
        """The (male, drive) currently being seen, or None. Deliberately not
        a plain attribute holding the last hit forever: a failed attempt
        leaves the previous value untouched, so without this expiry a single
        detection stands as "what she sees" indefinitely - long after she has
        turned away - and anything counting it reads a rising number where
        nothing is happening."""
        if self._last_match is None:
            return None
        if (time() - self.last_match_time) > self.match_validity:
            return None
        return self._last_match

    @property
    def light_sensor(self):
        return self.owner.owner.light_sensor

    @property
    def name(self):
        return f"read pattern {self.owner.owner.name}"

    def loop(self):
        """Sample the sensor, no faster than sample_rate asks.

        BaseThread ticks every 10ms, and sample_rate is 10ms too - so
        this asks for a reading on every single tick. It does not get
        one: each sensor read is a round trip on the one Arduino line,
        about 15ms of it, and with all three females looking at once the
        measured gap between her samples is ~60ms rather than 10. The
        decoder is built for that (it bins by wall clock and tries every
        sub-step offset), which is why this loop asks for more than it
        can have rather than pacing itself - but the margin is thin: 60ms
        is 3.3 samples per 200ms bit where the decoder wants 4.
        """
        now = time()
        if (now - self._last_sample_time) < self.sample_rate:
            return

        state = self.light_sensor.read_as_bool()
        self.sample_buffer.append((now, 1 if state else 0))
        self._last_sample_time = now

        cutoff = now - self._buffer_seconds
        while self.sample_buffer and self.sample_buffer[0][0] < cutoff:
            self.sample_buffer.popleft()

        needed_duration = self.step_duration * self.steps
        span = self.sample_buffer[-1][0] - self.sample_buffer[0][0]
        if span >= needed_duration:
            match = self._try_match()
            if match:
                male, drive = match
                self._last_match = match
                self.last_match_time = now
                if (now - self._last_detection_time) > self.detection_cooldown:
                    self.log(f"Pattern detected: {male} drive={drive}")
                    self._last_detection_time = now

    def setup(self):
        # This object lives as long as the process, so everything below
        # outlives a single run. Start each run from nothing: otherwise the
        # buffer still holds samples from whenever the sensor was last read,
        # and the first seconds report a detection made during an earlier run
        # entirely - minutes or hours ago, possibly against a different male.
        self.sample_buffer.clear()
        self._last_sample_time = 0.0
        self._last_detection_time = 0.0
        self._last_match = None
        self.last_match_time = None

    def setdown(self):
        print(f"Set down {self=}")

    def _try_match(self):
        """The (male, drive) the buffer holds, or None: `pattern_matching.
        match`, the rule `test sound patterns` reads sound by too."""
        return match(
            list(self.sample_buffer),
            self.colloquy.readable_light_patterns,
            step_duration=self.step_duration,
            steps=self.steps,
            offset_substeps=self.offset_substeps,
            max_mismatches=self.max_mismatches,
        )

    @property
    def snapshot_children(self):
        children = {}
        return children

    def _snapshot_if_opened(self, path):
        states = super()._snapshot_if_opened(path)
        if self._last_match is not None:
            male, drive = self._last_match
            seconds_ago = round(time() - self.last_match_time, 1)
            # Shown even once expired, with the difference spelled out: the
            # age alone doesn't tell a reader where the cut-off is.
            expired = "" if self.last_match else ", expired - not what she sees now"
            states["last match"] = leaves.value(
                path,
                "last match",
                f"{male} drive={drive} ({seconds_ago}s ago{expired})",
            )
        return states
