#!/usr/bin/env python3
"""Smoke tests with made-up transcripts (no media, milliseconds of CPU).

Run: python3 tools/test_smoke.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import embedding_similarity as emb  # noqa: E402
import import_earcheck  # noqa: E402
import normalize as normalize_mod  # noqa: E402
import score as score_mod  # noqa: E402

REF = {"segments": [
    {"start": 0.0, "end": 2.0, "speaker": "A", "text": "Hello there friend",
     "words": [{"word": "Hello", "start": 0.0, "end": 0.5, "speaker": "A"},
               {"word": "there", "start": 0.5, "end": 1.0, "speaker": "A"},
               {"word": "friend", "start": 1.0, "end": 1.5, "speaker": "A"}]},
    {"start": 2.5, "end": 4.0, "speaker": "B", "text": "Hello back",
     "words": [{"word": "Hello", "start": 2.5, "end": 3.0, "speaker": "B"},
               {"word": "back", "start": 3.0, "end": 3.5, "speaker": "B"}]},
]}


def test_perfect():
    out = score_mod.score_docs(REF, REF)
    assert out["wer"] == 0.0, out
    assert out["diarization"]["speaker_label_accuracy"] == 1.0, out
    assert out["word_start_error"]["mean_seconds"] == 0.0, out


def test_one_wrong_word_and_swapped_speakers():
    hyp = {"segments": [
        {"start": 0.1, "end": 2.0, "speaker": "X", "text": "Hello there fiend",
         "words": [{"word": "Hello", "start": 0.2, "end": 0.5, "speaker": "X"},
                   {"word": "there", "start": 0.5, "end": 1.0, "speaker": "X"},
                   {"word": "fiend", "start": 1.0, "end": 1.5, "speaker": "X"}]},
        {"start": 2.5, "end": 4.0, "speaker": "Y", "text": "Hello back",
         "words": [{"word": "Hello", "start": 2.6, "end": 3.0, "speaker": "Y"},
                   {"word": "back", "start": 3.0, "end": 3.5, "speaker": "Y"}]},
    ]}
    out = score_mod.score_docs(REF, hyp)
    assert out["reference_words"] == 5 and out["hypothesis_words"] == 5, out
    assert out["wer"] == 0.2, out  # 1 substitution / 5 words
    # swapped labels are fine after best mapping
    assert out["diarization"]["speaker_label_accuracy"] == 1.0, out
    assert out["diarization"]["best_speaker_mapping_hyp_to_ref"] == {"X": "A", "Y": "B"}, out
    assert out["word_start_error"]["n"] == 4, out  # 'friend' unmatched


def test_sung_dialogue_only():
    ref = {"segments": [
        {"start": 0.0, "end": 2.0, "speaker": "A", "sung": True,
         "text": "Bom be dom bum bongos",
         "words": [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3, "speaker": "A"}
                   for i, w in enumerate(["Bom", "be", "dom", "bum", "bongos"]) ]},
        {"start": 2.5, "end": 4.0, "speaker": "A", "sung": False,
         "text": "Hello there",
         "words": [{"word": "Hello", "start": 2.5, "end": 3.0, "speaker": "A"},
                   {"word": "there", "start": 3.0, "end": 3.5, "speaker": "A"}]},
    ]}
    hyp = {"segments": [
        {"start": 0.0, "end": 2.0, "speaker": None, "text": "Bumbadumbadum",
         "words": [{"word": "Bumbadumbadum", "start": 0.2, "end": 1.8, "speaker": None}]},
        {"start": 2.5, "end": 4.0, "speaker": None, "text": "Hello there",
         "words": [{"word": "Hello", "start": 2.5, "end": 3.0, "speaker": None},
                   {"word": "there", "start": 3.0, "end": 3.5, "speaker": None}]},
    ]}
    out = score_mod.score_docs(ref, hyp)
    assert out["wer"] > 0, out
    assert out["wer_dialogue_only"] == 0.0, out
    assert out["dialogue_only_counts"]["sung_reference_segments_excluded"] == 1, out
    # Untimed hypothesis blob: dialogue-only must become null, not a number.
    hyp_untimed = {"segments": [{"start": None, "end": None, "speaker": None,
                                  "text": "Bumbadum Hello there", "words": []}]}
    out_u = score_mod.score_docs(ref, hyp_untimed)
    assert out_u["wer_dialogue_only"] is None, out_u
    assert "no segment/word times" in out_u["dialogue_only_note"], out_u


def test_embeddings():
    payload = {
        "speakers_detected": 2,
        "speaker_centroids": {"S1": [1.0, 0.0], "S2": [0.0, 1.0]},
        "turns": [
            {"speaker": "S1", "start": 0, "end": 1, "vector": [1.0, 0.0]},
            {"speaker": "S1", "start": 1, "end": 2, "vector": [0.9, 0.1]},
            {"speaker": "S2", "start": 2, "end": 3, "vector": [0.0, 1.0]},
        ],
    }
    out = emb.analyse(payload)
    assert out["centroid_cosine_between_speakers"]["S1 vs S2"] == 0.0, out
    assert out["turn_cosine_same_speaker"]["n"] == 1, out
    assert out["turn_cosine_different_speakers"]["n"] == 2, out


def test_import_earcheck_split():
    seg = {"start": 10.96, "end": 14.64, "speaker": "DAD", "sung": True,
           "text": "Daddle-da! \n\nBINGO: Dad, I want to be the piano."}
    parts = import_earcheck.split_segment(seg)
    assert len(parts) == 2, parts
    assert parts[0][0] == "DAD" and parts[0][1] is True, parts
    assert parts[1][0] == "BINGO" and parts[1][1] is False, parts
    assert parts[1][2] == "Dad, I want to be the piano.", parts
    seg2 = {"start": 9, "end": 11.4, "speaker": "DAD", "sung": False,
            "text": "Phew, done! - \n\nbingo Thanks, Dad."}
    parts2 = import_earcheck.split_segment(seg2)
    assert [p[0] for p in parts2] == ["DAD", "BINGO"], parts2
    seg3 = {"start": 1.32, "end": 3.56, "speaker": "UNKNOWN", "sung": False,
            "text": "Thanks, big fella.\n\ndad: Don't call me big fella."}
    parts3 = import_earcheck.split_segment(seg3)
    assert [p[0] for p in parts3] == ["UNKNOWN", "DAD"], parts3


def test_whispercpp_and_hex_normalizers():
    wc = {"transcription": [
        {"offsets": {"from": 0, "to": 100}, "text": "",
         "tokens": [{"text": "[_BEG_]", "offsets": {"from": 0, "to": 100}}]},
        {"offsets": {"from": 0, "to": 1200}, "text": " Hello",
         "tokens": [{"text": " Hello", "offsets": {"from": 0, "to": 1200}}]},
        {"offsets": {"from": 1200, "to": 2000}, "text": " there",
         "tokens": [{"text": " there", "offsets": {"from": 1200, "to": 2000}}]},
        {"offsets": {"from": 2000, "to": 2400}, "text": " bed",
         "tokens": [{"text": " bed", "offsets": {"from": 2000, "to": 2400}}]},
        {"offsets": {"from": 2400, "to": 2600}, "text": "'s",
         "tokens": [{"text": "'s", "offsets": {"from": 2400, "to": 2600}}]},
    ]}
    out = normalize_mod.normalize("whispercpp-large-v3-turbo-q5_0", wc)
    words_flat = [w["word"] for s in out["segments"] for w in s["words"]]
    assert words_flat == ["Hello", "there", "bed's"], words_flat
    assert out["segments"][0]["words"][0]["start"] == 0.0, out
    hx = {"_plain_text": "hello there friend"}
    out2 = normalize_mod.normalize("hex-parakeet-unified-en", hx)
    assert out2["segments"][0]["text"] == "hello there friend", out2
    wk = {"segments": [{"start": 0.08, "end": 0.98,
                        "text": "<|startoftranscript|><|en|> - Okay, bed's in.<|1.36|>",
                        "words": [{"word": "Okay,", "start": 0.08, "end": 0.5, "probability": 0.9},
                                  {"word": "bed's", "start": 0.5, "end": 0.9, "probability": 0.8},
                                  {"word": "in.", "start": 0.9, "end": 0.98, "probability": 0.99}]}]}
    out3 = normalize_mod.normalize("whisperkit-turbo-ane", wk)
    assert out3["segments"][0]["text"] == "Okay, bed's in.", out3
    assert out3["segments"][0]["words"][0]["score"] == 0.9, out3
    rttm = {"_plain_text": "SPEAKER clip-01 1 0.000 2.500 <NA> <NA> 0 <NA> <NA>\nSPEAKER clip-01 1 2.500 1.000 <NA> <NA> 1 <NA> <NA>\n"}
    out4 = normalize_mod.normalize("whisperkit-diarize", rttm)
    assert [s["speaker"] for s in out4["segments"]] == ["0", "1"], out4
    assert out4["segments"][0]["end"] == 2.5, out4
    assert out2["segments"][0]["start"] is None, out2


def test_sherpa_normalizers():
    # Observed parakeet token shape: word-start pieces carry a leading
    # space (" de" + "ad"), continuations have none; the SentencePiece
    # marker is also a word start. Times come from timestamps+durations.
    pk = {"text": "Hello there bed's",
          "tokens": ["\u2581Hello", " there", " bed", "'s"],
          "timestamps": [0.0, 0.5, 1.0, 1.4],
          "durations": [0.4, 0.4, 0.3, 0.2]}
    out = normalize_mod.normalize("sherpa-parakeet-v3-int8", pk)
    seg = out["segments"][0]
    assert [w["word"] for w in seg["words"]] == ["Hello", "there", "bed's"], seg
    assert seg["words"][2]["start"] == 1.0 and abs(seg["words"][2]["end"] - 1.6) < 1e-9, seg
    assert seg["start"] == 0.0 and abs(seg["end"] - 1.6) < 1e-9, seg
    ms = {"text": "hello there friend"}
    out2 = normalize_mod.normalize("sherpa-moonshine-base-int8", ms)
    assert out2["segments"][0]["text"] == "hello there friend", out2
    assert out2["segments"][0]["start"] is None, out2
    assert out2["segments"][0]["words"][0]["start"] is None, out2


def test_sherpa_diarize_normalizer():
    raw = {"segments": [
        {"start": 0.0, "end": 1.5, "speaker": 0},
        {"start": 1.5, "end": 3.0, "speaker": 1},
        {"start": 3.0, "end": 4.0, "speaker": 0}],
        "num_speakers": 2, "num_segments": 3}
    out = normalize_mod.normalize("sherpa-diarize", raw)
    assert out["kind"] == "diarization", out
    assert out["speakers_detected"] == 2, out
    assert [s["speaker"] for s in out["segments"]] == ["0", "1", "0"], out
    assert all(s["text"] == "" and s["words"] == [] for s in out["segments"]), out
    assert out["segments"][1]["start"] == 1.5 and out["segments"][1]["end"] == 3.0, out


def test_fluid_normalizers():
    asr = {"text": "Hello world", "durationSeconds": 2.0,
           "wordTimings": [{"word": "Hello", "startTime": 0, "endTime": 0.5, "confidence": 0.9},
                           {"word": "world", "startTime": 0.5, "endTime": 1.0, "confidence": 0.8}]}
    out = normalize_mod.normalize("fluidaudio-parakeet-ultra", asr)
    assert [w["word"] for w in out["segments"][0]["words"]] == ["Hello", "world"], out
    assert out["segments"][0]["words"][1]["score"] == 0.8, out
    diar = {"speakerCount": 2, "segments": [
        {"speakerId": "S1", "startTimeSeconds": 0, "endTimeSeconds": 1, "embedding": [1.0, 0.0]},
        {"speakerId": "S2", "startTimeSeconds": 1, "endTimeSeconds": 2, "embedding": [0.0, 1.0]}]}
    out2 = normalize_mod.normalize("fluidaudio-diarize-offline", diar)
    assert [s["speaker"] for s in out2["segments"]] == ["S1", "S2"], out2
    assert out2["segments"][0]["embedding"] == [1.0, 0.0], out2
    sim = emb.analyse(out2)
    assert sim["centroid_cosine_between_speakers"]["S1 vs S2"] == 0.0, sim


if __name__ == "__main__":
    test_perfect()
    test_one_wrong_word_and_swapped_speakers()
    test_sung_dialogue_only()
    test_import_earcheck_split()
    test_whispercpp_and_hex_normalizers()
    test_sherpa_normalizers()
    test_sherpa_diarize_normalizer()
    test_fluid_normalizers()
    test_embeddings()
    print("SMOKE OK")
