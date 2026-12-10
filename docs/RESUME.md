# Resume — what ran, what is next, how to continue

Written in plain words so any future session (human or agent) can pick up.

## Done on 2026-12-10 (Admin MacBook Air unless stated)

- [x] Checked this Mac: no Bluey episodes here; no `/Volumes/Bard` mounted.
- [x] **Stage 1 (Server Mac mini, read-only, timed):** `/Volumes/Bard/Series/`
      contains `Bluey` (seasons `Bluey 1/2/3`, 50 episodes each = 150;
      each episode folder holds 1 `.mkv` + 1 `metadata.json`), plus other
      series folders. Full name+size list received for all 150.
- [x] **Stage 2 (Server Mac mini):** for S01E01/S02E01/S03E01 — exact paths,
      `metadata.json` read, ffprobe (h264 + eac3 5.1 audio despite
      “AAC2.0” in filenames; ~418–420 s), SHA-256 of each `.mkv`, and
      16 kHz mono WAVs extracted into
      `/Users/server/Public/scope-transcription-bench-bluey/`. Receipts in
      `media/bluey/season-XX/`.
- [x] **Stage 2b (Server Mac mini):** subtitle tracks extracted — each picked
      `.mkv` has **two English subrip tracks** (stream 2 coloured, stream 3
      plain; same words/timings; SDH-like parenthesised sounds; S01/S02 have
      a few colon speaker labels, S03 none). SRT sizes/hashes/cue counts are
      in the episode receipts. Full SRTs stay on the owner’s machines.
- [x] **Stage 3 (Server Mac mini → Admin MacBook): FAILED, nothing sent.**
      `ssh admin@Admins-MacBook-Air-6.local` = Permission denied
      (publickey). Reverse (Admin → mini) and guest SMB also fail (see
      Blockers). No keys made, no settings changed.
- [x] Inventoried tools already installed on this Mac (nothing heavy
      installed): whispermlx + cached medium-4bit model,
      insanely-fast-whisper + cached whisper-large-v3, Senko venv, ffmpeg.
      Details in `configs/tools.json`.
- [x] Built repo harness + safety config; added the global
      “time-limit every shell command” rule to `~/.pi/agent/AGENTS.md`
      on this Mac (origin: an unbounded `find ~` hung and had to be stopped).
- [x] **First baseline batch (synthetic clip, known script): done.**
      whispermlx done (WER 2.7%), senko done (speakers 6/6), insanely-fast
      hit its 900 s cap with no output (recorded honestly; runner fixed to
      kill the whole process group on timeout, leftover process killed).
      See `results/README.md`.
- [x] **Handy updated on Admin MacBook** 0.8.2 → **0.10.3** (2026-12-10,
      settings + old app backed up in git-ignored `work/handy-backup/`;
      app not auto-launched — owner first launch may migrate models).
      Selected-model GGUF (Parakeet TDT v3 Q8_0, 712 MB) pre-downloaded
      into the HF cache where Handy 0.10.3 looks. Research sweep saved:
      `docs/RESEARCH-2026-12-10.md`; model rotation policy + inventory:
      `docs/MODEL-INVENTORY.md` (one large model at a time per machine).
- [x] **Bluey clip-01 baseline (all runs ON the Server Mac mini): done.**
      Password-card fetch to the Admin MacBook failed (SMB auth error;
      SSH is key-only there — no guessing after one try each), so clips ran
      where the files are. Senko was not installed on the mini: installed
      2026-12-10 into `~/Development/bench-venv-senko` there (564 MB,
      outside the repo; `SENKO_PYTHON` points at it). Sung-aware scoring
      added (dialogue-only WER; picker avoids chorus). Results: S01E01
      dialogue WER 32.4%, S02E01 32.2%, S03E01 16.1% (subtitle-derived
      DRAFT references, ear-check pending); Senko speakers 3/6/2 with weak
      voice separation on kids’ voices. See `results/README.md`.

## Queued next (in order)

0. **Admin MacBook wave** (see `docs/COVERAGE.md` for the exact command
   queue): Senko S01/S02 clips (S03 done, 65.4% — identical to Mac mini),
   whispermlx medium + turbo Bluey clips (turbo = 1.5 GB download once),
   pyannote `--diarize` probe using the token already in
   `~/scope-transcription/.env` on Admin (env-only, never committed;
   gated-agreement 403 = recorded blocker), then whisper.cpp and
   sherpa-onnx with one-model-at-a-time rotation. Paused 2026-12-11:
   Admin load was 12+ from other owner work (workbench test + Spotlight);
   guard correctly refuses heavy runs until idle recovers.

