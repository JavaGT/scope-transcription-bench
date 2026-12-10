#!/usr/bin/env python3
"""Checkpointed batch runner: one job at a time, skips finished runs.

Queue entries live in configs/queue.json:
  [{"tool": "...", "episode": "series/ep", "audio": "work/.../x.wav",
    "reference": "references/.../reference.json" | null, "timeout": 600}]
Each entry runs tools/run_one.py (which receipts itself to disk), then, if a
reference is given, tools/score.py, then embedding similarity for senko.
Stopping at any point is safe: finished entries are skipped on re-run.

Usage: python3 tools/run_batch.py [--dry-run] [--queue configs/queue.json]
"""
import argparse
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, timeout):
    print("+ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, timeout=timeout).returncode


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--queue", default=os.path.join(REPO, "configs", "queue.json"))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--retry-failed", action="store_true",
                   help="re-run entries whose receipt is timeout/error (default: recorded failures are left alone)")
    a = p.parse_args()
    with open(a.queue, encoding="utf-8") as f:
        queue = json.load(f)

    for entry in queue:
        tool, episode = entry["tool"], entry["episode"]
        out_dir = os.path.join(REPO, "results", episode, tool)
        run_path = os.path.join(out_dir, "run.json")
        status = None
        if os.path.exists(run_path):
            with open(run_path, encoding="utf-8") as f:
                status = json.load(f).get("status")
        done = status == "done"
        recorded = status in ("done", "timeout", "error")
        state = "DONE" if done else (f"RECORDED-{status}" if recorded else "QUEUED")
        print(f"[{state}] {tool} :: {episode} :: {entry['audio']}")
        if a.dry_run or done or (recorded and not a.retry_failed):
            continue
        timeout = int(entry.get("timeout", 600))
        rc = run([sys.executable, os.path.join(REPO, "tools", "run_one.py"),
                  "--tool", tool, "--episode", episode,
                  "--audio", os.path.join(REPO, entry["audio"]),
                  "--timeout", str(timeout)], timeout=timeout + 120)
        if rc != 0:
            print(f"!! {tool}/{episode} failed with rc={rc}; continuing to next entry (receipt on disk)", flush=True)
            continue
        if entry.get("reference"):
            norm = os.path.join(out_dir, "transcript.normalized.json")
            rc = run([sys.executable, os.path.join(REPO, "tools", "score.py"),
                      "--reference", os.path.join(REPO, entry["reference"]),
                      "--hypothesis", norm,
                      "--out", os.path.join(out_dir, "score.json")], timeout=300)
            print(f"score rc={rc}")
        if tool == "senko-diarize":
            rc = run([sys.executable, os.path.join(REPO, "tools", "embedding_similarity.py"),
                      "--senko-json", os.path.join(out_dir, "senko.json"),
                      "--out", os.path.join(out_dir, "embedding-similarity.json")], timeout=120)
            print(f"embedding similarity rc={rc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
