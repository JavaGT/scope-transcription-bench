#!/usr/bin/env python3
"""Diarize one WAV with sherpa-onnx; write raw result JSON.

Run with the sherpa venv python ($SHERPA_PYTHON, default
~/Development/bench-venv-sherpa/bin/python), not system python3.

Clustering choice: the installed sherpa-onnx exposes
FastClusteringConfig(num_clusters=-1, threshold=0.5), where -1 means
"no fixed speaker count" and threshold decides the count. That is the
default here (threshold-based, no fixed count), matching the brief to
prefer threshold clustering. --num-clusters / --threshold override it.

Usage:
  sherpa_diarize.py --seg-model F --emb-model F --audio WAV --out RAW.json
                    [--num-clusters N] [--threshold T]
"""
import argparse
import json
import os


def load_audio(path):
    import soundfile as sf
    data, sr = sf.read(path, dtype="float32")
    if getattr(data, "ndim", 1) > 1:
        data = data.mean(axis=1)
    return sr, [float(x) for x in data]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seg-model", required=True)
    p.add_argument("--emb-model", required=True)
    p.add_argument("--audio", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--num-clusters", type=int, default=-1,
                   help="-1 = auto (threshold decides), default -1")
    p.add_argument("--threshold", type=float, default=0.5)
    p.add_argument("--num-threads", type=int, default=4)
    a = p.parse_args()

    import sherpa_onnx

    sr, samples = load_audio(a.audio)
    seg_cfg = sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
        pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
            model=a.seg_model),
        num_threads=a.num_threads,
    )
    emb_cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
        model=a.emb_model, num_threads=a.num_threads)
    cluster_cfg = sherpa_onnx.FastClusteringConfig(
        num_clusters=a.num_clusters, threshold=a.threshold)
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=seg_cfg, embedding=emb_cfg, clustering=cluster_cfg)
    sd = sherpa_onnx.OfflineSpeakerDiarization(config)
    result = sd.process(samples)
    raw_segments = result.sort_by_start_time()
    duration_s = len(samples) / sr if sr else None
    segments = []
    for seg in raw_segments:
        start = float(seg.start)
        end = float(seg.end)
        # sherpa-onnx returns seconds; if values exceed the audio length
        # they are sample indices, converted with the WAV sample rate.
        if duration_s is not None and end > duration_s + 1.0:
            start = start / sr
            end = end / sr
        item = {"start": start, "end": end, "speaker": seg.speaker}
        try:
            item["confidence"] = float(seg.confidence)
        except Exception:
            pass
        try:
            item["duration"] = float(seg.duration)
        except Exception:
            pass
        segments.append(item)
    out = {
        "segments": segments,
        "num_speakers": int(result.num_speakers),
        "num_segments": int(result.num_segments),
        "sample_rate": sr,
        "num_clusters": a.num_clusters,
        "threshold": a.threshold,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"sherpa-diarize: {out['num_speakers']} speaker(s), "
          f"{len(segments)} segment(s) -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