1. **Ear-check the three clip references** (owner/listener plays each
   ~55 s clip and corrects the subtitle-derived draft — whisper-vs-subtitle
   discrepancies are the checklist). This pass must also **assign a
   speaker per cue** (that is what makes diarization scoreable; subtitle
   colon labels turned out to be sound tags like `BOTH:`/`GROANS:`, not
   character names — full-episode scan done in Stage D1d: 6/4/0 labels).
   Existing Senko + sherpa-diarize turns can then be graded with no reruns.
   Until then scores stay provisional.
   Practical how-to: on the Server Mac mini clone
   (`~/Development/scope-transcription-bench`), play
   `work/bluey/season-XX/sXXeYY/clip-01.wav`, edit
   `references/bluey/season-XX/sXXeYY/clip-01/reference.json`
   (fix `text`, set `speaker` per segment e.g. BLUEY/BINGO/DAD/MUM,
   set `checked_by`/`checked_on` and change `kind` method note to
   hand-checked), commit + push. A follow-up stage then rescores every
   committed transcript against the final references (no re-transcription
   needed) and republishes the tables. Full-episode references
   (`.../full/reference.json`) can be ear-checked the same way later,
   or only sampled.
3. **Fetch the staged Bluey files to the Admin MacBook** (owner sign-in
   path — exact options in Blockers; on-mini runs above are the working
   alternative). Files:
   `bluey-s01e01.wav`, `bluey-s02e01.wav`, `bluey-s03e01.wav` and the six
   `bluey-sXXeYY-stream{2,3}.srt`, all waiting in
   `/Users/server/Public/scope-transcription-bench-bluey/` on the Mac mini.
   Verify sizes+SHA-256 against `media/bluey/` receipts on arrival
   (`tools/fetch_public_share.py` / `fetch_verify.py`), then arrange removal
   of the Public-folder copies (guest-readable on the LAN until then).
4. **insanely-fast-whisper as a new configured run** (CPU device and/or a
   smaller cached/downloaded model, size noted first) — large-v3/MPS
   already has a recorded 900 s timeout on the Admin MacBook; do not
   silently retry that exact combo.
5. **Receipts for the other 147 episodes:** run
   `tools/ingest_manifest.py --pick-first-per-season` (already done via
   stages 1–2 for picks) then a full checkpointed ingest on the Mac mini
   when wanted (~17 GB hashing — schedule, don’t rush).
6. **Later candidates:** pyannote via whispermlx `--diarize` (needs its
   gated model fetched deliberately; cached stub was 8 KB on Admin),
   whisper.cpp, parakeet — only after noting install size + load.
   Full-episode runs after clips pass ear-check.

## How to resume safely (any day)

```bash
cd ~/Development/scope-transcription-bench
python3 tools/machine_guard.py            # must say GO before heavy work
python3 tools/run_batch.py --dry-run      # shows what is done vs queued
python3 tools/run_batch.py                # one job at a time, skips done runs
git add -A && git commit -m "..." && git push
```

Every finished run is on disk under `results/` the moment it ends, so
stopping/sleeping/crashing loses nothing finished. To redo a run, delete
its `results/<episode>/<tool>/run.json` (and outputs) first.

## Blockers (exact)

- **Bluey fetch, Admin MacBook ← Server Mac mini:** Bard is not
  SMB-shared (`sharing -l` on the mini shows only its Public Folder).
  Tested 2026-12-10: Admin→mini SSH = Permission denied (publickey), no
  keypair on Admin MacBook; mini→Admin SSH = Permission denied
  (publickey), exit 255; guest SMB mount of Public via CLI =
  Authentication error. **Needed from the owner (pick one):** (a) mount
  the Public share in Finder as the server account and copy
  `scope-transcription-bench-bluey/` across; (b) authorise an SSH key
  between the Macs; (c) share Bard (or that bench folder) over SMB to the
  Admin account. Password-card attempt 2026-12-10 (owner entered sign-in
  via T3 private card, user `server`): SMB mount of Public = Authentication
  error; SSH offers publickey only (no password prompt at all). No further
  password guessing was attempted (lockout risk). Workaround DONE:
  Bluey clips ran ON the Server Mac mini (files + tools there, Senko
  venv installed there 564 MB), receipts labelled with that machine —
  see results/. Fetching to the Admin MacBook remains an owner option
  above, not a blocker for data.
- **insanely-fast-whisper-large-v3 on MPS** produced no transcript within
  900 s on this 8 GB Mac (log stops after model load). Recorded, not retried
  blindly.
- **pyannote model:** cached folder is an 8 KB stub here; first-baseline
  diarization uses Senko by design.
- **Disk:** Admin MacBook had 25 GiB free on 2026-12-10 (87% full). Fetch
  WAVs/clips (~40 MB), not whole episodes, until space is managed.
- **Secret found (not copied):** the pre-existing `~/scope-transcription/.env`
  on this Mac contains a Hugging Face token in plain text. It was NOT
  copied into this repo (`.env*` is git-ignored; runners read tokens from
  the operator’s environment only). Owner may wish to rotate/move it.
