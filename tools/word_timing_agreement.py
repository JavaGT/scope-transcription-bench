#!/usr/bin/env python3
"""Word-timing AGREEMENT between timed tools (no word-timed truth exists yet).

References are cue-level, so absolute word-timing accuracy cannot be scored.
What can be measured honestly: for words two tools both transcribed (aligned
by word sequence), how far apart are their word start times? Small = tools
agree on timing even if neither is proven right.

Usage: python3 tools/word_timing_agreement.py [results-root]
Prints a markdown table (also used in docs/COVERAGE.md).
"""
import difflib
import glob
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as score_mod  # noqa: E402

TIMED_TOOLS = [
    "whispermlx-medium-mlx-4bit", "whispermlx-large-v3-turbo",
    "whispercpp-large-v3-turbo-q5_0", "whispercpp-large-v3-turbo-q5_0-seg",
    "sherpa-parakeet-v3-int8", "apple-speech-analyzer-en",
    "whisperkit-turbo-ane", "mlx-whisper-large-v3-turbo",
]


def timed_words(path):
    doc = json.load(open(path, encoding="utf-8"))
    return [w for w in score_mod.words_of(doc) if w.get("start") is not None]


def agreement(a_words, b_words):
    sm = difflib.SequenceMatcher(None, [w["text"] for w in a_words],
                                 [w["text"] for w in b_words], autojunk=False)
    diffs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                diffs.append(abs(float(a_words[i1 + k]["start"]) - float(b_words[j1 + k]["start"])))
    if not diffs:
        return None
    return {"n": len(diffs), "mean_s": round(statistics.mean(diffs), 3),
            "median_s": round(statistics.median(diffs), 3),
            "p90_s": round(sorted(diffs)[int(0.9 * len(diffs))], 3)}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "results/bluey"
    for clip_dir in sorted(glob.glob(os.path.join(root, "*", "*", "clip-01*"))):
        label = os.path.relpath(clip_dir, "results")
        docs = {}
        for tool in TIMED_TOOLS:
            p = os.path.join(clip_dir, tool, "transcript.normalized.json")
            if os.path.exists(p):
                w = timed_words(p)
                if w:
                    docs[tool] = w
        if len(docs) < 2:
            continue
        print(f"\n### {label}")
        print("| Tool A | Tool B | Matched words | Mean |diff| | Median |diff| | p90 |diff| |")
        print("|---|---|---|---|---|---|")
        tools = sorted(docs)
        for i, a in enumerate(tools):
            for b in tools[i + 1:]:
                r = agreement(docs[a], docs[b])
                if r:
                    print(f"| {a} | {b} | {r['n']} | {r['mean_s']}s | {r['median_s']}s | {r['p90_s']}s |")


if __name__ == "__main__":
    main()
