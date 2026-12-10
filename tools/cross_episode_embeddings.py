#!/usr/bin/env python3
"""Cross-episode Senko centroid cosine matrix (full episodes).

Question: does the same character (same actor) in different episodes get
from Senko voice fingerprints that are closer than different characters?
Loads committed senko.json payloads (full episodes), prints the cosine
matrix over all (episode, speaker) centroids plus each centroid's nearest
neighbour from a DIFFERENT episode. Labels are Senko's per-episode labels
(not character names) — interpretation is by the numbers, flagged in docs.
"""
import glob
import itertools
import json
import sys

sys.path.insert(0, "tools")
from embedding_similarity import cosine  # noqa: E402


def main():
    paths = sorted(glob.glob("results/bluey/season-*/s0*e01/full/senko-diarize/senko.json"))
    cents = []  # (label, episode, vector)
    for p in paths:
        ep = p.split("/")[3]
        d = json.load(open(p))
        for spk, vec in sorted((d.get("speaker_centroids") or {}).items()):
            cents.append((f"{ep}:{spk}", ep, vec))
    if not cents:
        print("no senko full-episode payloads found")
        return
    print("centroids:", ", ".join(c[0] for c in cents))
    print("\nNearest neighbour from a different episode:")
    for label, ep, vec in cents:
        best, best_v = None, -2
        for label2, ep2, vec2 in cents:
            if ep2 == ep:
                continue
            v = cosine(vec, vec2)
            if v is not None and v > best_v:
                best, best_v = label2, v
        print(f"  {label:28} -> {best}  cosine={best_v}")
    print("\nAll cross-episode pairs above 0.55:")
    for (l1, e1, v1), (l2, e2, v2) in itertools.combinations(cents, 2):
        if e1 == e2:
            continue
        v = cosine(v1, v2)
        if v is not None and v > 0.55:
            print(f"  {l1} ~ {l2}: {v}")


if __name__ == "__main__":
    main()
