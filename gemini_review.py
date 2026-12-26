"""Run independent text reviews with the signed-in Antigravity CLI."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed


from gemini_watch import WATCH
MODEL = "gemini-4-neon-low"


def category(task):
    """Only publish an explicit public label or a predefined category."""
    label = os.environ.get("AGENT_WATCH_LABEL", "").strip()
    if re.fullmatch(r"[\w][\w ,.'()/&–-]{0,55}", label) and not re.search(r"\w{24}", label):
        return label
    words = set(re.findall("[a-z]+", task.lower()))
    for label, tags in [
        ("Animation", "animation animations pose gait"),
        ("Audio", "sound audio music"),
        ("Controls", "controls input mouse keyboard"),
        ("Interface", "interface hud ui"),
        ("Environment", "city environment lighting architecture"),
        ("Characters", "character characters armor costume"),
        ("Combat", "combat boss duel weapon dodge"),
        ("Testing", "testing tests qa"),
    ]:
        if words.intersection(tags.split()):
            return label
    return "General"


def publish(job, state, updated=None):
    """One atomic record per worker, independent of the dashboard process."""
    pending = WATCH / (job["id"] + ".tmp")
    try:
        WATCH.mkdir(parents=True, exist_ok=True)
        entry = dict(job, state=state, updated=int(time.time() if updated is None else updated))
        pending.write_text(json.dumps(entry), encoding="utf-8")
        pending.replace(pending.with_suffix(".json"))
    except OSError:
        # A missing or unwritable dashboard must not interrupt the review.
        pass


def run(args, directory, timeout):
    result = subprocess.run(
        args, cwd=directory, stdin=subprocess.DEVNULL, capture_output=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-400:] or "Antigravity failed")
    return json.loads(result.stdout)


def check_quota(agy):
    with tempfile.TemporaryDirectory(prefix="review-quota-") as path:
        usage = run([agy, "usage", "--json"], path, 30)
    groups = usage["command"]["data"]["groups"]
    buckets = [b for g in groups for b in g["buckets"] if b["id"].startswith("gemini-")]
    if not buckets or min(b["remaining_fraction"] for b in buckets) < 0.05:
        raise RuntimeError("Insufficient confirmed Gemini quota. Skipping external work.")


def review(agy, task, number=1):
    parent = os.environ.get("CODEX_THREAD_ID", "")
    job = dict(id=uuid.uuid4().hex, started=int(time.time()), number=number,
               title=category(task), model=MODEL, project=Path.cwd().name or "Other",
               parent=parent if re.fullmatch(r"[a-fA-F0-9-]{36}", parent) else None)
    publish(job, "running")
    state = "failed"
    try:
        response = request_review(agy, task)
        state = "done"
        return response
    except subprocess.TimeoutExpired:
        state = "timeout"
        raise RuntimeError("Antigravity timed out") from None
    finally:
        publish(job, state)


def request_review(agy, task):
    prompt = (
        "Give a concise text-only answer to this standalone review request. "
        "Use no tools, files, other agents or network lookups. Do not change anything. "
        "Return only your findings, at most 100 words.\n" + task
    )
    with tempfile.TemporaryDirectory(prefix="gemini-review-") as path:
        start = time.monotonic()
        data = run([agy, "--mode", "plan", "--sandbox", "--disable-slash-commands",
                    "--model", MODEL, "--output-format", "json",
                    "--print-timeout", "90s", "-p", prompt], path, 110)
        end = time.monotonic()
    if not data.get("response") or data.get("status") == "error":
        raise RuntimeError("No usable response from Gemini")
    return start, end, data["response"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks", nargs="+", help="Short standalone briefs sent to Google")
    args = parser.parse_args()
    agy = shutil.which("agy")
    if not agy:
        parser.error("Install Google Antigravity CLI and sign in first")
    if any(len(t) > 4000 for t in args.tasks):
        parser.error("Use short briefs of at most 4000 characters")
    check_quota(agy)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=min(8, len(args.tasks))) as pool:
        jobs = {pool.submit(review, agy, t, i): i for i, t in enumerate(args.tasks, 1)}
        failures = 0
        for job in as_completed(jobs):
            try:
                a, b, response = job.result()
                print(f"Review {jobs[job]} ({a-started:.2f}s - {b-started:.2f}s)\n{response}", flush=True)
            except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                print(f"Review {jobs[job]} failed: {exc}", flush=True)
                failures += 1
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
