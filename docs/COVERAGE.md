# Coverage audit 2026-12-11 — what is benchmarked, what is not

Machines: **Admin MacBook Air** (M1, 8 GB, 25→23 GiB free) and
**Server Mac mini** (M4, 16 GB, ~14 GiB free home disk; Hex store on Bard).
Most Bluey runs are on the Mac mini (labelled in every `run.json`);
Admin runs are labelled too. “Clips” = 3 hand-checked Bluey clip-01s
(55 s each) + synthetic clip-01 (Admin) / clip-01-srv (Mac mini).

## Dimension coverage

| Dimension | Status |
| --- | --- |
| ASR word accuracy (WER/CER) | **Broad.** 20+ tool/model combos on clips; best-5 on full episodes. See README waves 1–10. |
| Segment timing | **Measured** for every timed tool (mean start/end error vs cue times). |
| Word timing accuracy vs truth | **Not measurable yet** — references have cue times only, no word times. Proxy done: inter-tool word-start *agreement* (`tools/word_timing_agreement.py`): whispermlx medium↔turbo alignment is identical (median diff 0.0 s); sherpa-Parakeet vs whispermlx median ≈0.07–0.08 s; whisper.cpp vs whispermlx median 0.27–0.63 s (systematic method offset, token onset vs forced alignment). S01 sung sections diverge most (p90 up to ~5 s). |
| Diarization accuracy | **Scoreable on clips** (hand-checked speakers) + synthetic: Senko 62.5/57.7/65.4% (S01/S02/S03 clips), synthetic 100%; sherpa-diarize 33.3/34.6/46.2%, synthetic 100%. Full-episode diarization = counts only (refs are drafts without speakers). |
| Speaker embeddings (within clip/episode) | **Senko only:** same-vs-different cosine separation measured everywhere (weak on kids: ~0.62–0.68 vs 0.47–0.56 full, vs 0.90/0.45 synthetic). sherpa embedding vectors are not exposed by its diarizer output — not scored. pyannote embeddings not tested (gated). |
| Speaker identification across episodes | **New 2026-12-11** (`tools/cross_episode_embeddings.py` on committed Senko full-episode centroids): three cross-episode clusters match at cosine **0.92–0.94** (e.g. s01:SPEAKER_03 ~ s02:SPEAKER_02 ~ s03:SPEAKER_03; s01:SPEAKER_04 ~ s02:SPEAKER_03 ~ s03:SPEAKER_02; s01:01/s02:01/s03:01 all mutual ≥0.89). Centroid-level identity is strong even though per-turn separation is weak — averaging many turns cleans the noise. Extra S01 clusters (05/06) are weaker fragments. |
| Speed / peak memory / load | **Every run** records elapsed, peak RSS (+ macOS footprint), guard load/idle/thermal. Caveats: Hex RSS = wrapper only (service process unmeasured); sherpa `time_l_real_seconds` field has a known parse quirk (use elapsed). |

## Tool × machine coverage (ASR unless noted)

