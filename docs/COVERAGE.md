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
| whispermlx medium-4bit | clips ✔ | synthetic ✔, **Bluey clips ✔ (WERs identical to Mac mini)** |
| whispermlx large-v3-turbo | clips + full + synthetic-srv ✔ | **Bluey clips ✔** (S03 10.6% / S02 33.6% / S01 dialogue 24.4%; 1.5 GB download once) |
| whispermlx large-v3 (full) | not run (2.9 GB model) | not run (RAM-risky on 8 GB) |
| whispermlx + pyannote `--diarize` | not run (no HF token there) | **probed 2026-12-11: GatedRepoError 401** — token from local Scope `.env` used env-only; account has not accepted pyannote agreement. Receipt recorded. Owner action: accept agreement at huggingface.co/pyannote/speaker-diarization-community-1, then re-probe. |
| mlx-whisper (plain CLI) | not run | **Bluey clips ✔** (S02 19.2% ties best, S03 11.4%, S01 dialogue 40.2%; timestamp-token word times, no forced alignment) |
| insanely-fast-whisper large-v3 MPS | not run | synthetic **timeout 900 s recorded**; Bluey not attempted (same combo) |
| whisper.cpp turbo-q5_0 (token + seg) | clips + full (seg) ✔ | **seg clips ✔** (S01 dialogue 30.5% — better than Mac mini seg run, version/thread variance; S02 20.6%, S03 12.1%; brew + 547 MB model, sha matches Mac mini) |
| sherpa-onnx Parakeet int8 | clips ✔ (models deleted after, rotation) | **clips ✔** (17.7/34.3/54.1% WER; 5–7 s/clip on M1; hashes identical to Mac mini download; cache deleted after) |
| sherpa-onnx Moonshine int8 | clips ✔ (deleted after) | **clips ✔** (S03 78.0% — repetition loop on M1 vs 37.2% on Mac mini, same model hashes: decoding instability datapoint; deleted after) |
| sherpa-onnx SenseVoice / Canary | not run (Hex SenseVoice covers SenseVoice weights) | not run |
| Hex (13 models) | clips ✔ all 13; full ✔ Qwen3-0.6B + Parakeet Unified | not installed (44 MB app + ~700 MB/model rotation; dictation-shortcut clash caution — only if wanted) |
| Handy app itself | absent | installed 0.10.3, **no file CLI exists** (models benched via equivalents) |
| Senko diarization+embeddings | clips + full + synthetic ✔ | synthetic ✔ (100%), **Bluey clips ✔ all 3 (62.5/57.7/65.4% — identical to Mac mini)** |
| sherpa-diarize | clips + full + synthetic ✔ | not run (26 MB models in venv already present — trivial add if wanted) |
| WhisperKit turbo (ANE + cpuOnly A/B) | **clips + synthetic-srv ✔** (ANE WERs match Admin: S03 16.3/S02 24.7/S01 dialogue 25.6%; cpuOnly S03 A/B done) | **clips ✔** (ANE: 16.3/24.7/28.1% dialogue; cpuOnly A/B done; RSS 197 MB ANE vs 3.3 GB CPU) |
| WhisperKit diarize (standalone) | **diarize3 clips+synthetic-srv ✔** (acc 70.8/53.8/38.5/83.3%, identical to Admin); transcribe-diarized S03 done (no speaker fields, as on Admin) | **clips ✔** default=1 cluster (42.3% S03); forced-3: 70.8/53.8/38.5%, synthetic 83.3%; thresholds 0.2–0.45 swept (S03 collapses at all) |
| Apple SpeechAnalyzer | **clips + synthetic-srv ✔** (S03 12.1%, S02 24.0%, S01 dialogue 26.8%, synthetic 4.0%; ~2–4 s/clip, matches Admin) | **clips + synthetic + full ✔** (~1 s clip / ~4.5 s full episode; WER 12.8–26.8% clips, full dialogue 25.8/25.7/14.9% — best full S01/S02 dialogue yet) |
| FluidAudio (ANE Parakeet + diarization) | **built ✔ + all runs done** (Ultra ASR + offline/streaming/forced3 diarizers, clips+synthetic-srv; patterns match Admin: offline collapses S02/S03, streaming counts 2–3, synthetic offline exact) | **built + clips ✔** (Ultra ASR ~1 s/clip; offline diarization collapses S02/S03, streaming auto 2–3, forced-3 variant; embeddings measured) |
| sherpa-diarize thresholds | default only | **swept 0.5–0.8 clips+synthetic+full(t07/t08)**: 0.6–0.7 best clip counts, full still 11–29 speakers |
| whisper.cpp CoreML encoder | blocked: no `coremlc` (Xcode) either Mac | blocked: same |
| pyannote diarization | blocked (gated/token) | probe queued (below) |
| DiariZen / Sortformer / NeMo | skipped: NC weights / GPU-class installs (recorded in RESEARCH) | skipped |
| Vosk | skipped: no macOS wheel | skipped |
| faster-whisper distil | not run (1.4 GB, deprioritised vs whisper.cpp) | not run |
| Voxtral / Kyutai / Seamless | skipped: streaming/no CLI, 2.3–8.8 GB, NC licence | skipped |
| WhisperX / OpenAI-whisper | skipped: dominated by whispermlx/whisper.cpp on Mac | skipped |

## Admin wave — DONE 2026-12-11 (except pyannote gate above)

Completed on Admin MacBook Air (M1/8 GB), receipts under
`results/bluey/season-XX/sXXeYY/clip-01-admin/`: Senko clips (identical
scores to Mac mini), whispermlx medium + turbo (WERs match Mac mini;
turbo S01 dialogue 24.4% vs 25.6% — tiny nondeterminism), whisper.cpp-seg
(model sha identical; S01 sung clip much better than Mac mini seg run),
sherpa Parakeet + Moonshine (models downloaded, run, deleted — hashes
match Mac mini downloads; Moonshine S03 looped repetitions on M1),
plain mlx-whisper turbo (new adapter). Machine load from other owner
work caused several guard pauses; every run still executed only on GO.
Left deliberately: Hex on Admin (dictation-shortcut clash risk; server
covers all 13 Hex models), parakeet-mlx bf16 (2.4 GB; sherpa int8 covers
the weights), sherpa SenseVoice/Canary ASR (Hex SenseVoice covered;
Canary is the one small remaining ASR gap), faster-whisper (dominated
by whisper.cpp), whispermlx large-v3 full model (RAM-risky on 8 GB).

Admin receipts live under `results/bluey/season-XX/sXXeYY/clip-01-admin/`
scored vs the hand-checked clip references. The exact commands used are
the `tools/run_one.py` invocations recorded in each `run.json`.
