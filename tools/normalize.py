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


def from_sherpa_diarize(data, tool, model):
    # sherpa-onnx segment speaker ids are ints (0-based); stringify so a
    # speaker 0 label stays truthy downstream (score.py drops falsy labels).
    segments = []
    for s in (data.get("segments") or []):
        spk = s.get("speaker")
        segments.append({
            "start": _f(s.get("start")), "end": _f(s.get("end")),
            "speaker": str(spk) if spk is not None else None,
            "text": "", "words": [],
        })
    return {"tool": tool, "model": model, "kind": "diarization",
            "speakers_detected": data.get("num_speakers"),
            "segments": segments}


def from_whispercpp(data, tool, model):
    # whisper-cli -ojf (full JSON): {"transcription": [{"timestamps": {...},
    # "offsets": {"from": ms, "to": ms}, "text": "...", "tokens": [...]}]}
    # Tokens are BPE subwords (e.g. " bed" + "'s"), and -ml 1 puts one token
    # per entry. Words are reconstructed GLOBALLY: a token starting with a
    # space starts a new word, otherwise it continues the previous word.
    # Special tokens ([_BEG_], [_TT_52], ...) are dropped entirely.
    import re as _re
    entries = data.get("transcription") or []
    seg_words = {i: [] for i in range(len(entries))}
    seg_meta = []
    cur = None  # {word, start, end, speaker, seg}
    def flush():
        nonlocal cur
        if cur and cur["word"].strip():
            seg_words[cur["seg"]].append({"word": cur["word"], "start": cur["start"],
                                          "end": cur["end"], "speaker": cur["speaker"],
                                          "score": cur["score"]})
        cur = None
    for idx, seg in enumerate(entries):
        off = seg.get("offsets") or {}
        s0 = _f(off.get("from")); e0 = _f(off.get("to"))
        seg_meta.append({"start": s0 / 1000 if s0 is not None else None,
                         "end": e0 / 1000 if e0 is not None else None,
                         "speaker": seg.get("speaker")})
        for tok in seg.get("tokens") or []:
            raw_tok = str(tok.get("text", ""))
            if _re.fullmatch(r"\[.*_.*\]", raw_tok.strip()):
                continue  # special token: [_BEG_], [_TT_52], ...
            if not raw_tok.strip():
                continue
            toff = tok.get("offsets") or {}
            ts = _f(toff.get("from")); te = _f(toff.get("to"))
            t_start = ts / 1000 if ts is not None else seg_meta[idx]["start"]
            t_end = te / 1000 if te is not None else seg_meta[idx]["end"]
            if cur is None or raw_tok.startswith(" "):
                flush()
                cur = {"word": raw_tok.strip(), "start": t_start, "end": t_end,
                       "speaker": tok.get("speaker") or seg.get("speaker"),
                       "score": _f(tok.get("score")), "seg": idx}
            else:
                cur["word"] += raw_tok.strip()
                if t_end is not None:
                    cur["end"] = t_end
    flush()
    segments = []
    for idx, meta in enumerate(seg_meta):
        words = seg_words.get(idx) or []
        text = " ".join(w["word"] for w in words).strip()
        if not text and not words:
            continue
        segments.append({"start": meta["start"] if meta["start"] is not None else (words[0]["start"] if words else None),
                         "end": meta["end"] if meta["end"] is not None else (words[-1]["end"] if words else None),
                         "speaker": meta["speaker"], "text": text, "words": words})
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