| Tool/model | Mac mini (M4) | Admin MacBook (M1/8GB) |
| --- | --- | --- |
| whispermlx medium-4bit | clips ✔ | synthetic ✔, Bluey clips queued (wave below) |
| whispermlx large-v3-turbo | clips + full + synthetic-srv ✔ | synthetic no; Bluey queued (1.5 GB download rotation) |
| whispermlx large-v3 (full) | not run (2.9 GB model) | not run (RAM-risky) |
| whispermlx + pyannote `--diarize` | not run (no HF token there) | **probe queued** below (token in local Scope `.env`) |
| mlx-whisper (plain CLI) | not run | not run (adapter + shared turbo cache; queued) |
| insanely-fast-whisper large-v3 MPS | not run | synthetic **timeout 900 s recorded**; Bluey not attempted (same combo) |
| whisper.cpp turbo-q5_0 (token + seg) | clips + full (seg) ✔ | not installed — queued (brew + 547 MB, one-at-a-time rotation) |
| sherpa-onnx Parakeet int8 | clips ✔ (models deleted after, rotation) | queued (venv + 640 MB rotation) |
| sherpa-onnx Moonshine int8 | clips ✔ (deleted after) | queued (274 MB rotation) after Parakeet |
| sherpa-onnx SenseVoice / Canary | not run (Hex SenseVoice covers SenseVoice weights) | not run |
| Hex (13 models) | clips ✔ all 13; full ✔ Qwen3-0.6B + Parakeet Unified | not installed (44 MB app + ~700 MB/model rotation; dictation-shortcut clash caution — only if wanted) |
| Handy app itself | absent | installed 0.10.3, **no file CLI exists** (models benched via equivalents) |
| Senko diarization+embeddings | clips + full + synthetic ✔ | synthetic ✔ (100%), S03 clip ✔ (65.4%, identical to Mac mini), S01/S02 clips queued |
| sherpa-diarize | clips + full + synthetic ✔ | not run (26 MB models, easy add) |
| pyannote diarization | blocked (gated/token) | probe queued (below) |
| DiariZen / Sortformer / NeMo | skipped: NC weights / GPU-class installs (recorded in RESEARCH) | skipped |
| Vosk | skipped: no macOS wheel | skipped |
| faster-whisper distil | not run (1.4 GB, deprioritised vs whisper.cpp) | not run |
| Voxtral / Kyutai / Seamless | skipped: streaming/no CLI, 2.3–8.8 GB, NC licence | skipped |
| WhisperX / OpenAI-whisper | skipped: dominated by whispermlx/whisper.cpp on Mac | skipped |

## Admin wave queue (exact, resume when this Mac is calm — guard decides)

Full Bluey WAVs are already on Admin (`work/bluey-from-server/`, git-ignored,
hash-verified) and clip slices at `work/bluey/season-XX/sXXeYY/clip-01.wav`.
Episode label for Admin receipts: `bluey/season-XX/sXXeYY/clip-01-admin`;
score vs the hand-checked `references/bluey/season-XX/sXXeYY/clip-01/reference.json`.
S03 Senko already done (65.4%, matches Mac mini exactly).

```bash
cd ~/Development/scope-transcription-bench
# 1. Senko remaining clips (venv already on Admin)
for spec in "season-01 s01e01" "season-02 s02e01"; do set -- $spec
  python3 tools/run_one.py --tool senko-diarize --episode bluey/$1/$2/clip-01-admin \
    --audio work/bluey/$1/$2/clip-01.wav --timeout 600; done
# 2. whispermlx medium clips (model cached), then turbo clips (1.5 GB download once)
for spec in "season-03 s03e01" "season-01 s01e01" "season-02 s02e01"; do set -- $spec
  python3 tools/run_one.py --tool whispermlx-medium-mlx-4bit --episode bluey/$1/$2/clip-01-admin \
    --audio work/bluey/$1/$2/clip-01.wav --timeout 600; done
# 3. pyannote probe (token from local Scope .env into env only; receipt never stores it)
set -a; . ~/scope-transcription/.env; set +a
python3 tools/run_one.py --tool whispermlx-large-v3-turbo-diarized \
  --episode bluey/season-03/s03e01/clip-01-admin --audio work/bluey/season-03/s03e01/clip-01.wav --timeout 900
#    ^ if gated/403 in run.log: record + stop; if done: run other clips + synthetic.
# 4. whisper.cpp (brew install whisper-cpp; model 547MB to work/models/; seg variant)
# 5. sherpa venv ~/Development/bench-venv-sherpa + Parakeet 640MB (run, delete), Moonshine 274MB (run, delete)
# 6. mlx-whisper adapter (tools/run_one.py new branch) + turbo clips (shares HF cache)
```

Each step: `machine_guard.py` GO first (run_one enforces), commit receipts
per tool, check `df -h ~` before each download (one large model at a time).
