# Senko loading times — cold per-file vs persistent process

Measured 2026-12-11 on Admin MacBook Air (M1) with
`tools/senko_loading_benchmark.py` (senko venv Python). Raw numbers:
`results/senko-loading/timing.json`.

## Breakdown (one fresh process)

| Step | Seconds |
| --- | --- |
| `import senko` | 0.55 |
| `Diarizer(...)` construction (model load) | 5.26 |
| Diarize one 55 s clip (in-process) | 0.09–0.14 |
| Diarize synthetic 24 s clip | 0.05 |

**97% of a cold single-file run is loading.** The actual diarization
inference is ~0.1 s per clip. Every `senko-diarize` receipt in this repo
is a cold per-file run (the CLI harness creates one Diarizer per
invocation), so its elapsed/CPU figures are dominated by this fixed
~6 s load — they measure “CLI per file” honestly, but they *overstate*
production batch cost by an order of magnitude.

## Persistent-process amortization (measured components)

| Batch size | Per-file time | vs cold |
| --- | --- | --- |
| 1 (cold) | 5.90 s | 1× |
| 4 | 1.55 s | 3.8× faster |
| 12 | 0.58 s | 10× |
| 100 | 0.16 s | 37× |

Formula: `(import + construct) / batch + mean(diarize)`. At Scope-like
batch sizes (hundreds of files), Senko diarization is effectively
free next to ASR — the loading cost the owner just eliminated by
building it to run persistently. Full episodes cost more inference
(server full runs: ~17–20 s of CPU in-process), but loading remains
a one-off ~6 s.

## Caveats

- Senko’s own clustering still chooses speaker counts internally;
  persistence does not change accuracy (same model, same code path) —
  it only removes repeated loading. Speaker-count findings in
  `docs/DIARIZATION-COUNT.md` are unaffected.
- First-ever run on a machine may also pay CoreML model compile/cache
  costs beyond the steady-state 5.3 s construction measured here
  (warm caches on both bench Macs by now).
- A persistent worker must be supervised (restart on crash, one job
  at a time per machine) — the bench’s crash-safe rules still apply;
  persistence changes *where* loading sits, not the safety model.

## Mac mini check (2026-12-11, read-only sub-agent)

No custom Senko build exists there: one stock install (git `1bcb090`,
installed 2026-12-11 during bench Stage C2a), no local patches, no
Senko use in Scope at all (Scope diarizes via Cohere with resident
workers for whisper/cohere). Its observed speedup 143 s (first run)
→ ~23 s is warm caches + idle variance, not a rebuild. A timed probe
under heavy machine load measured construct at 28.3 s (vs 5.3 s on
idle Admin) and diarize at 0.31–1.05 s/clip — loading still dominates
(96%). If a faster Senko build exists, it is not on the Mac mini
checkout that was inspected.

## Resident worker (added 2026-12-11)

`tools/senko_resident.py`: loads the Diarizer once, then diarizes each
stdin-listed WAV in ~0.05–0.15 s (Admin measurement: 5.56 s load once,
then S03 0.151 s / S01 0.102 s / synthetic 0.053 s). Same payload
builder as the per-file CLI (per-turn vectors preserved). This is the
pattern Scope already uses for its whisper/cohere residents
(`whisper-resident.py`, `cohere-resident.py`).