def from_whisperkit(data, tool, model):
    # whisperkit-cli --report JSON: {segments:[{start,end,text,words:[{word,start,end,probability?}]}], text, ...}
    # Segment text carries special tokens (<|startoftranscript|>...) and a
    # leading '- ' list marker — strip both. Speaker appears only when
    # --diarization was used (key name varies: speaker/speakerId).
    import re as _re
    def clean(t):
        t = _re.sub(r"<\|[^|]*\|>", "", str(t or ""))
        return t.strip().lstrip("- ").strip()
    segments = []
    for seg in data.get("segments") or []:
        words = []
        for w in seg.get("words") or []:
            if isinstance(w, dict):
                words.append({"word": clean(w.get("word", w.get("text", ""))),
                              "start": _f(w.get("start")), "end": _f(w.get("end")),
                              "speaker": seg.get("speaker", seg.get("speakerId")),
                              "score": _f(w.get("probability", w.get("score")))})
        words = [w for w in words if w["word"]]
        segments.append({"start": _f(seg.get("start")), "end": _f(seg.get("end")),
                         "speaker": seg.get("speaker", seg.get("speakerId")),
                         "text": clean(seg.get("text")) or " ".join(w["word"] for w in words),
                         "words": words})
    return {"tool": tool, "model": model, "kind": "asr", "segments": segments}


def from_rttm(data, tool, model):
    # whisperkit-cli diarize --rttm-path output, captured as _plain_text by run_one.
    text = data.get("_plain_text", "") if isinstance(data, dict) else str(data)
    segments = []
    for line in str(text).splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[0] == "SPEAKER":
            try:
                start, dur = float(parts[3]), float(parts[4])
            except ValueError:
                continue
            segments.append({"start": start, "end": round(start + dur, 3),
                             "speaker": parts[7], "text": "", "words": []})
    segments.sort(key=lambda s: s["start"])
    return {"tool": tool, "model": model, "kind": "diarization",
            "speakers_detected": len({s['speaker'] for s in segments}), "segments": segments}


def from_fluid_asr(data, tool, model):
    # fluidaudiocli transcribe --output-json: {text, durationSeconds, wordTimings:[{word,startTime,endTime,confidence}]}
    words = [{"word": str(w.get("word", "")).strip(),
              "start": _f(w.get("startTime")), "end": _f(w.get("endTime")),
              "speaker": None, "score": _f(w.get("confidence"))}
             for w in (data.get("wordTimings") or [])]
    words = [w for w in words if w["word"]]
    dur = _f(data.get("durationSeconds"))
    seg = {"start": words[0]["start"] if words else 0.0,
           "end": words[-1]["end"] if words else dur,
           "speaker": None, "text": str(data.get("text", "")).strip(), "words": words}
    return {"tool": tool, "model": model, "kind": "asr", "segments": [seg] if (words or seg["text"]) else []}


def from_fluid_diarize(data, tool, model):
    # fluidaudiocli process --output: {speakerCount, segments:[{speakerId,startTimeSeconds,endTimeSeconds,embedding[256],qualityScore}]}
    segments = []
    for s in data.get("segments") or []:
        seg = {"start": _f(s.get("startTimeSeconds")), "end": _f(s.get("endTimeSeconds")),
               "speaker": str(s.get("speakerId", s.get("speaker"))), "text": "", "words": []}
        if isinstance(s.get("embedding"), list):
            seg["embedding"] = s["embedding"]  # preserved for embedding-similarity analysis
        segments.append(seg)
    segments.sort(key=lambda x: (x["start"] is None, x["start"] or 0))
    return {"tool": tool, "model": model, "kind": "diarization",
            "speakers_detected": data.get("speakerCount", len({s['speaker'] for s in segments})),
            "segments": segments}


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


