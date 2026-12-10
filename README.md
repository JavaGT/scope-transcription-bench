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
