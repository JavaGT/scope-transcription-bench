#!/usr/bin/env python3
"""Score a normalised transcript against a hand-checked reference.

Metrics (see docs/METHOD.md): WER, CER, word/segment timing error,
speaker label accuracy under the best speaker mapping, speaker count
error, and a simple frame-wise speaker disagreement share.
Standard library only. Missing data is reported as null with a reason.
"""
import argparse
import difflib
import itertools
import json
import re
import unicodedata


def norm_word(w):
    w = unicodedata.normalize("NFKC", str(w)).lower()
    w = re.sub(r"[^\w\s']", " ", w, flags=re.UNICODE)
    return w.strip()


def words_of(doc):
    out = []
    for seg in doc.get("segments") or []:
        ws = seg.get("words") or []
        if ws:
            for w in ws:
                out.append({"text": norm_word(w.get("word", "")),
                            "start": w.get("start"), "end": w.get("end"),
                            "speaker": w.get("speaker") or seg.get("speaker")})
        else:
            for tok in str(seg.get("text", "")).split():
                out.append({"text": norm_word(tok), "start": None, "end": None,
                            "speaker": seg.get("speaker")})
    return [w for w in out if w["text"]]


def edit_distance(a, b):
    if len(a) > len(b):
        a, b = b, a
    prev = list(range(len(a) + 1))
    for j, bj in enumerate(b, 1):
        cur = [j]
        for i, ai in enumerate(a, 1):
            cur.append(min(prev[i] + 1, cur[i - 1] + 1, prev[i - 1] + (ai != bj)))
        prev = cur
    return prev[-1]


def wer_cer(ref_words, hyp_words):
    ref = [w["text"] for w in ref_words]
    hyp = [w["text"] for w in hyp_words]
    wer = None
    if ref:
        wer = round(edit_distance(ref, hyp) / len(ref), 4)
    ref_text = " ".join(ref)
    hyp_text = " ".join(hyp)
    cer, cer_reason = None, None
    if len(ref_text) * len(hyp_text) > 4_000_000:
        cer_reason = "skipped: text too long for exact char DP, score per clip"
    elif ref_text:
        cer = round(edit_distance(list(ref_text), list(hyp_text)) / len(ref_text), 4)
    return wer, cer, cer_reason


