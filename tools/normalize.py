#!/usr/bin/env python3
"""Convert each tool's raw output into one common transcript schema.

Common schema:
  {tool, model, kind, segments: [
      {start, end, speaker, text,
       words: [{word, start, end, speaker, score}]}]}
Missing times/speakers become null — never invented.
"""
import json


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def from_whispermlx(data, tool, model):
    segments = []
    for seg in data.get("segments") or []:
        words = []
        for w in seg.get("words") or []:
            words.append({
                "word": str(w.get("word", "")).strip(),
                "start": _f(w.get("start")), "end": _f(w.get("end")),
                "speaker": w.get("speaker"), "score": _f(w.get("score")),
            })
        segments.append({
            "start": _f(seg.get("start")), "end": _f(seg.get("end")),
            "speaker": seg.get("speaker"), "text": str(seg.get("text", "")).strip(),
            "words": words,
        })
    if not segments and data.get("word_segments"):
        words = [{
            "word": str(w.get("word", "")).strip(),
            "start": _f(w.get("start")), "end": _f(w.get("end")),
            "speaker": w.get("speaker"), "score": _f(w.get("score")),
        } for w in data["word_segments"]]
        segments = [{"start": words[0]["start"] if words else None,
                     "end": words[-1]["end"] if words else None,
                     "speaker": None,
                     "text": " ".join(w["word"] for w in words), "words": words}]
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


def from_insanely_fast(data, tool, model):
    # HF pipeline output: {"chunks": [{"text": ..., "timestamp": [s, e]}, ...]}
    # With --timestamp word each chunk is one word; with chunk it is a span.
    chunks = data.get("chunks") or data.get("segments") or []
    segments, words = [], []
    for c in chunks:
        ts = c.get("timestamp") or [None, None]
        text = str(c.get("text", "")).strip()
        if not text:
            continue
        words.append({"word": text, "start": _f(ts[0]), "end": _f(ts[1]),
                      "speaker": c.get("speaker"), "score": _f(c.get("score"))})
    if words:
        segments = [{"start": words[0]["start"], "end": words[-1]["end"],
                     "speaker": None,
                     "text": " ".join(w["word"] for w in words), "words": words}]
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


def from_senko(data, tool, model):
    segments = [{
        "start": _f(s.get("start")), "end": _f(s.get("end")),
        "speaker": s.get("speaker"), "text": "", "words": [],
    } for s in (data.get("segments") or [])]
    return {"tool": tool, "model": model, "kind": "diarization",
            "speakers_detected": data.get("speakers_detected"),
            "segments": segments}


NORMALIZERS = {
    "whispermlx-medium-mlx-4bit": from_whispermlx,
    "insanely-fast-whisper-large-v3": from_insanely_fast,
    "senko-diarize": from_senko,
}
MODELS = {
    "whispermlx-medium-mlx-4bit": "mlx-community/whisper-medium-mlx-4bit",
    "insanely-fast-whisper-large-v3": "openai/whisper-large-v3",
    "senko-diarize": "senko (CAM++, per-turn embeddings)",
}


def normalize(tool, data):
    fn = NORMALIZERS.get(tool)
    if fn is None:
        raise ValueError(f"no normalizer for tool {tool!r}")
    return fn(data, tool, MODELS.get(tool, tool))


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--tool", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    with open(a.input, encoding="utf-8") as f:
        data = json.load(f)
    out = normalize(a.tool, data)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"normalized {a.tool}: {len(out['segments'])} segment(s) -> {a.out}")
