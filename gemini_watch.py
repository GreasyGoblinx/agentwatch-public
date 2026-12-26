"""Read minimal review status files. No CLI invocation or conversation access."""
import json
from pathlib import Path
import re
import os


WATCH = Path(os.getenv("AGENT_WATCH_JOBS") or (Path(os.getenv("CODEX_HOME") or Path.home()/".codex") / "AgentWatch" / "gemini-jobs"))
MESSAGES = {
    "running": ("Active", "Waiting for Gemini to return a text review"),
    "done": ("Done", "Review returned to the requesting agent"),
    "failed": ("Stopped", "Review failed without a usable answer"),
    "timeout": ("Stopped", "Review exceeded its time limit"),
    "stale": ("Unknown", "No completion reported before the review deadline"),
}


def agents(now: int) -> list:
    result = []
    for path in WATCH.glob("*.json"):
        try:
            if not re.fullmatch("[0-9a-f]{32}", path.stem) or path.stat().st_size > 2048:
                continue
            job = json.loads(path.read_text(encoding="utf-8"))
            if job["id"] != path.stem:
                continue
            start, last = int(job["started"]), int(job["updated"])
            if now - last > 604800:
                continue
            state = job["state"]
            if state == "running" and now - start > 125:
                state = "stale"
            status, activity = MESSAGES[state]
            events = [dict(time=start, text=MESSAGES["running"][1], kind="start")]
            if state != "running":
                events.insert(0, dict(time=last, text=activity, kind=state))
            result.append(dict(
                id="gemini-" + path.stem, parent=job.get("parent"), project=job["project"],
                name=f"Gemini {int(job['number'])} · {path.stem[:5]}", role="External reviewer",
                task=job["title"] + " review", model=job["model"], status=status, last=last,
                activity=activity, events=events, images=0, started=start, commands=1, calls=1,
                files=[], result=activity if state=="done" else "", provider="Gemini",
            ))
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            continue
    return result
