"""The test review's check (.claude/hooks/test_share.py), loaded by path."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("test_share", ROOT / ".claude/hooks/test_share.py")
test_share = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(test_share)


def _line(kind, stamp, content, **more):
    return json.dumps({"type": kind, "timestamp": stamp, "message": {"content": content}, **more})


def test_overlapping_runs_count_once():
    assert test_share.union([(0, 10), (5, 15), (20, 25)]) == 20
    assert test_share.union([]) == 0


def test_a_pytest_run_is_told_from_a_command_that_mentions_it():
    assert test_share.RUN.search("py -m pytest -q -n 4")
    assert test_share.RUN.search('cd x && py -m pytest "Source code/Python/pytest_tests"')
    assert not test_share.RUN.search("grep -rn pytest_tests .")


def test_the_share_is_prompt_time_against_the_union_of_runs(tmp_path):
    use = {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "py -m pytest -q"}}
    result = {"type": "tool_result", "tool_use_id": "a", "content": "1 passed"}
    (tmp_path / "s.jsonl").write_text("\n".join([
        _line("user", "2026-12-09T10:00:00Z", "first prompt"),
        _line("assistant", "2026-12-09T10:00:10Z", [use]),
        _line("user", "2026-12-09T10:00:40Z", [result]),
        _line("assistant", "2026-12-09T10:01:40Z", [{"type": "text", "text": "done"}]),
        _line("user", "2026-12-09T11:00:00Z", "second prompt"),
        _line("assistant", "2026-12-09T11:00:20Z", [{"type": "text", "text": "ok"}]),
    ]), encoding="utf-8")
    count, prompt_seconds, test_seconds = test_share.measure(tmp_path, 0)
    assert (count, prompt_seconds, test_seconds) == (2, 120, 30)
    assert "25.0%: OVER the 10% budget" in test_share.note(count, prompt_seconds, test_seconds)


def test_the_check_is_said_once_every_window(tmp_path):
    state = tmp_path / "state.json"
    payload = {"transcript_path": str(tmp_path / "none.jsonl")}
    said = [test_share.prompt(payload, state, every=3) is not None for _ in range(7)]
    assert said == [False, False, True, False, False, True, False]
