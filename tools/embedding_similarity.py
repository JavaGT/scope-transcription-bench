#!/usr/bin/env python3
"""Cosine similarity between Senko speaker voice vectors.

Input: a Senko JSON payload (tools/senko_diarize.py --format json).
Output: centroid-to-centroid similarities, and turn-vector similarities
split into same-speaker vs different-speaker pairs (mean/min/max/count).
1.0 = same direction; near 0 = unrelated. Pure standard library.
"""
import argparse
import itertools
import json
import math


def cosine(a, b):
    if not a or not b or len(a) != len(b):
        return None
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return None
    return round(dot / (na * nb), 4)


def summarise(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return {"n": 0, "mean": None, "min": None, "max": None}
    return {"n": len(vals), "mean": round(sum(vals) / len(vals), 4),
            "min": min(vals), "max": max(vals)}


def analyse_fluid(payload):
    """FluidAudio diarization shape (normalized): segments carry 256-d embeddings."""
    segs = [s for s in (payload.get("segments") or []) if s.get("embedding")]
    by_spk = {}
    for s in segs:
        by_spk.setdefault(str(s.get("speaker")), []).append(s["embedding"])
    centroids = {}
    for spk, vecs in by_spk.items():
        dim = len(vecs[0])
        centroids[spk] = [sum(v[i] for v in vecs) / len(vecs) for i in range(dim)]
    matrix = {}
    for x, y in itertools.combinations(sorted(centroids), 2):
        matrix[f"{x} vs {y}"] = cosine(centroids[x], centroids[y])
    same, diff = [], []
    for a, b in itertools.combinations(segs, 2):
        v = cosine(a["embedding"], b["embedding"])
        (same if str(a.get("speaker")) == str(b.get("speaker")) else diff).append(v)
    return {
        "source": "fluidaudio segment embeddings (256-d)",
        "vector_dim": len(segs[0]["embedding"]) if segs else None,
        "centroid_cosine_between_speakers": matrix,
        "turn_cosine_same_speaker": summarise(same),
        "turn_cosine_different_speakers": summarise(diff),
        "speakers_detected": payload.get("speakers_detected"),
        "turns_with_vectors": len(segs),
    }


def analyse(payload):
    if payload.get("segments") and any(s.get("embedding") for s in payload["segments"] if isinstance(s, dict)):
        return analyse_fluid(payload)
    centroids = payload.get("speaker_centroids") or {}
    matrix = {}
    for x, y in itertools.combinations(sorted(centroids), 2):
        matrix[f"{x} vs {y}"] = cosine(centroids[x], centroids[y])
    turns = [t for t in (payload.get("turns") or []) if t.get("vector")]
    same, diff = [], []
    for a, b in itertools.combinations(turns, 2):
        v = cosine(a["vector"], b["vector"])
        (same if a.get("speaker") == b.get("speaker") else diff).append(v)
    return {
        "vector_dim": len(next(iter(centroids.values()))) if centroids else None,
        "centroid_cosine_between_speakers": matrix,
        "turn_cosine_same_speaker": summarise(same),
        "turn_cosine_different_speakers": summarise(diff),
        "note": "null/empty means the payload carried no vectors for that group; nothing was invented",
        "speakers_detected": payload.get("speakers_detected"),
        "turns_with_vectors": len(turns),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--senko-json", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    with open(a.senko_json, encoding="utf-8") as f:
        payload = json.load(f)
    result = analyse(payload)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
