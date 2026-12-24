#!/usr/bin/env python3
"""The carrier runs again, with more runs and a second model.

Uses run_ai_carrier.py unchanged: same request, messages, policies, contract
and scoring. Only the model is set here, in the temporary copy of the profile.
The plan was written before the first run:
../evidence/2026-12-24-carrier/round-2/PLAN.md

Usage: run_ai_carrier_more.py MODEL COUNT [FIRST_RUN]
       MODEL as OpenClaw names it, such as anthropic/claude-opus-5-5
"""
import json
import sqlite3
import sys
from compression import zstd

import run_ai_ablation_analyst as base
import run_ai_carrier as carrier


def models_used(arm, idx):
    """Model names in OpenClaw's own transcript of this run."""
    db = (base.TEMP_PROFILE_DIR / "agents" / "main" / "agent"
          / "openclaw-agent.sqlite")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    rows = con.execute(
        "select e.event_json, e.event_zstd from transcript_events e"
        " join session_windows w on w.session_id = e.session_id"
        " where w.session_key like ?", (f"agent:main:analyst_{arm}_{idx}_%",))
    seen = set()
    for plain, packed in rows:
        text = plain or zstd.decompress(packed).decode()
        seen.add((json.loads(text).get("message") or {}).get("model"))
    con.close()
    return sorted(seen - {None})


def main():
    model = sys.argv.pop(1)
    one_run = carrier.run_one

    def run_one(arm, idx, cfg_path, policies):
        cfg = json.loads(cfg_path.read_text())
        cfg["agents"]["defaults"]["model"] = {"primary": model}
        cfg_path.write_text(json.dumps(cfg, indent=2))
        result = one_run(arm, idx, cfg_path, policies)
        return {**result, "models": models_used(arm, idx)}

    carrier.run_one = run_one
    carrier.main()


if __name__ == "__main__":
    main()
