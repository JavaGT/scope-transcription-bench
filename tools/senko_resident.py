#!/usr/bin/env python3
"""Resident Senko worker: load the Diarizer ONCE, diarize many files.

Protocol: lines on stdin = wav paths (blank lines ignored).
Per input line, one JSON object on stdout:
  {"path": ..., "ok": true, "speakers": N, "segments": [...], "turns": <count>}
or {"path": ..., "ok": false, "error": "..."} on per-file failure (worker stays up).
Payload building reuses tools/senko_diarize.py (capture + per-turn vectors),
encoded as JSON (vectors as float lists) for bench interchange.

Why: measured load cost is ~5 s (Admin) to ~28 s (busy Mac mini) per fresh
process vs ~0.1-1 s actual diarization per clip — see docs/SENKO-LOADING.md.
Run with the senko venv python. Quit with EOF on stdin.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import senko_diarize  # noqa: E402


def main():
    import senko
    t0 = time.perf_counter()
    diarizer = senko.Diarizer(device="auto", warmup=False, quiet=True)
    senko_diarize.capture_subsegments(diarizer, captured := {})
    print(json.dumps({"ready": True, "load_s": round(time.perf_counter() - t0, 2)}), flush=True)
    for line in sys.stdin:
        path = line.strip()
        if not path:
            continue
        t0 = time.perf_counter()
        captured.clear()
        try:
            result = diarizer.diarize(path, generate_colors=False)
            payload = senko_diarize.build_payload(result, captured)
            payload["senko"] = senko_diarize.installed_senko_meta()
            out = senko_diarize.to_jsonable(payload)
            print(json.dumps({
                "path": path, "ok": True,
                "elapsed_s": round(time.perf_counter() - t0, 3),
                "speakers": out.get("speakers_detected"),
                "segments": out.get("segments"),
                "turns": out.get("turns"),
                "speaker_centroids": out.get("speaker_centroids"),
                "timing_stats": out.get("timing_stats"),
                "vad": out.get("vad"),
                "senko": out.get("senko"),
            }), flush=True)
        except Exception as exc:  # noqa: BLE001 - worker must stay up
            print(json.dumps({"path": path, "ok": False,
                              "error": f"{type(exc).__name__}: {exc}"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
