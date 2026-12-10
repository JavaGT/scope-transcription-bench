# Model inventory + rotation policy

Disk is tight (Admin MacBook ~23 GiB free, Server Mac mini ~16 GiB free on
2026-12-10), so models rotate: **download one large model at a time per
machine, benchmark it, record its name/size/hash in the run receipts, then
delete the cache copy if it is not needed again soon.** App-owned model
stores (Handy on Admin, Hex on the Server Mac mini) are the owner’s app
data — bench runs use them in place and never delete from them.

## Admin MacBook Air — present 2026-12-10

| What | Size | Status / rotation note |
| --- | --- | --- |
| Handy.app **0.10.3** (updated from 0.8.2 on 2026-12-10; old app + settings backed up in git-ignored `work/handy-backup/`) | dmg was 15 MB | GUI has no file CLI; GGUF models via HF cache. First launch may migrate the selected model — Parakeet GGUF pre-downloaded below so it should be found immediately. |
| HF cache: `handy-computer/parakeet-tdt-0.6b-v3-gguf` Q8_0 | 712 MB (du) | Pre-downloaded for Handy 0.10.3 first launch. Keep while Handy uses it. |
| Handy legacy ONNX folders (`parakeet-tdt-0.6b-v3-int8`, `moonshine-base`) in `~/Library/Application Support/com.pais.handy/models/` | ~639 MB + ~70 MB | Stranded by Handy 0.10 (ONNX removed). Files remain for sherpa/transcribe-rs provenance comparisons; rotatable-delete after sherpa public-copy runs are recorded. |
| whispermlx medium-4bit MLX weights (HF cache) | 489 MB | Keep (baseline tool). |
| whisper-large-v3 weights (HF cache, for insanely-fast) | ~2.9 GB | Keep while insanely-fast is in the matrix; biggest Admin cache item. |
| pyannote diarization cache | 8 KB stub | Not downloaded (gated); see RESEARCH doc. |

## Server Mac mini (M4, 16 GB) — present 2026-12-10 (research inventory)

| What | Size | Status / rotation note |
| --- | --- | --- |
| Hex app + 14 GGUF models in its model store | ~11 GB total | Owner app data — bench via `hex transcribe` in place, never deleted by bench. Includes Parakeet Unified EN Q8_0 (697 MB), Granite Speech 5.0 (482 MB), Cohere Transcribe (2,243 MB), SenseVoice Small (241 MB), Whisper large-v3-turbo (845 MB), Qwen3-ASR, Nemotron, Parakeet v3, … |
| HF cache: whisper-large-v3-turbo MLX | 1.5 GB | Keep (whispermlx turbo runs). |
| HF cache: whisper-medium-mlx-4bit | 489 MB | Keep (baseline). |
| HF cache: pyannote community-1 | 31 MB | Cached; `--diarize` still needs HF token + gated agreement. |
| HF cache: parakeet-tdt-0.6b-v3 (parakeet-mlx) | 320 MB on disk vs 2,392 MB expected | **Partial — verify before use**; completing it is a ~2 GB download, Server-only, low priority vs sherpa int8 (640 MB). |
| `~/Development/bench-venv-senko` | 564 MB | Senko runtime for bench runs on this machine. Keep. |

## Rotation queue (one large download at a time per machine)

1. Server: whisper.cpp `ggml-large-v3-turbo-q5_0.bin` (547 MiB) →
   `work/models/` in the repo clone (git-ignored). Delete after its wave
   only if disk pressure demands; it is small enough to keep.
2. Server: sherpa-onnx SenseVoice int8 (233 MB) if Hex SenseVoice is not
   already covering that datapoint — prefer Hex in-place first (0 MB).
3. Admin: sherpa-onnx public Parakeet v3 int8 (640 MB) → run clips →
   delete HF cache dir `models--csukuangfj--sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8`
   after receipts are committed (record size/sha in the stage report).
4. Admin: sherpa-onnx public Moonshine Base int8 (274 MB) → run → delete
   cache copy likewise.
5. Server only if needed: parakeet-mlx model completion (~2,072 MB more)
   or faster-whisper distil (1,443 MB) — both deprioritised (see RESEARCH).

Every download step must check free disk first (`df -h ~`), stay under its
stated size, and be followed by a committed receipt before the next
download begins. That is the whole rotation loop.
