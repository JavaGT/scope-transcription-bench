# scope-transcription-bench

Plain benchmark data for automatic transcription (“speech-to-text”) tools:
one set of test sounds, several tools, and honest scores for each tool —
how many words it got right, who it thought was speaking, how good its
timing was, and how much time and memory it used.

## The most important rule

**No episode audio or video is ever committed to this repository.**
The shows belong to their owners, and the files are far too big for GitHub.
Instead, [`media/`](media/) holds one small manifest (a “receipt”) per
episode: the file name, its size, and a fingerprint (hash) that lets anyone
check they have the exact same file. Scripts here can verify a local copy,
or print the command to fetch it from the owner’s Mac.

## ⭐ Results so far — read this first

Full receipts per run live in `results/`; method and caveats in
`docs/METHOD.md`. Every run names its machine — Admin MacBook results and
Server Mac mini results are labelled and must not be silently mixed.

### Synthetic speech clip 01 (Admin MacBook Air, known script, 75 words)

| Tool | Words wrong | Who spoke when | Time / peak memory |
| --- | --- | --- | --- |
| whispermlx (medium 4-bit) | **2.7%** (73/75) | n/a (ASR only) | 13 s / 1422 MB |
| senko-diarize | n/a (no words) | **6/6 turns, 2/2 speakers**; voice fingerprints cleanly separated (same 0.90 vs different 0.44) | 13 s / 292 MB |
| insanely-fast-whisper (large-v3, MPS) | **timed out at 900 s cap, no output** | — | cap hit on this 8 GB Mac |

### Bluey clip-01 per episode (Server Mac mini, 55 s clips, subtitle-derived DRAFT references — not yet ear-checked)

| Episode | Whisper words wrong* | Sentence timing | Senko found | Voice fingerprints (same vs different speaker) |
| --- | --- | --- | --- | --- |
| S01E01 “The Magic Xylophone” | **32.4%** dialogue (47.7% incl. songs), CER 22.9% | starts ±0.37 s | 3 speakers / 14 turns | 0.635 vs 0.532 (weak) |
| S02E01 “Dance Mode” | **32.2%**, CER 30.8% (fast overlapping talk missed: 107 of 146 words heard) | ±0.23 s | 6 speakers / 17 turns | 0.613 vs 0.447 |
| S03E01 “Bedroom” | **16.1%**, CER 9.1% (best clip) | ±0.18 s | 2 speakers / 15 turns | 0.660 vs 0.574 (centroids 0.820 — very similar) |

\* Provisional until a human listens and corrects the references:
subtitles can differ from what is actually said, and sung syllables are
sliced differently by subtitles vs tools. ### Wave 2 — whisper large-v3-turbo + Hex models (Server Mac mini)

Dialogue words wrong (draft references, same caveats as above):

| Episode | whispermlx large-v3-turbo | Hex Parakeet Unified EN | Hex Granite Speech 5.0 |
| --- | --- | --- | --- |
| S01E01 (sung-heavy clip) | **27.0%** dialogue (50.5% all-in) | 52.3% all-in (dialogue-only **not computable**: Hex CLI gives one untimed text blob) | 52.3% all-in (same caveat) |
| S02E01 (fast overlapping talk) | 33.6% | **20.6% — best on this clip** | 43.2% |
| S03E01 (calm clip) | **15.3%** | 17.5% | 19.0% |

Turbo took 73–93 s per clip (vs 36–46 s for medium-4bit); Hex took
~5 s per clip once its service was warm (Granite 3–18 s). **Hex memory
figures in the receipts are the wrapper process only (~30 MB) — the real
work happens in the running Hex app, so treat Hex elapsed time as real
and Hex RSS as not measured.** Turbo gains over medium-4bit are small
on these draft references (better on S01, similar elsewhere).

### Wave 3 — whisper.cpp q5_0 turbo + Hex SenseVoice/Cohere (Server Mac mini)

Dialogue words wrong (draft references):

| Episode | whisper.cpp turbo-q5_0 (token mode, rescored*) | Hex Cohere Transcribe | Hex SenseVoice Small |
| --- | --- | --- | --- |
| S01E01 | 70.3% dialogue (64.2% all-in) — loops on the sung clip | 53.2% all-in (dialogue n/a, untimed) | 56.0% all-in (n/a) |
| S02E01 | **19.2% — best on this clip so far** | 22.6% | 42.5% |
| S03E01 | 16.1% | 16.8% | 30.7% |

