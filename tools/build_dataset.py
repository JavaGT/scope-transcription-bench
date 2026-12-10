#!/usr/bin/env python3
"""Aggregate every receipt into the dataset source of truth.

Inputs (atomic truth, written per run by tools/run_one.py):
  results/**/run.json + score.json, references/**/reference.json,
  media/bluey/season-*/*.json manifests.
Outputs (derived, committed, regenerable — never hand-edit):
  dataset/runs.json   — {schema_version, generated_at, runs[], references[], manifests[]}
  dataset/index.json  — counts, machines, tools, generated_from_head

Regenerate after every wave: python3 tools/build_dataset.py && python3 tools/report_readme.py
README tables between GENERATED markers come from here (see docs/METHOD.md).
"""
import glob
import json
import os
import subprocess
from datetime import date

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rel(path):
    return os.path.relpath(path, REPO)


def reference_key_for_episode(episode):
    """Map a run episode id to its reference repository key.

    bluey/season-01/s01e01/clip-01-admin -> bluey/season-01/s01e01/clip-01
    bluey/season-01/s01e01/full          -> bluey/season-01/s01e01/full
    synthetic-speech/clip-01-srv         -> synthetic-speech/clip-01-srv
    """
    ep = episode or ""
    for suffix in ("-admin",):
        if ep.endswith(suffix):
            ep = ep[: -len(suffix)]
    return ep


def build():
    runs = []
    for run_path in sorted(glob.glob(os.path.join(REPO, "results", "**", "run.json"), recursive=True)):
        try:
            run = load(run_path)
        except (OSError, ValueError):
            continue
        score = {}
        sp = os.path.join(os.path.dirname(run_path), "score.json")
        if os.path.exists(sp):
            try:
                score = load(sp)
            except (OSError, ValueError):
                score = {}
        tl = run.get("time_l") or {}
        gpu = run.get("gpu") or {}
        dia = score.get("diarization") or {}
        seg_timing = score.get("segment_timing") or {}
        runs.append({
            "episode": run.get("episode"),
            "reference_key": reference_key_for_episode(run.get("episode")),
            "tool": run.get("tool"),
            "machine": (run.get("machine") or {}).get("hostname"),
            "status": run.get("status"),
            "elapsed_s": run.get("elapsed_seconds"),
            "cpu_user_s": tl.get("cpu_user_s"), "cpu_sys_s": tl.get("cpu_sys_s"),
            "cpu_total_s": tl.get("cpu_total_s"),
            "peak_rss_mb": tl.get("peak_rss_mb"),
            "peak_footprint_mb": tl.get("peak_memory_footprint_mb"),
            "instructions_retired": tl.get("instructions_retired"),
            "gpu_util_mean_pct": gpu.get("util_mean_pct"),
            "gpu_util_max_pct": gpu.get("util_max_pct"),
            "wer": score.get("wer"), "wer_dialogue_only": score.get("wer_dialogue_only"),
            "cer": score.get("cer"), "cer_dialogue_only": score.get("cer_dialogue_only"),
            "segment_start_error_mean_s": (seg_timing.get("start_error") or {}).get("mean_seconds"),
            "segment_end_error_mean_s": (seg_timing.get("end_error") or {}).get("mean_seconds"),
            "diarization_accuracy": dia.get("speaker_label_accuracy"),
            "diarization_frame_error": dia.get("frame_speaker_error_0.1s"),
            "hyp_speaker_count": dia.get("hyp_speaker_count"),
            "ref_speaker_count": dia.get("ref_speaker_count"),
            "run_path": rel(run_path),
            "score_path": rel(sp) if os.path.exists(sp) else None,
        })
    references = []
    for ref_path in sorted(glob.glob(os.path.join(REPO, "references", "**", "reference.json"), recursive=True)):
        try:
            ref = load(ref_path)
        except (OSError, ValueError):
            continue
        segs = ref.get("segments") or []
        # key = path under references/ without filename, e.g. bluey/season-01/s01e01/clip-01
        key = rel(ref_path).split("/", 1)[1].rsplit("/", 1)[0]
        references.append({
            "key": key, "path": rel(ref_path), "episode_field": ref.get("episode"),
            "kind": ref.get("kind"), "ear_checked": bool(ref.get("ear_checked")),
            "checked_by": ref.get("checked_by"),
            "segments": len(segs),
            "sung_segments": sum(1 for s in segs if s.get("sung")),
            "speakers": sorted({s.get("speaker") for s in segs if s.get("speaker")}),
            "window_start_seconds_in_episode": ref.get("window_start_seconds_in_episode"),
            "window_duration_seconds": ref.get("window_duration_seconds"),
        })
    manifests = []
    for mpath in sorted(glob.glob(os.path.join(REPO, "media", "bluey", "season-*", "*.json"))):
        try:
            m = load(mpath)
        except (OSError, ValueError):
            continue
        manifests.append({
            "path": rel(mpath), "file_name": m.get("file_name"),
            "size_bytes": m.get("size_bytes"), "sha256": m.get("sha256"),
            "duration_seconds": m.get("duration_seconds"),
            "subtitle_tracks": [
                {"stream_index": st.get("stream_index"), "language": st.get("language"),
                 "size_bytes": st.get("size_bytes"), "sha256": st.get("sha256"),
                 "cue_count": st.get("cue_count")}
                for st in (m.get("subtitle_tracks") or [])
            ],
        })
    head = None
    try:
        head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        head = None
    dataset = {
        "schema_version": 1,
        "generated_on": date.today().isoformat(),
        "generated_from_head": head,
        "note": "Derived aggregate. Atomic truth = per-run run.json/score.json + references + manifests. Regenerate: python3 tools/build_dataset.py && python3 tools/report_readme.py. Do not hand-edit generated files.",
        "runs": runs, "references": references, "manifests": manifests,
    }
    index = {
        "schema_version": 1,
        "generated_on": dataset["generated_on"],
        "generated_from_head": head,
        "counts": {"runs": len(runs), "references": len(references), "manifests": len(manifests),
                   "done_runs": sum(1 for r in runs if r["status"] == "done")},
        "machines": sorted({r["machine"] for r in runs if r["machine"]}),
        "tools": sorted({r["tool"] for r in runs if r["tool"]}),
        "episodes": sorted({r["episode"] for r in runs if r["episode"]}),
    }
    return dataset, index


def main():
    dataset, index = build()
    os.makedirs(os.path.join(REPO, "dataset"), exist_ok=True)
    with open(os.path.join(REPO, "dataset", "runs.json"), "w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=1, ensure_ascii=False)
    with open(os.path.join(REPO, "dataset", "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"dataset: {index['counts']} machines={index['machines']}")


if __name__ == "__main__":
    main()
