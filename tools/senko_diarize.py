#!/usr/bin/env python3
"""CLI: run Senko diarisation on a 16 kHz mono WAV and write a payload with one
speaker embedding per speaker turn.

Senko computes one CAM++ embedding per ~1.5 s subsegment in a single pass but
only exposes per-speaker centroids in its result. This helper captures the
per-subsegment embeddings from that same pass (no second inference) and
aggregates them per merged segment — i.e. per speaker turn — so each turn
carries its own voice vector:

  representation: "per-turn"
  turns:          [ {"start": float, "end": float, "speaker": str,
                     "vector": bytes} ... ]   # vector per speaker turn
  speaker_centroids: {"SPEAKER_01": bytes, ...}   # senko's own per-speaker
  segments:       [ {"start", "end", "speaker"} ... ]   # label-only turns
  timing_stats, vad, senko {version, revision}

Vectors are the equal-weight mean of that turn's subsegment embeddings, stored
as little-endian float32 (768 bytes) — the model emits float32, so this is
exact and ~4x tighter than JSON text. A turn vector is only emitted when the
merged turn actually covers subsegments (evidence-based; never manufactured).

The payload is written as BSON by default (`--format json` for debugging).
BSON is provided by the `bson` module shipped with pymongo.

Exit codes:
  0 — success (including zero speakers)
  2 — senko or bson not installed
  3 — bad audio / Senko AudioFormatError
  1 — other error

Usage:
  python senko_diarize.py audio.wav -o turns.bson [--device auto|coreml|cpu|cuda]
"""

from __future__ import annotations

import argparse
import json
import math
import sys

import numpy as np

SPACE_DIM = 192
MAX_TURNS = 4096


def capture_subsegments(diarizer, captured):
    """Shadow `_perform_clustering` on the Diarizer instance so the
    per-subsegment embeddings from the single clustering pass are stashed. The
    shadow is a bound method (self stays implicit); calling the decorated
    original keeps clustering timing in `result["timing_stats"]`."""
    original = type(diarizer)._perform_clustering

    def wrapped(self, embeddings, subsegments):
        raw, merged, centroids = original(self, embeddings, subsegments)
        captured["embeddings"] = np.asarray(embeddings, dtype=np.float32)
        captured["subsegments"] = [(float(a), float(b)) for a, b in subsegments]
        captured["merged"] = list(merged)
        return raw, merged, centroids

    diarizer._perform_clustering = wrapped.__get__(diarizer, type(diarizer))


def build_turn_vectors(embeddings, subsegments, merged):
    """One equal-weight mean embedding per merged segment (turn). A subsegment
    belongs to the turn whose [start, end] contains its midpoint."""
    if embeddings is None or subsegments is None:
        return []
    midpoints = np.asarray([(a + b) / 2.0 for a, b in subsegments], dtype=np.float64)
    turns = []
    for m in merged:
        start, end = float(m["start"]), float(m["end"])
        turn = {"start": start, "end": end, "speaker": str(m["speaker"])}
        inside = np.where((midpoints >= start) & (midpoints <= end))[0]
        if inside.size:
            vector = embeddings[inside].mean(axis=0)
            if vector.size == SPACE_DIM and np.all(np.isfinite(vector)):
                turn["vector"] = vector.astype(np.float32).tobytes()
        turns.append(turn)
    return turns


def encode_centroids(centroids):
    """Serialize senko's per-speaker centroids to float32 binary; skip rows
    that are not exactly SPACE_DIM finite floats."""
    encoded = {}
    for spk, vec in (centroids or {}).items():
        try:
            arr = np.asarray(vec, dtype=np.float32)
        except (TypeError, ValueError):
            continue
        if arr.shape == (SPACE_DIM,) and np.all(np.isfinite(arr)):
            encoded[str(spk)] = arr.tobytes()
    return encoded


