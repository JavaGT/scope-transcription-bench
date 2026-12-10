# results/ — one receipt per tool per episode/clip

Layout: `results/<episode>/<tool>/` containing `run.json` (status, time,
peak memory, machine + load before/after), the tool’s raw output,
`transcript.normalized.json`, `score.json`, and (for Senko)
`embedding-similarity.json`. Raw logs (`run.log`, `time-l.txt`) are kept
locally by the runner but git-ignored; the receipts above are committed.

## Synthetic speech clip 01 — first baseline (Admin MacBook Air, 2026-12-10)

Two macOS voices (Samantha/Daniel) alternating 6 known sentences, 24 s,
75 reference words. This proves the harness; it is **not** a Bluey result.
Reference: `references/synthetic-speech/clip-01/reference.json`
(exact `say` script; sentence times measured, word times not claimed).

| Tool | Result | Time | Peak memory (RSS) | Words | Timing | Speakers |
| --- | --- | --- | --- | --- | --- | --- |
| whispermlx-medium-mlx-4bit | done | 12.9 s | 1422 MB | WER 2.7% (73/75; “One/Two” heard as “1/2”), CER 1.6% | segment start err 0.04 s, end err 0.10 s (mean); word times present, ref has none | not applicable (ASR-only profile) |
| insanely-fast-whisper-large-v3 | **timed out at its 900 s cap** | 900 s cap hit* | not recorded (killed at cap) | no output produced | — | — |
| senko-diarize | done | 13.2 s | 292 MB | not applicable (no words) | segment start err 0.06 s, end err 0.03 s | 2/2 speakers, 6/6 turns right, frame disagreement 1.8% |

*The insanely-fast run was given a 900 s cap
(`run_one.py --timeout 900`) and hit it with no transcript in the log beyond
model loading (MPS, whisper-large-v3, on this 8 GB Mac). Its leftover
process was found and killed afterwards; `run_one.py` was then fixed to
kill the whole process group on timeout. This timeout is recorded as a
real (negative) result for that tool/model/device combination on this
machine — a smaller model or CPU device would be a *new* configured run,
not a silent retry.

Senko voice fingerprints on this clip: same-speaker turn cosine mean
0.905 (min 0.886) vs different-speaker mean 0.445 (max 0.495); speaker
centroid cosine 0.473 — clean separation for these two voices.
See `senko-diarize/embedding-similarity.json`.

## Bluey results

None yet — by design. Episodes are verified on the Server Mac mini
(`media/bluey/`) and their WAVs + subtitle tracks are staged there;
fetching them to the benchmark Mac is the exact blocker recorded in
`media/bluey/catalog.json`. No Bluey score will appear here until a clip
has a hand-checked (subtitle-assisted) reference.