\* whisper.cpp initially scored 48–177% wrong because its `-ml 1` output
counts BPE sub-tokens and special tokens (`[_BEG_]`…) as words. The
normaliser now merges sub-tokens into words and drops specials; the
rescored receipts replaced the first scores (raw outputs unchanged,
segment-mode variant queued as a separate configured run).
whisper.cpp took 17–46 s/clip at ~850–880 MB real peak RSS.
Hex SenseVoice/Cohere elapsed 3–128 s (warm service); Hex RSS remains
wrapper-only, not measured (see Wave 2 note).

### Wave 4 — whisper.cpp segment mode + sherpa-onnx (Server Mac mini)

| Episode | whisper.cpp seg-mode dialogue WER | sherpa Parakeet v3 int8 WER | sherpa Moonshine Base WER |
| --- | --- | --- | --- |
| S01E01 | 46.0% (64.2% all-in; loops on songs) | 53.2% all-in (dialogue n/a: one whole-clip segment) | 68.8% all-in |
| S02E01 | **19.2%** (same as token mode) | 35.6% | 71.2% |
| S03E01 | 16.1% (same as token mode) | 21.9% | 37.2% |

Segment mode confirms token-mode whisper.cpp scores (differences are
segmentation, not words). Sherpa Parakeet took ~15 s/clip but ~1.9 GB
RSS as run here; Moonshine is the weakest English option in this wave.
Sherpa model files (913 MiB total) were **deleted after the runs** per
rotation policy — sizes/hashes/URLs are in the stage receipts if a
re-run is ever needed. Next: sherpa diarization (token-free second
diarizer vs Senko), label-window clip-02s for scoreable who-spoke-when,
and the gated pyannote run once an HF token exists on the Mac mini.

### Wave 5 — sherpa diarization vs Senko (Server Mac mini)

| Clip | sherpa-diarize (threshold clustering) | Senko (earlier) |
| --- | --- | --- |
| S03E01 | 3 speakers / 7 turns, 18 s, 244 MB | 2 speakers / 15 turns |
| S01E01 (sung) | 7 speakers / 22 turns, 19 s, 224 MB — over-splits singing | 3 speakers / 14 turns |
| S02E01 | 7 speakers / 16 turns, 12 s, 209 MB | 6 speakers / 17 turns |

Accuracy is still unscored on Bluey (references have no speakers).
A scan of all three subtitle tracks found **no usable speaker-label
windows**: the only colon labels are sound/group tags (`BOTH:`,
`GROANS:`, `MUMBLES:`, `BUTTON:` — 6/4/0 per episode), not character
names. Scoreable diarization therefore waits for the ear-check pass to
assign speakers per cue (existing Senko/sherpa turns can then be graded
without re-running anything). The synthetic clip (known speakers A/B)
is the interim scoreable diarization test.

### Wave 6 — Hex Qwen3-ASR 0.6B + Hex Parakeet v3 (Server Mac mini)

| Episode | Hex Qwen3-ASR 0.6B WER | Hex Parakeet v3 WER |
| --- | --- | --- |
| S01E01 | **41.3% all-in** (best all-in yet on this sung clip; dialogue-only n/a, untimed) | 44.0% all-in (n/a) |
| S02E01 | 25.3% | 24.0% |
| S03E01 | 16.8% | 19.7% |

Both models were already installed in Hex’s store on Bard (549 GiB free
there — rotation pressure on the mini is only its home disk), so no
downloads were needed and nothing was removed. Elapsed 5–90 s (first
run per model includes load); Hex RSS remains wrapper-only, not measured.

Synthetic-grid note: regenerating the synthetic clip on the Mac mini
produced **different audio** (voice timing differs by machine; SHA
differs), so it runs as its own labelled variant `clip-01-srv` with its
own generated reference — same script text, machine-specific rendition.

### Wave 7 — synthetic-srv grid + remaining Hex models (Server Mac mini)

Synthetic-srv (known script + known speakers A/B, 75 words):
whispermlx-turbo and whisper.cpp-seg both **2.7% WER** (same as Admin
medium); Hex Parakeet Unified and Hex Cohere both 8.0%.
**Diarization accuracy (scoreable here): Senko 100%** (frame error 2.65%,
embeddings same-speaker 0.899 vs different 0.448) and
**sherpa-diarize 100%** (frame error 2.68%, 6.6 s) — both perfect on
clean two-voice speech, in stark contrast to their messy Bluey counts.

