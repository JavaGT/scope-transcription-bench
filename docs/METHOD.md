# Method — how every number is produced

## Test clips and references (“the correct answer”)

- A **clip** is a short slice of audio (about 20–60 seconds) cut from an
  episode, or a made-up clip for harness smoke tests. Full episodes are
  benchmarked later; clips first so a human can check them properly.
- A **reference** is the correct words plus who spoke and when, for one clip.
  How each reference here was made:
  - *Synthetic clip 01:* the reference is the exact script fed to the two
    macOS voices, with sentence boundaries measured from the generated
    audio files (each sentence was generated as its own file, then joined,
    so sentence start/end times are known exactly; word times inside a
    sentence are **not** claimed in the reference — word-timing scores for
    this clip are reported as segment-timing only).
  - *Bluey clips (planned):* a draft from the best-performing tool will be
    played back and corrected word by word by a human listener, including
    speaker labels and approximate word times. **No Bluey score will be
    published until that hand-check is done.** The reference file records
    `checked_by`, `checked_on`, and `method` so this is auditable.
  - *Bluey subtitles (important reference aid):* each picked `.mkv` carries
    two embedded `subrip` subtitle tracks. They are extracted to `.srt` on
    the owner’s machines, identified (language, SDH captions vs plain
    dialogue, speaker-name/music cues), hashed, and recorded in the episode
    manifest. The extracted subtitle text is used to build and cross-check
    the hand-checked clip references — subtitles are never treated as
    automatically-correct references (they can contain SDH sound notes,
    speaker labels, line-break wording, or a second language), and the
    full subtitle files are **not committed** to this public repo (same
    copyright rule as media; clip references are the published form). A
    reference built with subtitle help must say `method: "subtitle-assisted, hand-checked"`.
- References live in `references/<series>/<episode>/<clip>/reference.json`.

## Scores (all computed by `tools/score.py`, standard library only)

Text is normalised before comparing: lower-case, punctuation removed,
extra spaces collapsed. Numbers are scored as written (no number-word
expansion yet — noted as a limitation).

- **Word error rate (WER)** — edit distance between reference words and
  tool words (substitutions + deletions + insertions) divided by reference
  word count. Lower is better; 0 is perfect. Character error rate (CER)
  is the same at letter level.
- **Timestamp accuracy** — reference and hypothesis words are aligned in
  order; for matched words that both carry times, the mean and median
  absolute start-time error (seconds) is reported. Segment (sentence)
  start/end error is reported the same way against reference segments.
  If the reference has no word times, word timing is `null` with a reason —
  never guessed.
- **Diarization (who spoke when)** — segment speaker labels are compared
  after the best possible relabelling (the scorer tries every mapping
  between tool speaker names and reference speaker names when there are
  few speakers, and a greedy mapping otherwise):
  - `speaker_label_accuracy` — share of reference segments whose speaker
    the tool got right under that best mapping;
  - `speaker_count_error` — tool speaker count minus reference count;
  - `frame_speaker_error` — share of 0.1 s frames where the set of active
    speakers disagrees (a simple, transparent DER-style measure).
- **Speaker identification by voice fingerprint** — where a tool emits
  speaker vectors (Senko: one 192-dimensional CAM++ vector per speaker
  turn and per speaker centroid), `tools/embedding_similarity.py` computes
  cosine similarity (1 = identical direction, 0 = unrelated) between:
  centroids of different speakers, and turn vectors within vs between
  speakers. This measures whether the tool’s “voice fingerprints” actually
  separate different people — the basis for naming speakers consistently
  across episodes.
- **Speed / memory / load** — every run records wall-clock seconds,
  process peak memory (macOS `/usr/bin/time -l` maximum RSS), and the
  machine load average before and after, in `run.json`. Runs are one at a
  time at low priority (`nice 10`) with a hard timeout; see
  `configs/bench.json`.

## Tools in the first baseline (see `configs/tools.json` for evidence)

1. **whispermlx** with `mlx-community/whisper-medium-mlx-4bit` — words,
   word times, word confidence. Already installed and cached on this Mac.
2. **insanely-fast-whisper** with `openai/whisper-large-v3` on MPS —
   words with word timestamps. Already installed and cached.
3. **Senko diarization** — who spoke when, plus per-turn and per-speaker
   voice vectors. Run separately on the same audio, following the existing
   Scope profile on this machine (ASR first, Senko after).

pyannote diarization (via whispermlx `--diarize`) is a later candidate:
on 2026-12-10 its cached model folder on this Mac was only an 8 KB stub,
so it was not used in the first baseline rather than downloading a gated
model mid-benchmark.

## What this does not claim

- Synthetic-clip scores prove the *harness* works; they say nothing about
  real-world accuracy on Bluey. Only hand-checked Bluey clips will support
  accuracy claims about episodes.
- One Mac (Admin MacBook Air, M1, 8 GB) produced the first results. Every
  `run.json` names its machine; results from other Macs must not be mixed
  into the same table without that label.
