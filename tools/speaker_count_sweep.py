#!/usr/bin/env python3
"""Unknown-speaker-count sweep over committed Senko turn embeddings.

Question (owner's system requirement): diarization must handle an UNKNOWN
number of speakers. Senko already segments turns and emits one 192-d voice
vector per turn; its built-in clustering picks a count. This sweep ignores
Senko's labels and re-clusters the turn vectors (average-linkage, cosine
distance) across thresholds, reporting per episode:
  clusters found vs true speakers (hand-checked clips / synthetic),
  and turn-label accuracy after best cluster->speaker mapping.

Pure standard library. Usage: python3 tools/speaker_count_sweep.py
"""
import glob
import json
import math
import os


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)); nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def cluster(vectors, threshold):
    """Average-linkage agglomerative clustering, cosine distance <= threshold merges."""
    clusters = [[i] for i in range(len(vectors))]
    def dist(c1, c2):
        vals = [1 - cosine(vectors[i], vectors[j]) for i in c1 for j in c2]
        return sum(vals) / len(vals)
    while len(clusters) > 1:
        best, pair = None, None
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                d = dist(clusters[i], clusters[j])
                if best is None or d < best:
                    best, pair = d, (i, j)
        if best is None or best > threshold:
            break
        i, j = pair
        clusters[i] = clusters[i] + clusters[j]
        del clusters[j]
    labels = [0] * len(vectors)
    for ci, members in enumerate(clusters):
        for m in members:
            labels[m] = ci
    return labels


def ref_speaker_at(ref_segments, t):
    for s in ref_segments:
        if s.get("speaker") and float(s["start"]) <= t <= float(s["end"]):
            return s["speaker"]
    return None


def accuracy(cluster_labels, turn_refs):
    # best mapping cluster -> ref speaker by majority vote (per cluster)
    by_cluster = {}
    for lab, ref in zip(cluster_labels, turn_refs):
        if ref:
            by_cluster.setdefault(lab, {}).setdefault(ref, 0)
            by_cluster[lab][ref] += 1
    correct = total = 0
    for lab, ref in zip(cluster_labels, turn_refs):
        if not ref:
            continue
        total += 1
        majority = max(by_cluster[lab].items(), key=lambda kv: kv[1])[0]
        if majority == ref:
            correct += 1
    return (correct / total) if total else None


def main():
    cases = []
    for senko_path in sorted(glob.glob("results/bluey/season-*/s0*e01/clip-01*/senko-diarize/senko.json")):
        cases.append(senko_path)
    for senko_path in sorted(glob.glob("results/synthetic-speech/clip-01*/senko-diarize/senko.json")):
        cases.append(senko_path)
    thresholds = [0.30, 0.40, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80]
    for path in cases:
        payload = json.load(open(path, encoding="utf-8"))
        turns = [t for t in payload.get("turns") or [] if t.get("vector")]
        if not turns:
            continue
        # reference path: ../.. is episode dir; clip-01-admin -> clip-01
        ep_dir = os.path.dirname(os.path.dirname(path))  # results/<series>/<season>/<ep>/<clip>
        rel = os.path.relpath(ep_dir, "results")
        ref_key = rel.replace("clip-01-admin", "clip-01")
        ref_path = os.path.join("references", ref_key, "reference.json")
        ref_segs = []
        true_count = None
        if os.path.exists(ref_path):
            ref_segs = json.load(open(ref_path, encoding="utf-8")).get("segments") or []
            true_count = len({s.get("speaker") for s in ref_segs if s.get("speaker")})
        turn_refs = []
        for t in turns:
            mid = (float(t["start"]) + float(t["end"])) / 2
            turn_refs.append(ref_speaker_at(ref_segs, mid))
        vectors = [t["vector"] for t in turns]
        senko_count = len({t.get("speaker") for t in turns})
        print(f"\n{rel}  turns={len(turns)} senko_count={senko_count} true={true_count}")
        print("  thr | clusters | turn-accuracy(majority-mapped)")
        for thr in thresholds:
            labs = cluster(vectors, thr)
            acc = accuracy(labs, turn_refs)
            print(f"  {thr:.2f} | {len(set(labs)):3d}      | {acc if acc is None else round(acc,3)}")


if __name__ == "__main__":
    main()