def from_sherpa(data, tool, model):
    # Parakeet: {text, tokens, timestamps, durations} aligned by index.
    # Observed tokens start a word with a literal space (" Okay", " de" +
    # "ad"); the SentencePiece marker \u2581 is also handled. A token with
    # no word-start marker continues the previous word. Word end is
    # start + duration. Moonshine: {text} only, one untimed segment.
    if "moonshine" in tool:
        text = str(data.get("text", "")).strip()
        words = [{"word": w, "start": None, "end": None, "speaker": None,
                  "score": None} for w in text.split()]
        return {"tool": tool, "model": model, "kind": "asr",
                "segments": [{"start": None, "end": None, "speaker": None,
                              "text": text, "words": words}] if text else []}
    tokens = [str(t) for t in (data.get("tokens") or [])]
    stamps = data.get("timestamps") or []
    durs = data.get("durations") or []
    words = []
    cur = None
    for i, tok in enumerate(tokens):
        piece = tok.strip()
        if not piece:
            continue
        if piece.startswith("<") and piece.endswith(">"):
            continue
        starts_word = tok.startswith(" ") or tok.startswith("\u2581")
        start = _f(stamps[i]) if i < len(stamps) else None
        dur = _f(durs[i]) if i < len(durs) else None
        end = start + dur if start is not None and dur is not None else None
        clean = piece.lstrip("\u2581")
        if cur is None or starts_word:
            cur = {"word": clean, "start": start, "end": end,
                   "speaker": None, "score": None}
            words.append(cur)
        else:
            cur["word"] += clean
            if end is not None:
                cur["end"] = end
    words = [w for w in words if w["word"]]
    if not words:
        return {"tool": tool, "model": model, "kind": "asr", "segments": []}
    return {"tool": tool, "model": model, "kind": "asr", "segments": [{
        "start": words[0]["start"], "end": words[-1]["end"], "speaker": None,
        "text": " ".join(w["word"] for w in words), "words": words}]}


