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


def from_whispercpp(data, tool, model):
    # whisper-cli -ojf (full JSON): {"transcription": [{"timestamps": {...},
    # "offsets": {"from": ms, "to": ms}, "text": "...", "tokens": [...]}]}
    # With -ml 1 each transcription entry is a single token/word.
    segments = []
    for seg in data.get("transcription") or []:
        off = seg.get("offsets") or {}
        start = _f(off.get("from"))
        start = start / 1000 if start is not None else None
        end = _f(off.get("to"))
        end = end / 1000 if end is not None else None
        words = []
        for tok in seg.get("tokens") or []:
            toff = tok.get("offsets") or {}
            ts = _f(toff.get("from"))
            te = _f(toff.get("to"))
            words.append({
                "word": str(tok.get("text", "")).strip(),
                "start": ts / 1000 if ts is not None else start,
                "end": te / 1000 if te is not None else end,
                "speaker": tok.get("speaker") or seg.get("speaker"),
                "score": _f(tok.get("score")),
            })
        words = [w for w in words if w["word"]]
        text = str(seg.get("text", "")).strip() or " ".join(w["word"] for w in words)
        if not words and text:
            words = [{"word": text, "start": start, "end": end,
                      "speaker": seg.get("speaker"), "score": None}]
        segments.append({"start": start, "end": end,
                         "speaker": seg.get("speaker"), "text": text, "words": words})
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


def from_hex(data, tool, model):
    # hex transcribe --json: exact shape to be confirmed from first sample;
    # defensively handle {text}, {segments/transcript: [...]}, and plain text
    # captured as {"_plain_text": ...} by run_one. Times stay null unless the
    # payload actually carries them — never invented.
    if isinstance(data, dict) and "_plain_text" in data:
        text = str(data["_plain_text"]).strip()
        words = [{"word": w, "start": None, "end": None, "speaker": None, "score": None}
                 for w in text.split()]
        return {"tool": tool, "model": model, "kind": "asr",
                "segments": [{"start": None, "end": None, "speaker": None,
                              "text": text, "words": words}] if text else []}
    segments = []
    items = []
    if isinstance(data, dict):
        for key in ("segments", "transcript", "chunks", "results"):
            if isinstance(data.get(key), list):
                items = data[key]
                break
        if not items and data.get("text"):
            items = [{"text": data["text"], "start": data.get("start"), "end": data.get("end")}]
    elif isinstance(data, list):
        items = data
    for it in items:
        if not isinstance(it, dict):
            continue
        text = str(it.get("text", "")).strip()
        if not text:
            continue
        words = []
        for w in it.get("words") or []:
            if isinstance(w, dict):
                words.append({"word": str(w.get("word", w.get("text", ""))).strip(),
                              "start": _f(w.get("start")), "end": _f(w.get("end")),
                              "speaker": w.get("speaker"), "score": _f(w.get("score"))})
        if not words:
            words = [{"word": tok, "start": None, "end": None, "speaker": it.get("speaker"), "score": None}
                     for tok in text.split()]
        segments.append({"start": _f(it.get("start")), "end": _f(it.get("end")),
                         "speaker": it.get("speaker"), "text": text, "words": words})
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


NORMALIZERS = {
    "whispermlx-medium-mlx-4bit": from_whispermlx,
    "whispermlx-large-v3-turbo": from_whispermlx,
    "whispermlx-large-v3-turbo-diarized": from_whispermlx,
    "whispercpp-large-v3-turbo-q5_0": from_whispercpp,
    "hex-parakeet-unified-en": from_hex,
    "hex-granite-speech-5.0": from_hex,
    "hex-sensevoice-small": from_hex,
    "hex-cohere-transcribe": from_hex,
    "insanely-fast-whisper-large-v3": from_insanely_fast,
    "senko-diarize": from_senko,
}
MODELS = {
    "whispermlx-medium-mlx-4bit": "mlx-community/whisper-medium-mlx-4bit",
    "whispermlx-large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "whispermlx-large-v3-turbo-diarized": "mlx-community/whisper-large-v3-turbo + pyannote/speaker-diarization-community-1",
    "whispercpp-large-v3-turbo-q5_0": "ggml-large-v3-turbo-q5_0",
    "hex-parakeet-unified-en": "hex: parakeet-unified-en-0.6b (verify via hex model list)",
    "hex-granite-speech-5.0": "hex: granite-speech-5.0-470m (verify via hex model list)",
    "hex-sensevoice-small": "hex: sensevoice-small (verify via hex model list)",
    "hex-cohere-transcribe": "hex: cohere-transcribe (verify via hex model list)",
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