def matched_pairs(ref_words, hyp_words):
    """Word pairs (ref_i, hyp_i) judged equal by sequence alignment."""
    tuples = []
    sm = difflib.SequenceMatcher(
        None, [w["text"] for w in ref_words], [w["text"] for w in hyp_words],
        autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                tuples.append((ref_words[i1 + k], hyp_words[j1 + k]))
    return tuples


def timing_errors(ref_words, hyp_words):
    errs, seg_errs = [], []
    for r, h in matched_pairs(ref_words, hyp_words):
        if r.get("start") is not None and h.get("start") is not None:
            errs.append(abs(float(r["start"]) - float(h["start"])))
    def stats(vals):
        if not vals:
            return None
        s = sorted(vals)
        return {"n": len(s), "mean_seconds": round(sum(s) / len(s), 4),
                "median_seconds": round(s[len(s) // 2], 4),
                "max_seconds": round(s[-1], 4)}
    return {
        "word_start_error": stats(errs),
        "word_start_error_reason": None if errs else
        "reference or hypothesis has no matched word times",
    }


def speaker_at(segments, t):
    for s in segments:
        if s.get("start") is not None and s.get("end") is not None \
                and float(s["start"]) <= t <= float(s["end"]):
            return s.get("speaker")
    return None


def best_speaker_mapping(ref_doc, hyp_doc):
    ref_segs = ref_doc.get("segments") or []
    hyp_segs = hyp_doc.get("segments") or []
    ref_spk = sorted({s.get("speaker") for s in ref_segs if s.get("speaker")})
    hyp_spk = sorted({s.get("speaker") for s in hyp_segs if s.get("speaker")})
    if not ref_spk or not hyp_spk:
        return {}, None
    # frame votes per (ref, hyp) speaker pair, midpoints of ref segments
    votes = {}
    for s in ref_segs:
        if s.get("start") is None or s.get("end") is None:
            continue
        hs = speaker_at(hyp_segs, (float(s["start"]) + float(s["end"])) / 2)
        if hs:
            votes[(s.get("speaker"), hs)] = votes.get((s.get("speaker"), hs), 0) + 1
    best, best_score = None, -1
    if len(ref_spk) <= 6 and len(hyp_spk) <= 6:
        # try every assignment of hyp speakers to ref speakers (with None pad)
        for perm in itertools.permutations(ref_spk + [None] * max(0, len(hyp_spk) - len(ref_spk)), len(hyp_spk)):
            mapping = dict(zip(hyp_spk, perm))
            score = sum(v for (r, h), v in votes.items() if mapping.get(h) == r)
            if score > best_score:
                best, best_score = mapping, score
    else:
        mapping, used = {}, set()
        for (r, h), _ in sorted(votes.items(), key=lambda kv: -kv[1]):
            if h not in mapping and r not in used:
                mapping[h] = r
                used.add(r)
        best = mapping
    return best, votes


def diarization_metrics(ref_doc, hyp_doc):
    ref_segs = ref_doc.get("segments") or []
    hyp_segs = hyp_doc.get("segments") or []
    mapping, _ = best_speaker_mapping(ref_doc, hyp_doc)
    correct = total = leftover = 0
    for s in ref_segs:
        if s.get("start") is None or s.get("end") is None or not s.get("speaker"):
            continue
        total += 1
        hs = speaker_at(hyp_segs, (float(s["start"]) + float(s["end"])) / 2)
        if hs is not None and mapping.get(hs) == s.get("speaker"):
            correct += 1
    ref_spk = {s.get("speaker") for s in ref_segs if s.get("speaker")}
    hyp_spk = {s.get("speaker") for s in hyp_segs if s.get("speaker")}
    # frame disagreement over the union horizon, 0.1 s steps
    horizon = 0.0
    for s in ref_segs + hyp_segs:
        if s.get("end") is not None:
            horizon = max(horizon, float(s["end"]))
    frame_err = None
    if horizon > 0 and ref_spk and hyp_spk:
        frames = bad = 0
        t = 0.05
        while t < horizon:
            rs = speaker_at(ref_segs, t)
            hs = speaker_at(hyp_segs, t)
            hm = mapping.get(hs) if hs else None
            if rs or hm:
                frames += 1
                if rs != hm:
                    bad += 1
            t += 0.1
        frame_err = round(bad / frames, 4) if frames else None
    return {
        "speaker_label_accuracy": (round(correct / total, 4) if total and hyp_spk else None),
        "speaker_label_accuracy_reason": None if hyp_spk else "hypothesis carries no speaker labels (ASR-only run); diarization is scored from the dedicated diarization tool run",
        "segments_compared": total,
        "best_speaker_mapping_hyp_to_ref": mapping,
        "ref_speaker_count": len(ref_spk),
        "hyp_speaker_count": len(hyp_spk),
        "speaker_count_error": len(hyp_spk) - len(ref_spk),
        "frame_speaker_error_0.1s": frame_err,
        "frame_speaker_error_note": "simple transparent DER-style frame disagreement after best mapping; not the NIST DER",
    }


def score_docs(ref, hyp):
    rw, hw = words_of(ref), words_of(hyp)
    wer, cer, cer_reason = wer_cer(rw, hw)
    out = {
        "reference_words": len(rw),
        "hypothesis_words": len(hw),
        "wer": wer,
        "cer": cer,
    }
    if not hw:
        out["wer"] = None
        out["cer"] = None
        out["wer_cer_reason"] = "hypothesis carries no words (diarization-only run); word scores come from the ASR tool runs"
    if cer_reason:
        out["cer_reason"] = cer_reason
    # Dialogue-only scores: sung (chorus/scat) reference segments excluded.
    # Subtitle syllable slicing of singing is arbitrary ("Bom-be-dom" vs
    # "Bumbadumbadum"), so all-in WER alone would mostly measure that.
    sung_segs = [s for s in (ref.get("segments") or []) if s.get("sung")]
    if sung_segs:
        intervals = [(float(s["start"]), float(s["end"]))
                     for s in sung_segs if s.get("start") is not None and s.get("end") is not None]
        def in_sung(t):
            return t is not None and any(a <= t <= b for a, b in intervals)
        ref_d = {"segments": [s for s in (ref.get("segments") or []) if not s.get("sung")]}
        hyp_d = {"segments": [s for s in (hyp.get("segments") or [])
                              if not (s.get("start") is not None and s.get("end") is not None
                                      and in_sung((float(s["start"]) + float(s["end"])) / 2))]}
        rw_d, hw_d = words_of(ref_d), words_of(hyp_d)
        hyp_timed = any(w.get("start") is not None for w in hw_d)
        if hw_d and not hyp_timed:
            # Untimed hypothesis (e.g. Hex plain-text blob): sung passages
            # cannot be excluded from it, so a dialogue-only number would
            # be fiction. Report null with the reason instead.
            out["wer_dialogue_only"] = None
            out["cer_dialogue_only"] = None
            out["dialogue_only_counts"] = {"reference_words": len(rw_d),
                                           "hypothesis_words": len(hw_d),
                                           "sung_reference_segments_excluded": len(sung_segs)}
            out["dialogue_only_note"] = "null: hypothesis carries no segment/word times (untimed blob), so sung passages cannot be excluded from it; use all-in WER for this tool"
        else:
            wer_d, cer_d, _ = wer_cer(rw_d, hw_d) if hw_d else (None, None, None)
            out["wer_dialogue_only"] = wer_d
            out["cer_dialogue_only"] = cer_d
            out["dialogue_only_counts"] = {"reference_words": len(rw_d),
                                           "hypothesis_words": len(hw_d),
                                           "sung_reference_segments_excluded": len(sung_segs)}
            out["dialogue_only_note"] = "hypothesis segments whose midpoint falls inside a sung reference segment are excluded"
    else:
        out["wer_dialogue_only"] = out["wer"]
        out["cer_dialogue_only"] = out["cer"]
        out["dialogue_only_note"] = "no sung segments in reference; dialogue-only equals all-in"
    out.update(timing_errors(rw, hw))
    # segment timing: ref segments matched to best-overlapping hyp segment
    start_errs, end_errs = [], []
    for rs in ref.get("segments") or []:
        if rs.get("start") is None:
            continue
        best, best_ov = None, 0.0
        for hs in hyp.get("segments") or []:
            if hs.get("start") is None or hs.get("end") is None:
                continue
            ov = max(0.0, min(float(rs["end"]), float(hs["end"]))
                     - max(float(rs["start"]), float(hs["start"])))
            if ov > best_ov:
                best, best_ov = hs, ov
        if best:
            start_errs.append(abs(float(rs["start"]) - float(best["start"])))
            end_errs.append(abs(float(rs["end"]) - float(best["end"])))
    def seg_stats(vals):
        return ({"n": len(vals), "mean_seconds": round(sum(vals) / len(vals), 4)}
                if vals else None)
    out["segment_timing"] = {
        "start_error": seg_stats(start_errs),
        "end_error": seg_stats(end_errs),
        "note": "matched by maximum overlap; null when no overlapping segments carry times",
    }
    out["diarization"] = diarization_metrics(ref, hyp)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", required=True)
    p.add_argument("--hypothesis", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    with open(a.reference, encoding="utf-8") as f:
        ref = json.load(f)
    with open(a.hypothesis, encoding="utf-8") as f:
        hyp = json.load(f)
    result = score_docs(ref, hyp)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