NORMALIZERS = {
    "whispermlx-medium-mlx-4bit": from_whispermlx,
    "whispermlx-large-v3-turbo": from_whispermlx,
    "whispermlx-large-v3-turbo-diarized": from_whispermlx,
    "mlx-whisper-large-v3-turbo": from_whispermlx,
    "whisperkit-turbo-ane": from_whisperkit,
    "whisperkit-turbo-cpuonly": from_whisperkit,
    "whisperkit-turbo-diarized": from_whisperkit,
    "whisperkit-diarize": from_rttm,
    "whisperkit-diarize3": from_rttm,
    "whisperkit-diarize-thr02": from_rttm,
    "whisperkit-diarize-thr03": from_rttm,
    "whisperkit-diarize-thr045": from_rttm,
    "apple-speech-analyzer-en": from_whispermlx,
    "fluidaudio-parakeet-ultra": from_fluid_asr,
    "fluidaudio-diarize-offline": from_fluid_diarize,
    "fluidaudio-diarize-streaming": from_fluid_diarize,
    "fluidaudio-diarize3": from_fluid_diarize,
    "whispercpp-large-v3-turbo-q5_0": from_whispercpp,
    "whispercpp-large-v3-turbo-q5_0-seg": from_whispercpp,
    "hex-parakeet-unified-en": from_hex,
    "hex-granite-speech-5.0": from_hex,
    "hex-sensevoice-small": from_hex,
    "hex-cohere-transcribe": from_hex,
    "hex-qwen3-asr-0-6b": from_hex,
    "hex-parakeet-v3": from_hex,
    "hex-whisper-large-v3-turbo": from_hex,
    "hex-nemotron-3-5": from_hex,
    "hex-qwen3-asr-1-7b": from_hex,
    "hex-orukeet": from_hex,
    "hex-fluid-speech-pro": from_hex,
    "hex-parakeet-ultra": from_hex,
    "hex-underdog-bark-3-pro": from_hex,
    "insanely-fast-whisper-large-v3": from_insanely_fast,
    "senko-diarize": from_senko,
    "sherpa-diarize": from_sherpa_diarize,
    "sherpa-diarize-t06": from_sherpa_diarize,
    "sherpa-diarize-t07": from_sherpa_diarize,
    "sherpa-diarize-t08": from_sherpa_diarize,
    "sherpa-parakeet-v3-int8": from_sherpa,
    "sherpa-moonshine-base-int8": from_sherpa,
}
MODELS = {
    "whispermlx-medium-mlx-4bit": "mlx-community/whisper-medium-mlx-4bit",
    "whispermlx-large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "whispermlx-large-v3-turbo-diarized": "mlx-community/whisper-large-v3-turbo + pyannote/speaker-diarization-community-1",
    "mlx-whisper-large-v3-turbo": "mlx-community/whisper-large-v3-turbo (mlx-whisper plain, timestamp-token word times)",
    "whisperkit-turbo-ane": "argmaxinc/whisperkit-coreml large-v3-v20240930_626MB (ANE default)",
    "whisperkit-turbo-cpuonly": "argmaxinc/whisperkit-coreml large-v3-v20240930_626MB (cpuOnly A/B)",
    "whisperkit-turbo-diarized": "argmaxinc/whisperkit-coreml large-v3-v20240930_626MB + SpeakerKit diarization",
    "whisperkit-diarize": "argmaxinc/speakerkit-coreml (standalone diarize, RTTM)",
    "whisperkit-diarize3": "argmaxinc/speakerkit-coreml (standalone diarize, forced --num-speakers 3)",
    "whisperkit-diarize-thr02": "argmaxinc/speakerkit-coreml (cluster-distance-threshold 0.2, auto count)",
    "whisperkit-diarize-thr03": "argmaxinc/speakerkit-coreml (cluster-distance-threshold 0.3, auto count)",
    "whisperkit-diarize-thr045": "argmaxinc/speakerkit-coreml (cluster-distance-threshold 0.45, auto count)",
    "apple-speech-analyzer-en": "Apple SpeechTranscriber en-US (SpeechAnalyzer, system asset)",
    "fluidaudio-parakeet-ultra": "FluidInference/parakeet-ultra-coreml via fluidaudiocli (ANE)",
    "fluidaudio-diarize-offline": "FluidAudio offline VBx diarization (pyannote seg + WeSpeaker, ANE)",
    "fluidaudio-diarize-streaming": "FluidAudio streaming diarization (auto count, ANE)",
    "fluidaudio-diarize3": "FluidAudio offline VBx forced --num-speakers 3 (configured variant)",
    "whispercpp-large-v3-turbo-q5_0": "ggml-large-v3-turbo-q5_0 (token mode -ml 1)",
    "whispercpp-large-v3-turbo-q5_0-seg": "ggml-large-v3-turbo-q5_0 (segment mode, no -ml)",
    "hex-parakeet-unified-en": "hex: parakeet-unified-en-0.6b (verify via hex model list)",
    "hex-granite-speech-5.0": "hex: granite-speech-5.0-470m (verify via hex model list)",
    "hex-sensevoice-small": "hex: sensevoice-small (verify via hex model list)",
    "hex-cohere-transcribe": "hex: cohere-transcribe (verify via hex model list)",
    "hex-qwen3-asr-0-6b": "hex: qwen3_asr06_b (verify via hex model list)",
    "hex-parakeet-v3": "hex: parakeet_v3 (verify via hex model list)",
    "hex-whisper-large-v3-turbo": "hex: whisper_large_v3_turbo (verify via hex model list)",
    "hex-nemotron-3-5": "hex: nemotron_3_5_asr (verify via hex model list)",
    "hex-qwen3-asr-1-7b": "hex: qwen3_asr_1_7b (verify via hex model list)",
    "hex-orukeet": "hex: orukeet (verify via hex model list)",
    "hex-fluid-speech-pro": "hex: fluid_speech_pro (verify via hex model list)",
    "hex-parakeet-ultra": "hex: parakeet_ultra (verify via hex model list)",
    "hex-underdog-bark-3-pro": "hex: underdog_bark_3_pro (verify via hex model list)",
    "insanely-fast-whisper-large-v3": "openai/whisper-large-v3",
    "senko-diarize": "senko (CAM++, per-turn embeddings)",
    "sherpa-diarize": "csukuangfj/sherpa-onnx-pyannote-segmentation-3-0 model.int8.onnx + wespeaker_en_voxceleb_resnet34_LM.onnx (FastClustering num_clusters=-1 threshold=0.5)",
    "sherpa-diarize-t06": "sherpa-onnx diarization FastClustering threshold=0.6 (auto count)",
    "sherpa-diarize-t07": "sherpa-onnx diarization FastClustering threshold=0.7 (auto count)",
    "sherpa-diarize-t08": "sherpa-onnx diarization FastClustering threshold=0.8 (auto count)",
    "sherpa-parakeet-v3-int8": "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8 (nemo_transducer, num_threads=4)",
    "sherpa-moonshine-base-int8": "csukuangfj/sherpa-onnx-moonshine-base-en-int8",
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
