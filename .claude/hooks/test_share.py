"""The test review's check: what share of prompt time went to tests.

TEST_REVIEW.md (the coordinator's procedure, 2026-11-05): test time is at
most 10% of prompt time, and the "after" of a review is a window counted
in prompts, not days. This project's review was built on 2026-12-08 (the
suite went from 72 s to 24 s serial, 13 s with -n 4).

Run by the UserPromptSubmit hook in .claude/settings.json. Each prompt adds
one to a count kept in local/ (per machine, git-ignored). When the count
reaches REVIEW_PROMPTS, this prompt is told, once, the share over the
prompts since REVIEW_SINCE, read from the transcripts: prompt time is from
a prompt to the last entry before the next; test time is the union of
every pytest command's run (overlapping runs counted once). Then the count
starts again. Nothing here may stop a prompt: every failure is silent.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

REVIEW_SINCE = "2026-12-08T14:30:00+01:00"
REVIEW_PROMPTS = 50
REVIEW_BUDGET = 0.10

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "local" / "test share.json"

# A pytest run, not a command that merely mentions one.
RUN = re.compile(r"(^|[;&|\n(]\s*|\s)(py(thon3?)?(\.exe)?\s+(-\S+\s+)*-m\s+pytest|pytest(\.exe)?\s)", re.I)


def _seconds(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def union(intervals):
    """Total time covered, overlaps once."""
    total, start, end = 0.0, None, None
    for s, e in sorted(intervals):
        if start is None or s > end:
            if start is not None:
                total += end - start
            start, end = s, e
        else:
            end = max(end, e)
    return total + (end - start if start is not None else 0.0)


def _is_prompt(entry):
    content = entry.get("message", {}).get("content")
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    if isinstance(content, str):
        return True
    return isinstance(content, list) and any(b.get("type") == "text" for b in content) \
        and not any(b.get("type") == "tool_result" for b in content)


def measure(folder, since):
    """(prompts, prompt seconds, test seconds) for prompts begun after `since`."""
    prompts, runs = [], []
    files = list(folder.glob("*.jsonl")) + list(folder.glob("*/subagents/*.jsonl"))
    for path in files:
        if path.stat().st_mtime < since:
            continue
        main = path.parent == folder
        entries = []
        for line in path.open(encoding="utf-8", errors="replace"):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if "timestamp" in entry and entry.get("type") in ("user", "assistant"):
                entries.append(entry)
        entries.sort(key=lambda e: e["timestamp"])
        begun = last = None
        started = {}
        for entry in entries:
            moment = _seconds(entry["timestamp"])
            if main and _is_prompt(entry):
                if begun is not None:
                    prompts.append((begun, last))
                begun = last = moment
                continue
            if begun is not None:
                last = moment
            content = entry.get("message", {}).get("content")
            for block in content if isinstance(content, list) else ():
                if block.get("type") == "tool_use" and block.get("name") in ("Bash", "PowerShell"):
                    if RUN.search(block.get("input", {}).get("command", "")):
                        started[block["id"]] = moment
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in started:
                    runs.append((started.pop(block["tool_use_id"]), moment))
        if begun is not None:
            prompts.append((begun, last))
    prompts = [(s, e) for s, e in prompts if s >= since]
    runs = [(s, e) for s, e in runs if s >= since]
    return len(prompts), sum(e - s for s, e in prompts), union(runs)


def note(count, prompt_seconds, test_seconds, since=REVIEW_SINCE, budget=REVIEW_BUDGET):
    share = test_seconds / prompt_seconds if prompt_seconds else 0.0
    verdict = "within" if share <= budget else "OVER"
    said = (
        f"THE TEST REVIEW'S CHECK (.claude/hooks/test_share.py): over the {count} prompts "
        f"since {since}, tests took {test_seconds / 60:.0f} min of {prompt_seconds / 3600:.1f} h "
        f"of prompt time, {share:.1%}: {verdict} the {budget:.0%} budget (overlapping runs counted once)."
    )
    if share > budget:
        said += (" Tell the user, and propose a test review (TEST_REVIEW.md): never skip a"
                 " test that is needed.")
    else:
        said += " Mention it to the user in one line; nothing else is needed."
    return said


def prompt(payload, state_path=STATE, every=REVIEW_PROMPTS, since=REVIEW_SINCE):
    """The hook's half: count, and say the share once every `every` prompts."""
    state = {}
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    state["prompts"] = state.get("prompts", 0) + 1
    said = None
    if state["prompts"] >= every:
        folder = Path(payload["transcript_path"]).parent
        said = note(*measure(folder, _seconds(since)), since=since)
        state["prompts"] = 0
        state["last said"] = datetime.now().isoformat(timespec="seconds")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=1), encoding="utf-8")
    return said


def main():
    try:
        said = prompt(json.load(sys.stdin))
    except Exception:  # a check must never stop a prompt
        return
    if said:
        print(said)


if __name__ == "__main__":
    main()
