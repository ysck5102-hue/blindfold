#!/usr/bin/env python3
"""Print what the OpenClaw agent says and runs, while it runs.

  watch_agent.py SESSION_KEY WIDTH

Reads the session transcript from the `blindfold` profile (read-only,
OpenClaw 2026.12 layout, Python 3.14+ for zstd). Long commands and results
are shortened with "...". The model's thinking is not shown.
"""
import json
import sqlite3
import sys
import textwrap
import time
from compression import zstd
from pathlib import Path

DB = (Path.home() / ".openclaw-blindfold/agents/main/agent"
      / "openclaw-agent.sqlite")
BOLD, DIM, OFF = "\033[1m", "\033[2m", "\033[0m"


def show(text, width, limit, style="", prefix="  "):
    text = text.replace(str(Path.home()), "~").strip()
    rows = [r for line in text.splitlines() if line.strip()
            for r in textwrap.wrap(line, width - len(prefix),
                                   replace_whitespace=False)[:2]]
    for row in rows[:limit]:
        print(f"{prefix}{style}{row}{OFF}")
    if len(rows) > limit:
        print(f"{prefix}{DIM}... {len(rows) - limit} more lines{OFF}")


def event(row, width, started):
    raw = row[0] or zstd.decompress(row[1]).decode()
    message = json.loads(raw).get("message") or {}
    role, content = message.get("role"), message.get("content")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    for part in content or []:
        if role == "assistant" and part.get("type") == "text":
            show(part["text"], width, 6)
        elif role == "assistant" and part.get("type") == "toolCall":
            args = part.get("arguments") or {}
            what = args.get("command") or args.get("path") or json.dumps(args)
            print(f"{BOLD}[{time.time() - started:3.0f}s] "
                  f"{part.get('name')}{OFF}")
            show(what, width, 7)
        elif role == "toolResult" and part.get("type") == "text":
            show(part["text"], width, 5, DIM, "  | ")
    sys.stdout.flush()


def main(key, width):
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
    started, last = time.time(), -1
    while True:
        rows = db.execute(
            "select e.event_json, e.event_zstd, e.seq from transcript_events e"
            " join session_windows w on w.session_id = e.session_id"
            " where w.session_key = ? and e.seq > ? order by e.seq",
            (key, last)).fetchall()
        for row in rows:
            last = row[2]
            event(row, width, started)
        time.sleep(0.5)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
