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

## Bluey results — clip-01 per picked episode (Server Mac mini, 2026-12-10)

All Bluey runs below happened **on the Server Mac mini** (files and tools
live there; fetching to the Admin MacBook is still blocked — see
`media/bluey/catalog.json`). Every `run.json` names its machine.
References are **subtitle-derived drafts** (stream-3 SRT, SDH-cleaned,
sung lines flagged) — **not yet ear-checked by a human**, so treat these
scores as provisional: subtitle wording vs actually-spoken words is part
of what is being measured. One 55 s dialogue-dense clip per episode;
the picker excludes sung/chorus characters from its density score.

| Episode clip | Tool | Words wrong (WER) | Sentence-start timing error | Time / peak memory | Speakers found (Senko) |
| --- | --- | --- | --- | --- | --- |
| S01E01 “The Magic Xylophone” (45–100 s, 21 cues, 8 sung) | whispermlx-medium-mlx-4bit | 47.7% all-in; **32.4% dialogue-only**, CER 22.9% d-o (ref 74 dialogue words, hyp 70) | 0.37 s mean (end 0.59 s) | 41.7 s / 1953 MB | — (ASR only) |
| S01E01 same clip | senko-diarize | — (no words) | turn timing vs cues ±~2.4 s (merged turns, weak measure) | 143 s* / 790 MB | **3 speakers, 14 turns** |
| S02E01 “Dance Mode” (135–190 s, 26 cues, 0 sung) | whispermlx-medium-mlx-4bit | **32.2%**, CER 30.8% (ref 146 words, hyp 107 — overlapping/fast dialogue missed) | 0.23 s mean (end 0.70 s) | 45.5 s / 1857 MB | — |
| S02E01 same clip | senko-diarize | — | — | 22.9 s / 404 MB | **6 speakers, 17 turns** |
| S03E01 “Bedroom” (115–170 s, 20 cues, 0 sung) | whispermlx-medium-mlx-4bit | **16.1%**, CER 9.1% (ref 137, hyp 134) | 0.18 s mean (end 0.65 s) | 36.4 s / 1862 MB | — |
| S03E01 same clip | senko-diarize | — | — | 27.1 s / 410 MB | **2 speakers, 15 turns** |

\* First Senko run on that machine included model loading/caching;
later Senko runs on the same Mac took 23–27 s.

**Who-spoke-when accuracy is not scoreable yet for any Bluey clip:**
none of the three chosen windows contains subtitle speaker labels
(`NAME:` cues), so every reference speaker is null and diarization
accuracy is null — only detected speaker counts are reported.
Next clips should deliberately include label-rich windows.

**Voice fingerprints (Senko, 192-dim):** separation is much weaker on
real children’s voices + singing than on the synthetic voices.
Same-speaker turn cosine means: S01 0.635, S02 0.613, S03 0.660.
Different-speaker means: S01 0.532, S02 0.447, S03 0.574 — ranges
overlap, and S03’s two speaker centroids are 0.820 apart in cosine
(very similar). See each `embedding-similarity.json`.

Headline in plain words: on these draft references, Whisper MLX gets
roughly 5 of 6 spoken words right on the calmest clip (S03E01) and
about 2 of 3 on the busiest overlapping-dialogue clip (S02E01),
sentence timing is usually within half a second, and Senko finds
plausible speaker counts but its voice fingerprints do not cleanly
separate these young speakers yet. All provisional until ear-checked.
