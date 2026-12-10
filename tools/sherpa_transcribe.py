#!/usr/bin/env python3
"""Transcribe one WAV with sherpa-onnx; write raw result JSON.

Run with the sherpa venv python ($SHERPA_PYTHON, default
~/Development/bench-venv-sherpa/bin/python), not system python3.

Usage:
  sherpa_transcribe.py --kind parakeet --model-dir DIR --audio WAV --out RAW.json
  sherpa_transcribe.py --kind moonshine --model-dir DIR --audio WAV --out RAW.json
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
    p.add_argument("--kind", required=True, choices=["parakeet", "moonshine"])
    p.add_argument("--model-dir", required=True)
    p.add_argument("--audio", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()

    import sherpa_onnx

    sr, samples = load_audio(a.audio)
    if a.kind == "parakeet":
        rec = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=os.path.join(a.model_dir, "encoder.int8.onnx"),
            decoder=os.path.join(a.model_dir, "decoder.int8.onnx"),
            joiner=os.path.join(a.model_dir, "joiner.int8.onnx"),
            tokens=os.path.join(a.model_dir, "tokens.txt"),
            num_threads=4,
            model_type="nemo_transducer",
        )
    else:
        rec = sherpa_onnx.OfflineRecognizer.from_moonshine(
            preprocessor=os.path.join(a.model_dir, "preprocess.onnx"),
            encoder=os.path.join(a.model_dir, "encode.int8.onnx"),
            uncached_decoder=os.path.join(a.model_dir, "uncached_decode.int8.onnx"),
            cached_decoder=os.path.join(a.model_dir, "cached_decode.int8.onnx"),
            tokens=os.path.join(a.model_dir, "tokens.txt"),
            num_threads=4,
        )
    stream = rec.create_stream()
    stream.accept_waveform(sr, samples)
    rec.decode_stream(stream)
    result = stream.result
    if a.kind == "parakeet":
        out = {
            "text": result.text,
            "tokens": list(getattr(result, "tokens", []) or []),
            "timestamps": [float(x) for x in (getattr(result, "timestamps", []) or [])],
            "durations": [float(x) for x in (getattr(result, "durations", []) or [])],
        }
    else:
        out = {"text": result.text}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"{a.kind}: {len(out.get('text') or '')} chars -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
