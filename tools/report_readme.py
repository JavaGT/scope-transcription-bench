#!/usr/bin/env python3
"""Regenerate the GENERATED results tables inside README.md from dataset/.

The source of truth chain is:
  per-run receipts (run.json/score.json) + references + manifests
  -> tools/build_dataset.py -> dataset/runs.json
  -> this script -> README.md between GENERATED markers (and the
     machine-readable docs/RUN-METRICS.md via tools/report_metrics.py).

Never hand-edit between the markers; regenerate instead:
  python3 tools/build_dataset.py && python3 tools/report_readme.py
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import build_dataset  # noqa: E402

START = "<!-- GENERATED:RESULTS:START (tools/report_readme.py from dataset/runs.json — do not hand-edit) -->"
END = "<!-- GENERATED:RESULTS:END -->"


def pct(v):
    return "—" if v is None else f"{100*v:.1f}%"


def best_rows(runs, pred, key, n=3):
    cands = [r for r in runs if pred(r) and r.get(key) is not None and r["status"] == "done"]
    return sorted(cands, key=lambda r: r[key])[:n]


def section(dataset):
    runs = dataset["runs"]
    refs = {r["key"]: r for r in dataset["references"]}
    lines = []
    lines.append("### Generated results tables (from `dataset/runs.json`)")
    lines.append("")
    lines.append(f"_{len(runs)} runs · machines: {', '.join(sorted({r['machine'] for r in runs if r['machine']}))} · "
                 "full per-run metrics: `docs/RUN-METRICS.md`_")
    lines.append("")
    # Hand-checked Bluey clips: best ASR (dialogue WER where available, else WER)
    lines.append("**Best ASR per hand-checked clip (dialogue words wrong):**")
    lines.append("")
    lines.append("| Clip | Best | 2nd | 3rd (dialogue WER) |")
    lines.append("|---|---|---|---|")
    for key in sorted(k for k, r in refs.items() if r["ear_checked"] and k.startswith("bluey/") and k.endswith("clip-01")):
        # Dialogue WER only (scorer sets it = all-in when the reference has
        # no sung segments; untimed tools on sung clips get null and are
        # excluded here rather than mislabelled). Best per TOOL across
        # machines, then top 3 tools.
        per_tool = {}
        for r in runs:
            if r["reference_key"] == key and r["status"] == "done" and r.get("wer_dialogue_only") is not None:
                t = r["tool"]
                if t not in per_tool or r["wer_dialogue_only"] < per_tool[t]:
                    per_tool[t] = r["wer_dialogue_only"]
        cells = [f"{t} {pct(v)}" for t, v in sorted(per_tool.items(), key=lambda kv: kv[1])[:3]]
        while len(cells) < 3:
            cells.append("—")
        lines.append(f"| {key} | {cells[0]} | {cells[1]} | {cells[2]} |")
    lines.append("")
    # Diarization on hand-checked clips + synthetic
    lines.append("**Diarization accuracy (share of lines with correct speaker, best mapping):**")
    lines.append("")
    lines.append("| Reference (hand-checked/synthetic) | Senko | sherpa-diarize | pyannote (whispermlx) |")
    lines.append("|---|---|---|---|")
    for key in sorted(k for k, r in refs.items() if (r["ear_checked"] or k.startswith("synthetic"))):
        row = []
        for tool in ("senko-diarize", "sherpa-diarize", "whispermlx-large-v3-turbo-diarized"):
            vals = [r["diarization_accuracy"] for r in runs
                    if r["reference_key"] == key and r["tool"] == tool and r.get("diarization_accuracy") is not None]
            row.append(pct(max(vals)) if vals else "—")
        lines.append(f"| {key} | {row[0]} | {row[1]} | {row[2]} |")
    lines.append("")
    # Full episodes best dialogue/all
    lines.append("**Best full-episode ASR (subtitle draft references; dialogue WER where timed tools allow):**")
    lines.append("")
    lines.append("| Episode | Best dialogue WER | Best all-in WER |")
    lines.append("|---|---|---|")
    for key in sorted(k for k in refs if k.endswith("/full")):
        # Dialogue column: only runs whose dialogue WER truly exists
        # (timed tools, or no-sung references where scorer sets = all-in).
        dc = [r for r in runs if r["reference_key"] == key and r["status"] == "done" and r.get("wer_dialogue_only") is not None]
        ac = [r for r in runs if r["reference_key"] == key and r["status"] == "done" and r.get("wer") is not None]
        db = min((r["wer_dialogue_only"] for r in dc), default=None)
        ab = min((r["wer"] for r in ac), default=None)
        dto = min(dc, key=lambda r: r["wer_dialogue_only"])["tool"] if dc else "—"
        ato = min(ac, key=lambda r: r["wer"])["tool"] if ac else "—"
        lines.append(f"| {key} | {pct(db)} ({dto}) | {pct(ab)} ({ato}) |")
    lines.append("")
    lines.append("**Synthetic (known script):** best WER "
                 f"{pct(min((r['wer'] for r in runs if r['reference_key'].startswith('synthetic') and r.get('wer') is not None), default=None))} "
                 "across all synthetic runs in dataset.")
    lines.append("")
    return "\n".join(lines)


def main():
    dataset, _ = build_dataset.build()
    # write dataset files too (single regeneration command stays atomic-ish)
    os.makedirs(os.path.join(REPO, "dataset"), exist_ok=True)
    with open(os.path.join(REPO, "dataset", "runs.json"), "w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=1, ensure_ascii=False)
    _, index = build_dataset.build()
    with open(os.path.join(REPO, "dataset", "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    readme_path = os.path.join(REPO, "README.md")
    text = open(readme_path, encoding="utf-8").read()
    block = START + "\n" + section(dataset) + "\n" + END
    if START in text and END in text:
        pre, rest = text.split(START, 1)
        _, post = rest.split(END, 1)
        new = pre + block + post
    else:
        anchor = "### Tools found / tested so far"
        if anchor not in text:
            raise SystemExit("README anchor not found and no GENERATED markers present")
        new = text.replace(anchor, block + "\n\n" + anchor, 1)
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(new)
    print("README generated section updated")


if __name__ == "__main__":
    main()
