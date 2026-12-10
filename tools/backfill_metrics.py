#!/usr/bin/env python3
"""Backfill corrected time-l metrics into committed run.json files.

Every run left a sibling `time-l.txt` (git-ignored, machine-local) with
real/user/sys CPU times, peak RSS, footprint, page faults, instructions
and cycles. Early receipts mis-parsed `time_l_real_seconds` (it held user
time). This script re-parses each local time-l.txt with the fixed parser
and merges the corrected fields into its run.json `time_l` block.
Run it on the machine that performed the runs (Admin for clip-01-admin +
synthetic receipts, Mac mini for its clone). Idempotent.

Usage: python3 tools/backfill_metrics.py [results-root]
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_one  # noqa: E402


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "results"
    updated = skipped = 0
    for run_path in sorted(glob.glob(os.path.join(root, "**", "run.json"), recursive=True)):
        timing = os.path.join(os.path.dirname(run_path), "time-l.txt")
        if not os.path.exists(timing) or os.path.getsize(timing) == 0:
            skipped += 1
            continue
        parsed = run_one.parse_time_l(timing)
        if parsed.get("cpu_total_s") is None and parsed.get("peak_rss_mb") is None:
            skipped += 1
            continue
        with open(run_path, encoding="utf-8") as f:
            run = json.load(f)
        merged = dict(run.get("time_l") or {})
        merged.update({k: v for k, v in parsed.items() if v is not None})
        if merged == run.get("time_l") and run.get("metrics_backfilled"):
            skipped += 1
            continue
        run["time_l"] = merged
        run["metrics_backfilled"] = "time-l reparse with fixed parser 2026-12-11"
        with open(run_path, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=2)
        updated += 1
    print(f"backfill: updated={updated} skipped(no time-l/unchanged)={skipped}")


if __name__ == "__main__":
    main()