Bluey clips, remaining installed Hex models (dialogue WER; S01 = all-in):

| Episode | Hex Whisper turbo | Hex Nemotron 3.5 | Hex Qwen3-ASR 1.7B |
| --- | --- | --- | --- |
| S01E01 | 41.3% all-in | 56.9% all-in | 43.1% all-in |
| S02E01 | 31.5% | 42.5% | 21.2% |
| S03E01 | 19.7% | 21.2% | **16.1%** (ties best) |

### Wave 8 — last installed Hex models (Server Mac mini)

| Episode | Orukeet | Fluid Speech Pro | Parakeet Ultra | Underdog Bark 3 Pro |
| --- | --- | --- | --- | --- |
| S01E01 | 45.9% all-in | error: `Hex timed out reading the audio` (receipt kept, retry queued) | 45.0% all-in | 46.8% all-in |
| S02E01 | 26.0% | not run (error stop) | 24.0% | 24.7% |
| S03E01 | 19.7% | error (first clip) | 19.0% | 19.0% |

All four were already installed in Hex’s store (~740 MB each); nothing
downloaded or removed. The Hex family clusters tightly (S02 24–26%,
S03 19–20% for these four) — model choice inside Hex matters less than
clip difficulty. Full-episode runs for the best tools are next.

### Wave 9 — Fluid retry + full-episode runs (Server Mac mini)

Fluid Speech Pro retry worked on all clips (S03 19.0%, S02 25.3%,
S01 53.2% all-in) — its first error was a one-off Hex read timeout.

Full episodes (~7 min each; references = full subtitle tracks, drafts).
CER is not scored at this length (scorer skips exact char DP; per-clip
CERs are in earlier waves). Dialogue WER excludes sung segments where
the tool gives times; Hex full runs are untimed (all-in shown):

| Episode (ref words) | whispermlx turbo | whisper.cpp seg | Hex Qwen3 0.6B | Senko speakers | sherpa-diarize speakers |
| --- | --- | --- | --- | --- | --- |
| S03E01 “Bedroom” (700, 0 sung) | **15.3%** (125 s, 1493 MB) | 15.6% (97 s, 941 MB) | 16.9% (80 s) | 4 (81 turns, 23 s) | 31 (93 seg, 149 s) |
| S01E01 “Magic Xylophone” (610, 546 dialogue) | 39.9% dialogue (198 s, 2043 MB) | **35.4% dialogue** (173 s, 945 MB) | error: Hex read timeout (retry queued) | 6 (73 turns, 26 s) | 36 (105 seg, 102 s) |
| S02E01 “Dance Mode” (791, 766 dialogue) | 33.2% (97 s, 2177 MB) | **29.8% dialogue** (134 s, 941 MB) | 30.6% all-in (47 s) | 4 (72 turns, 23 s) | 52 (112 seg, 90 s) |

Full-episode lesson: whisper.cpp-seg matches or beats turbo at roughly
half the peak memory (941 MB vs 1.5–2.2 GB). Sherpa diarization
over-splits badly at episode scale (31–52 speakers vs Senko’s sane 4–6)
— threshold clustering tuned for clips does not transfer as-is.
Senko full-episode voice separation stays weak-to-moderate
(same-speaker 0.62–0.68 vs different 0.47–0.56).

### Wave 10 — retry + Hex full Parakeet + synthetic grid complete

Hex Qwen3 S01 full retry: **30.7% all-in** (best all-in on that episode;
dialogue-only n/a, untimed). Hex Parakeet Unified full episodes:
S03 **15.4%**, S02 28.1% all-in, S01 45.7% all-in (34–54 s each).

Synthetic-srv grid finished (known script, 75 words):
**Hex Qwen3-ASR 0.6B and 1.7B both scored 0.0% WER (perfect)**
(26 s / 116 s). Others: Hex Whisper-turbo / Parakeet-v3 / Fluid 2.7%,
Granite 4.0%, SenseVoice / Orukeet / Ultra / Underdog 5.3%,
Nemotron 9.3%. Combined with Wave 7 (Whisper turbo + whisper.cpp-seg
2.7%, Hex Parakeet Unified + Cohere 8.0%, Senko + sherpa-diarize both
100% speaker accuracy), every tool in the matrix now has a synthetic
score. Remaining gaps are deliberate: gated pyannote diarization
(needs an HF token on the Mac mini) and the human ear-check that turns
draft subtitle references into final ones (see `docs/RESUME.md`).

