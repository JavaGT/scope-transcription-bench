# Comparison — Apple/ANE tools vs Hex models vs Handy models

All numbers from `dataset/runs.json` (generated from committed receipts;
regenerate with `tools/build_dataset.py` + `tools/report_readme.py`).
WER = dialogue words wrong unless labelled all-in. Hex CPU/RSS columns
measure only the short-lived CLI wrapper (†) — Hex work happens in the
Hex app process, so compare Hex on **wall time and accuracy only**.
SpeechAnalyzer CPU/RSS likewise measure only the harness process (the
system speech service does the work) (†).

## Handy mapping (why Handy itself has no rows)

Handy (0.8.2 → 0.10.3 on Admin) has **no file-transcription CLI in any
version** (mic dictation; 0.10+ GUI file picker, ONNX removed). Its
models are benchmarked through equivalent CLI runners on the same weights:

| Handy model | Bench runner here | Status |
|---|---|---|
| Parakeet TDT 0.6B v3 ONNX int8 (0.8.2 folders) | sherpa-onnx public copy (same weights, hashes recorded, deleted after) | ✔ clips, both machines |
| Moonshine Base ONNX (0.8.2 folders) | sherpa-onnx public copy | ✔ clips, both machines |
| GGUF catalog models (0.10+, handy-computer/*-gguf) | **Hex CLI** (same GGUF ecosystem / transcribe.cpp family) | ✔ 13 models on clips (below) |
| Moonshine Base GGUF (handy-computer/moonshine-base-gguf) | Hex import of GGUF file | queued (Hex has no moonshine id) |
| Handy GUI itself (0.10 file picker) | — | not headless-benchmarkable; equivalents above cover the weights |

## Head-to-head: Bluey clips (best per family)

| Clip | Apple SpeechAnalyzer (ANE) | WhisperKit ANE | Hex best | Handy-equiv (sherpa) | WhisperMLX turbo (GPU) | whisper.cpp seg (CPU/Metal) |
| --- | --- | --- | --- | --- | --- | --- |
| S01 dialogue | 26.8% | 28.1% | n/a untimed (best all-in: Qwen3 41.3%) | n/a (54.1% all-in Parakeet) | **24.4%** | 30.5% |
| S02 | 24.0% | 24.7% | **20.6% Parakeet Unified** | 34.3% Parakeet | 33.6% | **19.2%** |
| S03 | 12.8% | 16.3% | 11.3% Qwen3-1.7B | 17.7% Parakeet | **10.6%** | 11.3% |

Full episodes (Mac mini): SpeechAnalyzer/WhisperKit full runs are in the
Stage E2 wave; existing full bests are whisper.cpp-seg S01 dialogue
35.4% / S02 29.8%, turbo S03 15.3%, Hex Qwen3 S01 all-in 30.7%.

## Speed and resources (clips, per 55 s)

| Family | Wall | CPU total | Peak RSS | GPU (sampled runs) | Note |
|---|---|---|---|---|---|
| Apple SpeechAnalyzer | **~1 s** | ~0.1 s † | ~20 MB † | 0% mean | System ANE service; ×50 realtime |
| WhisperKit ANE | 14–30 s | 3.6–9 s | ~200 MB | mean 2–5%, spikes to 67% | CPU-only A/B: 30–34 s, CPU 64–69 s, RSS 3.3 GB |
| Hex (13 models) | 3–128 s (first-run loads inflate) | † wrapper only | † wrapper only | † not measured | Warm-service runs ~5 s for Parakeet-family |
| sherpa Parakeet (Handy weights) | 5–17 s | 15–24 s (threaded) | 1.6–1.9 GB | not sampled (pre-sampler) | CPU-only ONNX |
| WhisperMLX turbo (GPU) | 13–93 s | 6–23 s | 1.0–2.1 GB, footprint 3.0–5.5 GB | not sampled on most runs | Footprint ≫ RSS (unified GPU memory) |
| whisper.cpp seg | 8–56 s | 2.3–6.4 s | ~850–940 MB | not sampled | Most CPU-frugal serious Whisper |

## Diarization head-to-head (hand-checked clips + synthetic)

| Method | S01 | S02 | S03 | Synthetic | Notes |
| --- | --- | --- | --- | --- | --- |
| Senko (CAM++, CoreML) | 62.5% | 57.7% | 65.4% | 100% (×2 machines) | Embeddings measured; cross-episode centroids 0.92–0.94 |
| sherpa-diarize (pyannote seg + WeSpeaker) | 33.3% | 34.6% | 46.2% | 100% (srv) | Over-splits full episodes (31–52 speakers) |
| WhisperKit diarize (default) | — | — | 42.3% (1 cluster) | — | Default threshold collapses kids to one cluster |
| WhisperKit diarize3 (forced 3) | **70.8%** | 53.8% | 38.5% | 83.3% (forced-3 mismatch) | 0.6 s/clip; best on S01 |
| Apple SpeechAnalyzer | — | — | — | — | **No speaker API exists** |
| FluidAudio diarization | queued | queued | queued | queued | pyannote VBx + 256-d embedding export (Stage E2) |
| pyannote via whispermlx | blocked | blocked | blocked | blocked | Gated: 401 until owner accepts HF agreement |

## Word timing agreement (median |Δstart| vs WhisperMLX turbo)

SpeechAnalyzer ≈ WhisperKit: 0.10–0.14 s (Admin clips). Each vs
WhisperMLX-turbo: 0.17–0.23 s / 0.11–0.16 s. whisper.cpp vs WhisperMLX:
0.27–0.63 s (systematic offset between token-onset and forced-alignment
conventions). Absolute word-timing *accuracy* still needs a word-timed
reference — none exists yet (ours are cue-level).

## Bottom line so far

- **Fastest by far:** Apple SpeechAnalyzer (~1 s/clip, competitive
  accuracy) — the system ANE service is in a different league on speed,
  but offers no diarization and no embeddings.
- **Best ANE accuracy/efficiency balance:** WhisperKit-ANE (accuracy
  near WhisperMLX-turbo at ~1/6 the RSS and a fraction of the CPU time),
  with a usable forced-count diarizer that wins S01.
- **Hex** remains the broadest model zoo via one CLI (13 models tested);
  its Parakeet Unified is best on S02 clips, Qwen3 models are perfect on
  synthetic and strong everywhere, but Hex gives no word times via CLI
  and its resource use is currently only wall-clock measurable.
- **Handy’s own models** are covered via equivalents (sherpa ONNX +
  Hex GGUF); Handy-the-app adds no headless surface to measure.
- **FluidAudio** (ANE Parakeet + VBx diarization + embeddings export) is
  the remaining ANE piece that could unify ASR+diarization+embeddings on
  the Neural Engine — Mac mini stage in flight.
