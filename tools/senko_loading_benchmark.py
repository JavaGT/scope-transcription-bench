#!/usr/bin/env python3
"""Measure Senko loading overhead vs actual diarization work.

Breakdown per process: import senko / Diarizer construction (model load) /
first diarize / subsequent diarizes in the SAME process.
Compare: cold-per-file total (what tools/run_one.py receipts measure)
vs persistent-process amortized per-file time at batch sizes.

Run with the senko venv python:
  ~/scope-transcription/.venv-senko/bin/python tools/senko_loading_benchmark.py
Writes results/senko-loading/timing.json. See docs/SENKO-LOADING.md.
"""
import json
import os
import statistics
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [
    ("s03e01-clip", os.path.join(REPO, "work/bluey/season-03/s03e01/clip-01.wav")),
    ("s01e01-clip", os.path.join(REPO, "work/bluey/season-01/s01e01/clip-01.wav")),
    ("s02e01-clip", os.path.join(REPO, "work/bluey/season-02/s02e01/clip-01.wav")),
    ("synthetic", os.path.join(REPO, "work/synthetic-speech/clip-01/audio-16k.wav")),
]


def main():
    files = [(n, p) for n, p in FILES if os.path.exists(p)]
    if not files:
        print("no audio files found under work/ — run after fetching clips", file=sys.stderr)
        return 2
    t_all = time.perf_counter()
    t0 = time.perf_counter(); import senko; t_import = time.perf_counter() - t0
    t0 = time.perf_counter()
    diarizer = senko.Diarizer(device="auto", warmup=False, quiet=True)
    t_construct = time.perf_counter() - t0
    runs = []
    for name, path in files:
        t0 = time.perf_counter()
        r = diarizer.diarize(path, generate_colors=False)
        runs.append({"file": name, "diarize_s": round(time.perf_counter() - t0, 3),
                     "speakers": r.get("merged_speakers_detected")})
        print(f"{name}: {runs[-1]['diarize_s']}s speakers={runs[-1]['speakers']}", flush=True)
    total = time.perf_counter() - t_all
    cold_per_file = t_import + t_construct + statistics.mean(r["diarize_s"] for r in runs)
    result = {
        "machine": os.uname().nodename,
        "import_s": round(t_import, 2), "construct_s": round(t_construct, 2),
        "runs_same_process": runs,
        "total_s": round(total, 2),
        "cold_per_file_s": round(cold_per_file, 2),
        "amortized": {},
    }
    for batch in (1, 4, 12, 100):
        per_file = (t_import + t_construct) / batch + statistics.mean(r["diarize_s"] for r in runs)
        result["amortized"][f"batch_{batch}"] = round(per_file, 2)
    out_dir = os.path.join(REPO, "results", "senko-loading")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "timing.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