**Hand-checked update — S01E01 clip-01 (owner ear-check, 2026-12-10):**
the S01 clip reference is now hand-checked with speakers assigned
(DAD/BLUEY/BINGO/MUM; 3 embedded speaker-change lines split by
`tools/import_earcheck.py`). Rescored against it, with no re-runs:
Senko diarization accuracy **62.5%** (frame error 46.0%, 3 speakers
found vs 4 in reference) vs sherpa-diarize **33.3%** (frame error
69.5%, 7 speakers) — the first scoreable Bluey diarization numbers.
Whisper-turbo dialogue WER improves to **25.6%** (medium-4bit 30.5%).
S02/S03 clip hand-checked updates follow below; all full-episode references remain subtitle drafts.

**Hand-checked update — S03E01 clip-01 (owner ear-check, 2026-12-10):**
reference hand-checked with speakers (6 embedded speaker-change lines
split by the importer, incl. lowercase `dad:`/`bingo` tags). Rescored:
Senko diarization accuracy **65.4%** (frame error 34.5%, 2 speakers
found) vs sherpa-diarize **46.2%** (53.3%, 3 speakers). With owner typo
fixes applied (`what about Gloria?`, `So you said,`), ASR improves too:
turbo best at **10.6% WER** (medium/whisper.cpp/Qwen-1.7B 11.4%).

