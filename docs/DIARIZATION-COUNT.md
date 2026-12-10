# Diarization with an UNKNOWN number of speakers — audit 2026-12-11

Owner requirement: production files arrive with an unknown speaker count.
Forced-count diarizers (e.g. WhisperKit `--num-speakers 3`) do **not**
satisfy this; they are recorded in the bench only as configured variants.
This page audits automatic count estimation from committed receipts plus
a post-hoc embedding-clustering sweep (`tools/speaker_count_sweep.py`).

## Automatic count error (hand-checked clips + synthetic)

True counts: S01 clip 4 (DAD/BLUEY/BINGO/MUM), S02 clip 5
(+CLERK/CUSTOMER −MUM = BINGO/BLUEY/DAD/CLERK/CUSTOMER), S03 clip 4
labels incl. BOTH, synthetic 2.

| Method (auto count, no forcing) | S01 (true 4) | S02 (true 5) | S03 (true 4) | Synthetic (true 2) | Full episodes |
| --- | --- | --- | --- | --- | --- |
| Senko (built-in clustering) | 3 (−1) | 6 (+1) | 2 (−2) | 2 (0) ×2 machines | 6 / 4 / 4 found (true cast unknown, refs are drafts) |
| sherpa-diarize (threshold 0.5) | 7 (+3) | 7 (+2) | 3 (−1) | 2 (0) | **36 / 52 / 31 — severe over-split** |
| WhisperKit diarize (default thr.) | — | — | 1 (−3) | — | not run full |
| WhisperKit diarize3 (forced 3) | 3 | 3 | 3 | 3 | excluded by requirement (forced) |

Accuracy at those counts (segment-level, best mapping): Senko
62.5/57.7/65.4%, sherpa 33.3/34.6/46.2%, WhisperKit-default 42.3% (S03).

## Post-hoc sweep: re-clustering Senko turn embeddings

Average-linkage cosine clustering of Senko’s per-turn 192-d vectors
(turns as segmented by Senko; majority-mapped turn accuracy):

| Distance thr. | S01 clusters (true 4) | S02 (true 5) | S03 (true 4) | Synthetic (true 2) |
| --- | --- | --- | --- | --- |
| 0.30 | 8 (acc .83) | 14 (1.00) | 6 (.93) | 2 (1.00) |
| 0.40 | **4 (.75)** | 7 (1.00) | 3 (.57) | **2 (1.00)** |
| 0.50 | 3 (.50) | 4 (.93) | 2 (.50) | 2 (1.00) |
| 0.55 | 2 (.50) | 3 (.93) | 2 (.50) | 2 (1.00) |
| ≥0.60 | 1 | 1 | 1–2 | 1 |

Reading: at threshold 0.40 the count errors are 0/+2/−1/0 — the best
single-threshold compromise, better than Senko’s built-in count on S01
(exact) and S03 (−1 vs −2), worse on S02 (+2 vs +1). No threshold is
exact everywhere: kids’ voice embeddings overlap too much for simple
average-linkage to separate 4–5 speakers reliably from 14–17 short turns.
Over-splitting inflates majority-mapped accuracy trivially (0.30 row),
so count error and accuracy must be read together.

## What to try next (queued, in order)

1. **sherpa threshold sweep** (server): clustering threshold above the
   0.5 default (more merging) aimed at fixing full-episode explosion
   (31–52 → sane counts) while keeping clip accuracy. Headline metric:
   count error on clips+synthetic, then full-episode counts.
2. **WhisperKit threshold sweep**: `--cluster-distance-threshold` below
   the 0.6 default (its default collapsed S03 to 1 speaker).
3. **FluidAudio VBx diarization** (ANE stage in flight): PLDA/VBx
   clustering estimates count probabilistically — the principled fix
   candidate; measure count error + exported-embedding separation.
4. **pyannote via whispermlx `--diarize`**: blocked on gated agreement
   (401 recorded); SpeakerKit/FluidAudio use the same pyannote
   segmentation family without the gate.
5. **Better turn segmentation**: several clips have fewer Senko turns
   (14–17) than reference segments (21–26) — merged turns cap achievable
   accuracy regardless of clustering. WhisperKit-diarize3’s S01 win
   (70.8%) came with its own segmentation; segmentation+clustering must
   be tuned together.

Verdict for production-like use today: **Senko automatic** is the only
method with no forced count and sane counts at both clip and episode
scale (errors −2…+1 on clips), with post-hoc re-clustering at distance
≈0.40 as a possible small improvement for speaker *count* specifically.
Nothing tested yet is reliable enough to trust blindly on an unknown
cast — that is exactly what stages 1–3 above are for.
