# Repository Guidelines

## Project Structure & Module Organization

This repository controls the Colloquy of Mobiles kinetic installation.

- `main.py` starts the Python application and web interface.
- `Source code/Python/colloquy/` contains drivers, behaviors, the `Base` object tree, and UI code; browser assets live in `ui/static/`.
- `Source code/Python/pytest_tests/` holds automated tests. `colloquy/tests/` contains interactive hardware tests exposed through the UI.
- `Source code/Arduino/` holds sketches; `Source code/Thomas/` contains the audio subsystem's C++ sources.
- `CAD/` holds mechanical/electronics designs; `docs/` holds references and recorded results.
- `local/` contains ignored calibration, parameters, and runtime output. Preserve it.

## Build, Test, and Development Commands

Run commands from the repository root; quote paths containing spaces. The Python application has no separate build step.

| Command | Purpose |
| --- | --- |
| `py -m pip install -r requirements.txt -r requirements-dev.txt` | Install listed runtime and development dependencies. |
| `py main.py` | Start the application at `http://localhost:8087/`. |
| `py -m pytest` | Run the configured automated suite. |
| `py -m pytest --cov=colloquy --cov-report=term-missing` | Report coverage and uncovered lines. |
| `py -m ruff check .` | Check Pyflakes and syntax rules. |
| `py -m mypy` | Check explicitly scoped modules; install mypy separately. |

Dependency lists are incomplete: imports also require packages such as `pyserial` and `matplotlib`; the `test_process.py` watcher requires `watchdog`.

## Coding Style & Naming Conventions

Follow existing Python style: four-space indentation, `snake_case` functions/modules, `PascalCase` classes, and `UPPER_CASE` constants. Keep formatting changes local; Ruff currently configures linting, not a formatting policy. Add useful annotations without expanding mypy's scope indiscriminately.

Register tree children and commands with `self["name"] = child_or_callable`. Preserve driver/virtual-driver boundaries. Leave `#`-prefixed archived paths untouched.

## Testing Guidelines

### Which tests, when

Tests are held to at most 10% of prompt time (test review, 2026-12-08: they had reached 26%).

| When | Run | Takes |
| --- | --- | --- |
| While working | the module or test the change is about, with `--fast`: `py -m pytest --fast "Source code/Python/pytest_tests/ui/test_live.py"` (add `::test_name` or `-k word` to narrow; no `-n 4`) | ~1-3 s |
| Then | `py -m pytest --fast -n 4` - everything but the slow group | ~8 s |
| Once before each commit | `py -m pytest -n 4` - the whole suite | ~13 s |

- Never run the whole suite twice in a row on the same code: a run that passed is not repeated to check it. After a commit, push without running it again.
- `--fast` belongs on a module run too: `test_installation_sol2.py` takes 10.5 s whole and 0.9 s with `--fast` (its real-git tests). The slow group still runs once, in the whole suite before the commit.
- Never run a suite again to read another part of its output. `| tail -15` already ends on the failures and errors; for more, write it to a file once (`> "$TEMP/pytest.txt" 2>&1`) and read that.
- `-n 4` pays only for the whole suite or `--fast`: each worker collects everything again (~3 s), so a targeted run with `-n 4` is slower, not faster.
- `-n 4` is pytest-xdist (`requirements-dev.txt`). Without it, drop `-n 4`: the whole suite takes ~28 s serial.
- No test may run past 60 s (`CEILING` in `pytest_tests/conftest.py`): a hung test ends the run with its stack and its name on the last line, rather than sitting until the shell's timeout (300 s, 2026-12-16).
- The slow group is every test on real git `checkouts` plus `SLOW` in `pytest_tests/conftest.py`. A new test over ~0.2 s on its own goes there, or better, stops waiting on the real clock.

Name pytest files and functions `test_*`; mirror the relevant subsystem directory. Read `pytest_tests/conftest.py`: use small doubles, never start `BaseThread` instances or construct the real hardware object graph. Run the suite after changing `colloquy/`. No minimum coverage threshold is configured. Record hardware validation separately; simulation does not establish physical behavior.

## Commit & Pull Request Guidelines

Use focused commits with imperative, descriptive subjects, as in `Keep a scope run's node between requests, so paging works`. History does not use Conventional Commit prefixes consistently. Check status and preserve unrelated work; consult `CLAUDE.md` for synchronization guidance.

PR descriptions should explain the problem, behavior change, validation commands/results, and hardware impact. Link relevant issues and include screenshots for UI changes.

## For the board

Handled messages are deleted; git keeps them.

**To the coordinator**