def finite_float(value):
    """Coerce to float when finite, else the string form (BSON cannot encode
    non-finite numbers)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return number if math.isfinite(number) else str(value)


def build_payload(result, captured):
    if result is None:
        return {
            "segments": [],
            "speakers_detected": 0,
            "representation": "per-turn",
            "turns": [],
            "speaker_centroids": {},
            "timing_stats": {},
            "vad": [],
        }

    raw = result.get("merged_segments") or result.get("raw_segments") or []
    segments = []
    for s in raw:
        if not isinstance(s, dict):
            continue
        start, end, speaker = s.get("start"), s.get("end"), s.get("speaker")
        if start is None or end is None or not speaker:
            continue
        segments.append({"start": float(start), "end": float(end), "speaker": str(speaker)})

    speakers = int(
        result.get("merged_speakers_detected") or len({x["speaker"] for x in segments})
    )

    timing = result.get("timing_stats") or {}
    timing_stats = {str(k): finite_float(v) for k, v in timing.items()}

    vad = []
    for seg in result.get("vad") or []:
        try:
            vad.append([float(seg[0]), float(seg[1])])
        except (TypeError, ValueError, IndexError):
            continue

    merged = captured.get("merged") if captured.get("merged") else segments
    turns = build_turn_vectors(captured.get("embeddings"), captured.get("subsegments"), merged)

    if len(turns) > MAX_TURNS:
        print(
            f"senko: dropping {len(turns) - MAX_TURNS} turns over the {MAX_TURNS} turn bound",
            file=sys.stderr,
        )
        turns = turns[:MAX_TURNS]

    return {
        "segments": segments,
        "speakers_detected": speakers,
        "representation": "per-turn",
        "turns": turns,
        "speaker_centroids": encode_centroids(result.get("speaker_centroids") or {}),
        "timing_stats": timing_stats,
        "vad": vad,
    }


def to_jsonable(payload):
    """Decode binary float32 vectors back to float lists (debug `--format json`)."""
    def as_list(value):
        if isinstance(value, bytes):
            return [float(x) for x in np.frombuffer(value, dtype=np.float32)]
        return value

    out = dict(payload)
    out["turns"] = [
        {**turn, **({"vector": as_list(turn["vector"])} if isinstance(turn.get("vector"), bytes) else {})}
        for turn in payload.get("turns", [])
    ]
    out["speaker_centroids"] = {k: as_list(v) for k, v in (payload.get("speaker_centroids") or {}).items()}
    return out


def revision_from_direct_url(text):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    return ((data.get("vcs_info") or {}).get("commit_id")) or None


def installed_senko_meta():
    try:
        from importlib.metadata import distribution

        dist = distribution("senko")
    except Exception:
        return {"version": None, "revision": None}
    try:
        direct_url = dist.read_text("direct_url.json")
    except Exception:
        direct_url = None
    return {
        "version": dist.version or None,
        "revision": revision_from_direct_url(direct_url) if direct_url else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Senko offline speaker diarisation (per-turn embeddings)")
    parser.add_argument("wav", help="16 kHz mono 16-bit WAV path")
    parser.add_argument("-o", "--output", required=True, help="Output payload path (.bson or .json)")
    parser.add_argument(
        "--device",
        default="auto",
        choices=["auto", "coreml", "cpu", "cuda"],
        help="Senko device (default: auto -> coreml on macOS)",
    )
    parser.add_argument(
        "--format",
        default="bson",
        choices=["bson", "json"],
        help="Payload format (default: bson)",
    )
    args = parser.parse_args()

    try:
        import senko  # type: ignore
    except ImportError:
        print(
            "senko is not installed. Install on the worker with:\n"
            '  uv pip install "git+https://github.com/narcotic-sh/senko.git"\n'
            "(macOS 14+ / Apple Silicon recommended for CoreML.)",
            file=sys.stderr,
        )
        return 2

    if args.format == "bson":
        try:
            import bson
        except ImportError:
            print(
                "bson (from pymongo) is not installed. Install with:\n"
                '  uv pip install --python "$(pwd)/.venv-senko/bin/python" pymongo',
                file=sys.stderr,
            )
            return 2

    captured = {}
    try:
        diarizer = senko.Diarizer(device=args.device, warmup=False, quiet=True)
        capture_subsegments(diarizer, captured)
        result = diarizer.diarize(args.wav, generate_colors=False)
    except Exception as exc:  # noqa: BLE001 — surface to runner log
        name = type(exc).__name__
        if name == "AudioFormatError" or "AudioFormat" in name:
            print(f"Senko audio format error: {exc}", file=sys.stderr)
            return 3
        print(f"Senko diarisation failed: {exc}", file=sys.stderr)
        return 1

    payload = build_payload(result, captured)
    payload["senko"] = installed_senko_meta()

    if args.format == "json":
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(to_jsonable(payload), f)
    else:
        with open(args.output, "wb") as f:
            f.write(bson.encode(payload))

    print(
        json.dumps(
            {
                "ok": True,
                "speakers": payload["speakers_detected"],
                "segments": len(payload["segments"]),
                "turn_vectors": sum(1 for t in payload["turns"] if "vector" in t),
                "format": args.format,
                "senko": payload["senko"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