**Hand-checked update — S02E01 clip-01 (owner ear-check, 2026-12-10):**
reference hand-checked (speakers incl. CLERK for the counter clerk,
BLUEY/BINGO for the last assigned lines, all at owner direction; the
"can I use dance mode on your dad" pleading run + "Oh, music!" are
CUSTOMER — owner-identified as someone outside the main cast (that
voice addressing Bingo about "your dad" cannot be Bluey, siblings;
Senko clusters it as its own separate speaker). Rescored: Senko diarization accuracy **57.7%** (frame
error 47.2%, 6 speakers found) vs sherpa-diarize **34.6%** (61.7%,
7 speakers). ASR scores unchanged from draft (whisper.cpp best at
19.2% WER). **All three clip-01 references are now hand-checked;**
full-episode references remain subtitle drafts pending the same pass.

### Wave 11 — Admin MacBook wave (M1/8 GB, clips, hand-checked refs)

Same clips on this smaller machine (receipts in `clip-01-admin/`):
Senko diarization identical to Mac mini (62.5/57.7/65.4%); Whisper
medium identical WERs; Whisper-turbo S03 10.6% / S02 33.6% / S01
dialogue 24.4%; whisper.cpp-seg S03 12.1% / S02 20.6% / S01 dialogue
30.5% (better than its Mac-mini seg run on the sung clip); sherpa
Parakeet 17.7% (S03) in 5–7 s/clip; plain mlx-whisper ties best on
S02 (19.2%). Two Admin-specific findings: Moonshine fell into a
repetition loop on S03 (78% WER, 207 heard words vs 104 on Mac mini —
same model hashes, decoding instability), and the pyannote diarization
probe failed with **401 gated** (token account hasn’t accepted the
pyannote agreement — one owner click on its HF page unblocks it).

### Wave 12 — Apple / Neural Engine tools (Admin M1, clips)

Full research: `docs/RESEARCH-APPLE-ANE-2026-12-11.md`.

| Tool (Admin) | S03E01 | S02E01 | S01E01 dialogue | Speed / resources |
| --- | --- | --- | --- | --- |
| Apple SpeechAnalyzer (SpeechTranscriber) | **12.8%** | 24.0% | 26.8% | ~1 s/clip, harness RSS 20 MB (system ANE service does the work) |
| WhisperKit turbo (ANE) | 16.3% | 24.7% | 28.1% | 14–30 s, CPU 3–9 s, RSS ~200 MB |
| WhisperKit turbo (CPU-only A/B) | 14.9% (34 s, CPU 69 s, RSS 3.3 GB) | 24.0% (30 s, CPU 64 s) | — | ANE is ~19× less CPU time, ~16× less RSS |
| mlx-whisper (plain, GPU) | 11.4% | 19.2% | 40.2% | 13–25 s (Wave 11) |

Diarization: WhisperKit standalone diarize defaults to 1 cluster here;
forced `--num-speakers 3` scores S01 **70.8%** (beats Senko’s 62.5% there),
S02 53.8%, S03 38.5%, synthetic 83.3% — in 0.6 s/clip. FluidAudio
(ANE Parakeet + pyannote VBx + embedding export) and the Mac-mini
WhisperKit/SpeechAnalyzer runs are the next stage. whisper.cpp CoreML
is blocked on both CLT-only Macs (no `coremlc`).

### Wave 13 — Mac mini ANE completion (M4, clips + synthetic-srv)

FluidAudio built (same SwiftPM workaround) and run there: Ultra ASR
matches Admin (S03 14.2%); offline diarization collapses on S02/S03
(S01 62.5% with 2 speakers), streaming auto-counts 2–3 everywhere
(synthetic 83.3%), forced-3 mirrors Admin scores. SpeechAnalyzer on
Mac mini matches Admin (S03 12.1%, ~1–4 s/clip). With this, every
queued tool×clip combination in the research matrix has at least one
machine datapoint; remaining gaps are the gated pyannote online path
(offline cache route works) and optional cross-machine duplicates.
Full coverage audit: `docs/COVERAGE.md`. Every run’s wall time, CPU
user/sys/total seconds, peak RSS, memory footprint, GPU utilization
(where sampled) and accuracy scores, for both machines, are tabulated
in `docs/RUN-METRICS.md` (definitions and caveats: `docs/METRICS.md`).

Who-spoke-when *accuracy* is
not scored yet on Bluey — none of these windows contains subtitle speaker
labels, so only detected counts are reported. Fingerprint lesson:
separation that looked clean on synthetic adult voices is weak on real
children’s voices with singing.

<!-- GENERATED:RESULTS:START (tools/report_readme.py from dataset/runs.json — do not hand-edit) -->
### Generated results tables (from `dataset/runs.json`)

_245 runs · machines: Admins-MacBook-Air-6.local, servers-Mac-mini.local · full per-run metrics: `docs/RUN-METRICS.md`_

**Best ASR per hand-checked clip (dialogue words wrong):**

| Clip | Best | 2nd | 3rd (dialogue WER) |
|---|---|---|---|
| bluey/season-01/s01e01/clip-01 | whispermlx-large-v3-turbo 24.4% | whisperkit-turbo-ane 25.6% | apple-speech-analyzer-en 26.8% |
| bluey/season-02/s02e01/clip-01 | mlx-whisper-large-v3-turbo 19.2% | whispercpp-large-v3-turbo-q5_0-seg 19.2% | whispercpp-large-v3-turbo-q5_0 19.2% |
| bluey/season-03/s03e01/clip-01 | whispermlx-large-v3-turbo-diarized 10.6% | whispermlx-large-v3-turbo 10.6% | mlx-whisper-large-v3-turbo 11.3% |

**Diarization accuracy (share of lines with correct speaker, best mapping):**

| Reference (hand-checked/synthetic) | Senko | sherpa-diarize | pyannote (whispermlx) |
|---|---|---|---|
| bluey/season-01/s01e01/clip-01 | 62.5% | 33.3% | 66.7% |
| bluey/season-02/s02e01/clip-01 | 57.7% | 34.6% | 42.3% |
| bluey/season-03/s03e01/clip-01 | 65.4% | 46.2% | 38.5% |
| synthetic-speech/clip-01 | 100.0% | 100.0% | 100.0% |
| synthetic-speech/clip-01-srv | 100.0% | 100.0% | — |

**Best full-episode ASR (subtitle draft references; dialogue WER where timed tools allow):**

| Episode | Best dialogue WER | Best all-in WER |
|---|---|---|
| bluey/season-01/s01e01/full | 16.3% (whispermlx-large-v3-turbo) | 21.5% (whispermlx-large-v3-turbo) |
| bluey/season-02/s02e01/full | 20.6% (whisperkit-turbo-ane) | 20.6% (fluidaudio-parakeet-ultra) |
| bluey/season-03/s03e01/full | 14.9% (apple-speech-analyzer-en) | 14.9% (apple-speech-analyzer-en) |

**Synthetic (known script):** best WER 0.0% across all synthetic runs in dataset.

<!-- GENERATED:RESULTS:END -->

### Tools found / tested so far

- **Tested:** whispermlx (medium-mlx-4bit), Senko diarization,
  insanely-fast-whisper large-v3/MPS (recorded timeout, Admin MacBook).
- **Handy 0.8.2 (Admin MacBook, installed):** has **no file-transcription
  CLI in any version** (mic dictation only; 0.10+ GUI picker drops ONNX).
  Its downloaded models — **Parakeet TDT 0.6B v3 int8 (~639 MB)** and
  **Moonshine Base (~70 MB)** — will be benched via sherpa-onnx public
  copies of the same weights (640 MB / 274 MB), clearly labelled.
- **Hex (Server Mac mini, installed with 14 GGUF models):** sibling
  dictation app with a true file CLI, `hex transcribe <file>` — Parakeet
  Unified EN, Granite Speech 5.0, Cohere, SenseVoice and more are queued
  for CLI runs there (plain-text output via CLI; word times need its API).
- **Research sweep done 2026-12-10** (`docs/RESEARCH-2026-12-10.md`):
  whisper.cpp q5_0 turbo, whispermlx large-v3-turbo (± gated pyannote
  diarization), parakeet-mlx, sherpa-onnx SenseVoice/Canary/Moonshine,
  and sherpa diarization are the prioritised matrix. Vosk (no macOS
  wheel), Voxtral/Kyutai (streaming, no file CLI), SeamlessM4T (8.8 GB,
  NC licence), DiariZen/Sortformer (GPU-class) are recorded skips.
  Results will be added here as each combination completes.

## What is inside

| Folder | What it is |
| --- | --- |
| `media/<series>/<season>/` | One manifest `.json` per episode (receipts, never media) |
| `tools/` | The test harness: extract audio, run one tool, score it, compare speaker voices |
| `configs/` | Tool list and safety limits (one heavy job at a time, time/memory caps) |
| `references/` | The “correct answer” text for each short test clip, checked by a human ear |
| `results/<tool>/<episode>/` | One receipt per run: `run.json` (time, memory, machine load) + `score.json` |
| `docs/` | How scoring works, which Macs were used, and how to resume |
| `work/` | Scratch audio (git-ignored, never published) |

Adding a new series later means adding new manifest files under `media/` —
the rest of the structure does not change.

## First test sounds

- **Synthetic speech clip 01** — two computer voices taking turns reading
  known sentences. This clip exists only to prove the harness works
  end-to-end on this Mac before any real episode is touched. Its “correct
  answer” is the exact script the voices read. See `results/`.
- **Bluey, one episode per season** — the real test set (50 episodes per season, inventoried 2026-12-10; first-episode receipts with hashes and subtitle tracks are written; fetching the derived WAVs/subtitles to this Mac is the one exact blocker — see `docs/MACHINES-AND-ACCESS.md`; first synthetic results are in `results/`)
  (seasons 1–3 to start). The episodes live on the owner’s Server Mac mini
  at `/Volumes/Bard/Series/Bluey` and are **not** in this repo. See
  `media/bluey/` for the manifest status and `docs/MACHINES-AND-ACCESS.md`
  for the exact fetch/verify steps.

## How to run one safe test

```bash
# 1. Check this Mac is calm enough for a heavy job
python3 tools/machine_guard.py

# 2. Make the 16 kHz mono WAV the tools expect (video never leaves the media Mac)
bash tools/extract_audio.sh <episode-or-audio> work/<name>.wav

# 3. Run ONE tool on ONE clip. Results are written to disk straight away,
#    so a crash, sleep, or stop loses nothing that already finished.
python3 tools/run_one.py --tool whispermlx-medium-mlx-4bit \
  --episode synthetic-speech/clip-01 --audio work/synthetic-speech/clip-01/audio-16k.wav

# 4. Score it against the hand-checked reference
python3 tools/score.py --reference references/synthetic-speech/clip-01/reference.json \
  --hypothesis results/synthetic-speech/clip-01/whispermlx-medium-mlx-4bit/transcript.normalized.json \
  --out results/synthetic-speech/clip-01/whispermlx-medium-mlx-4bit/score.json
```

Re-running a finished tool/episode is a no-op (it sees `run.json` with
`"status": "done"` and skips). That is the resume mechanism — see
[`docs/RESUME.md`](docs/RESUME.md).

## Safety limits (fair to this machine)

Configured in [`configs/bench.json`](configs/bench.json): at most **one**
heavy job at a time, low priority (`nice 10`), load and heat checked before
every run, a hard time limit per run, and peak memory recorded for every
run. No unbounded batch programs. Secrets (e.g. a Hugging Face token) are
only ever read from the operator’s own shell environment or an untracked
local `.env` — never committed.

## Status

Started 2026-12-10 on the owner’s Admin MacBook Air (Apple M1, 8 GB).
See `docs/RESUME.md` for what ran, what is queued, and what is blocked.