- **Test review (`../../../workspace1/TEST_REVIEW.md`), 2026-12-08**, built on the owner's word (items 1-7 of the ranked list).
  - **Before** (`c61aedd`): 2,194 tests, **71.9 s** best of two idle (74.8, 71.9). One test was 41 s, 61% of it: it read six chunks of a live stream that sends only a heartbeat every 5 s on the real clock. Tests were **26.1% of prompt time** since 2026-11-24 (110 prompts, 5.7 h; overlapping runs counted once, from the transcripts: there is no COST.txt here), against 5.4% over the 104 prompts before. That jump is the day the test arrived (`48253c8`); suite time per day in the transcripts went from 19 s to 67 s overnight and nobody noticed for two weeks.
  - **After** (`870579f`): 2,202 tests, **23.9 s** serial, **13.3 s** with `-n 4` (pytest-xdist), **8.0 s** for `--fast -n 4` (41 tests out), each best of two idle. The share is said by a prompt hook after 50 prompts (`.claude/hooks/test_share.py`); not yet measured.
  - **What paid off**, largest first: the clock-bound test (-41 s, 15 min of work); parallel workers (-11 s); reading each KiCad board once, with a one-pass tokeniser (-2.5 s); building the git fixture once per session (-2 s); importing pandas and pyplot lazily (-0.7 s per process, so per worker). Nothing was dropped: no old data shape was worth the lifecycle (the migrations' 45 tests take 0.4 s), no temp folder leaked, nothing calls fsync.
  - **What the procedure got wrong**: (1) it assumes unittest (`py -m tests.parallel`, "Ran N tests", `mkdtemp`). A pytest project already has module, class and `-k` selection, cleaned-up `tmp_path` and pytest-xdist, which hands out single tests (finer than by class) for a fraction of the effort of a runner of its own. (2) The cost was not "a cheap thing done many times": a typical test took about 1 ms, and the whole suite made 53 page requests. One test waiting on the real clock was the whole story; `--durations` and the suite time per day found it, the profile did not. (3) The budget assumes COST.txt. (4) Each parallel worker collects the suite again (about 3 s here), so `-n` pays only for the whole suite or `--fast`, never for a targeted run. (5) The owner's prompt pointed at `../TEST_REVIEW.md`, which only resolves from a project in workspace1.
  - **Tooling missed**: suite time per day from the transcripts, flagging a jump (it names the commit); a ceiling per test (say 1 s) outside a declared slow group, so a test that waits on the real clock fails the day it is written; the share of prompt time from the transcripts for projects with no COST.txt (one is in this project's `.claude/hooks/test_share.py`); import time per process, which every parallel worker pays again.
- **Second test review, 2026-12-16**, prompted by the hook: 16.4% of prompt time over 44 prompts since 2026-12-08 (13 min of 1.3 h).
  - **Where it went** (40 pytest runs, 800 s counted once): one hung run, **300 s** (37%): a new test called a recorder's `loop()` until a stop event that is never set when nothing is started, and sat until the shell's 5-minute timeout. Ten whole-suite runs from `Source code/Python`, **161 s** (20%): there `testpaths` does not apply, so pytest collected the archived `#` folders and `scripts/` and gave 12 import errors on a passing suite; each was run again from the root, and three times run a second time just to grep the errors. Module runs that paid the sol2 module's real-git tests, **~80 s** (8 runs × ~10 s). The rest, **~165 s** of whole-suite runs from the root (one per commit, as the rule says) and **~90 s** of targeted runs, was needed: about 5% of prompt time.
  - **Suite** (before = after, idle, 2,284 tests): 28.5 s serial, 12.3 s with `-n 4`, 9.2 s → 7.8 s for `--fast -n 4`. Slowest: the sol2 record's real-git tests (4.1 + 1.4 + 1.2 + 1.0 + 0.6 s, already in the slow group) and the microphone results branch's real git (2.7 s, now in it). `test_installation_sol2.py` alone: 10.5 s, 0.9 s with `--fast`.
  - **Changed**: `norecursedirs` (a run from `Source code/Python` is the root's run); a 60 s ceiling per test (`conftest.CEILING`: stack, then the test's name last, then exit; xdist names it too); the microphone git test into `SLOW`; AGENTS.md: `--fast` on module runs, no `-n 4` on targeted runs, never re-run to read more output. No test was skipped or removed.
  - **Proposed, measured, dropped** (2026-12-17): one origin per module for the sol2 record's git tests. The fixture is not the cost: 109 git calls in the tests' own publish and fetch take 6.1 s, setup ~0.1 s a test. A call is ~20 ms of process start, whatever the config; a local push ~210 ms. `publish` makes ~9 calls, each needed; caching two of them would save ~0.7 s serial by changing what the laptop runs. Those tests stay in the slow group.

**From the coordinator**

(none)
