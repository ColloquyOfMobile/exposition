from colloquy.base_thread import BaseThread
from datetime import datetime
from colloquy.utils import timelap_to_string

from time import time
from ..utils import (
    read_and_store,
    post_process,
    plot_as_svg,
    plot_duration_histogram_as_svg,
    plot_counts_as_svg,
)
from colloquy.ui import leaves


class TestWithFemaleMaleAndBarMoving(BaseThread):
    uses_the_servo_bus = True  # holds the bus for its run (BaseThread.run)

    scenario_names = ("female-male-and-bar-moving-test",)
    def __init__(self, owner, result_folder, test_duration):
        super().__init__(owner=owner)

        self._start_time = None
        self._timelap = None
        self._duration = test_duration  # test running 'self._duration' seconds

        self._sensors_read = tuple(
            female.light_sensor.read for female in self.drivers.females
        )

        self._dir_path = result_folder / self.name
        if not self._dir_path.exists():
            self._dir_path.mkdir()

        self._file_path = None
        self._file = None

    @property
    def name(self):
        duration = timelap_to_string(self._duration)
        return f"test with female male and bar moving for {duration}"

    @property
    def duration(self):
        return self._duration

    def run(self):
        now = datetime.now()
        self._file_path = (
            self._dir_path
            / f"{now.year}_{now.month:02}_{now.day:02}_{now.hour:02}h_{now.minute:02}min_{now.second:02}s.csv"
        )
        run_with = self._file = self._file_path.open("a")
        super().run(run_with=run_with)

        if self._started_by is None:
            self.plot()

    def setup(self):
        self._file.write("seconds, female1, female2, female3" + "\n")
        self._start_time = time()

        self.drivers.bar.move_male1_in_front_of_female1_and_wait()

        self.drivers.male1.neopixels.ring.on()
        self.drivers.female1.turn_back_and_forth.start(started_by=self)
        self.drivers.male1.turn_back_and_forth.start(started_by=self)
        self.drivers.bar.turn_back_and_forth_around_f1.start(started_by=self)

    def setdown(self):
        self._start_time = None
        self.drivers.female1.turn_back_and_forth.stop()
        self.drivers.male1.turn_back_and_forth.stop()
        self.drivers.male1.neopixels.ring.off()
        self.drivers.bar.turn_back_and_forth_around_f1.stop()

    def loop(self):
        return read_and_store(
            start_time=self._start_time,
            sensors_read=self._sensors_read,
            file=self._file,
            stop=self.stop,
            duration=self._duration,
        )
        # timestamp = time() - self._start_time
        # value = self.drivers.female1.light_sensor.read()
        # self._file.write(f"{timestamp}, {value}" + "\n")
        # if timestamp > self._duration:
        # self.stop()

    def plot(self):
        file_path = self._file_path
        output = file_path.with_name(f"post {file_path.stem}.csv")
        output, results = post_process(file=file_path, output=output)
        plot_as_svg(path=output)

        for column, data in results.items():
            durations = data["durations"]
            if len(durations) == 0:
                continue

            hist_output = file_path.with_name(f"hist {column} {file_path.stem}.svg")
            plot_duration_histogram_as_svg(output=hist_output, durations=durations)

            count_output = file_path.with_name(f"count {column} {file_path.stem}.svg")
            plot_counts_as_svg(
                output=count_output,
                counts=data["counts"],
                title=f"{column} pulse complementary cumulative histogram for a {timelap_to_string(seconds_elapsed=self._duration)} test.",
            )

    def _snapshot_if_opened(self, path):
        states = {}
        if self._start_time is not None:
            seconds_elapsed = time() - self._start_time
            states["running during"] = leaves.value(
                path,
                "running during",
                timelap_to_string(seconds_elapsed=seconds_elapsed),
            )
            states["progress"] = leaves.value(
                path,
                "progress",
                f"{round(100 * seconds_elapsed / self._duration)}%",
            )
        return states

    @property
    def snapshot_children(self):
        return self._with_scenarios({})
