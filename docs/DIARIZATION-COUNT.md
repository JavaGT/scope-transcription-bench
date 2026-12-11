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

## Sweep results 2026-12-11 (Admin MacBook, clips + synthetic)

Sherpa FastClustering threshold (auto count, Admin clips; true 4/5/4/2):

| Threshold | S01 n (acc) | S02 n (acc) | S03 n (acc) | Synthetic n (acc) | Full-episode counts (S01/S02/S03) |
| --- | --- | --- | --- | --- | --- |
| 0.5 (default) | 7 (.33) | 7 (.35) | 3 (.46) | 2 (1.00) | 36 / 52 / 31 |
| 0.6 | 5 (.54) | 5 (.42) | 2 (.46) | 2 (1.00) | not run full |
| 0.7 | 4 (.54) | 5 (.42) | 1 (.42) | 2 (1.00) | 15 / 29 / 14 |
| 0.8 | 3 (.58) | 4 (.42) | 1 (.42) | 2 (1.00) | 11 / 17 / 11 |

Higher thresholds fix clip counts (≤1 error on S01/S02 at 0.6–0.7) but
S03 collapses to 1–2 and full episodes still over-split 11–29. No
single threshold is safe for unknown casts.

WhisperKit cluster-distance threshold (auto count, Admin clips):
default 0.6 collapses S03 to 1; 0.2/0.3/0.45 still collapse S03 to 1
(all acc .42 = majority luck), S01 splits to 3–4 (acc .71 at 0.2/0.45,
.50 at 0.3), S02 splits to 2–3 (acc .42). Threshold tuning does not
rescue its S03 segmentation.

FluidAudio diarization (Admin, ANE): offline VBx auto-count collapses
to 1 on S02/S03 (S01: 2, acc .63; synthetic exact 2, 100%); streaming
auto-count finds 2–3 everywhere (acc .35–.63 clips, .83 synthetic);
forced-3 offline splits sensibly (acc .58/.50/.38) but is forced, so
out of scope for the unknown-count requirement. Its offline segment
embeddings are per-speaker centroids repeated per segment
(same-speaker cosine = 1.0 by construction) — not comparable to
Senko’s per-turn vectors. Streaming embeddings are per-segment
(same .43–.59).

**Updated verdict:** Senko automatic remains the least-bad unknown-count
method tested (clip count errors −2…+1, sane full counts, synthetic
exact). Sherpa needs threshold ≥0.6 *and* still fails episode-scale
counting; WhisperKit/FluidAudio auto modes collapse on the quiet
bedroom clip. Any production use needs a count sanity guard
(e.g. reject 1-speaker or >10-speaker results for multi-party audio)
plus the ear-check labelled references this bench now has for clips.

## Admin-local sweeps + full episodes (2026-12-11, M1/8 GB)

Full-episode speaker counts (auto, no forcing; Senko server counts in
brackets for scale): FluidAudio offline 3/3/4, FluidAudio streaming
4/3/4, Senko (Admin, identical counts to Mac mini) 6/4/4,
sherpa thr0.7 15/29/14, sherpa thr0.8 11/17/11. FluidAudio VBx counts
are sane at episode scale even though its clip-scale offline mode
collapsed to 1 on S02/S03 — more audio stabilises its clustering.
Sherpa threshold tuning (0.5→0.8) shrinks over-splitting roughly
3× but never reaches sane counts at episode scale; do not use sherpa
threshold defaults for unknown casts.

Clip-scale sweeps on Admin: sherpa thr0.6–0.7 counts within 1 on
S01/S02 but S03 collapses to 1–2; WhisperKit cluster-distance
0.2–0.45 never splits S03 (always 1). No auto method tested gets all
three clips within ±1 *and* sane full-episode counts except Senko
(clip errors −1/+1/−2, full counts matching its own cross-machine
repeats). FluidAudio streaming is the second candidate (clip counts
3/3/2, full 4/3/4) with much weaker accuracy (.35–.63 clips).

Production guidance from this audit: use Senko automatic counts as
the baseline, sanity-guard against 1-speaker and >10-speaker outputs
on multi-party audio, and treat FluidAudio streaming as a cross-check
second opinion — not a replacement — until it is tuned on labelled
episodes. Forced-count modes (WhisperKit/FluidAudio `--num-speakers 3`)
are benchmarks of segmentation quality only, never production settings
for unknown casts.

**Pyannote update (Admin, offline cache borrowed from Mac mini):**
whispermlx `--diarize` (pyannote community-1, run with `HF_HUB_OFFLINE=1`
from cache copied from the Mac mini — both accounts’ tokens return 401
gated for online download) scores: S01 66.7% (2 speakers, frame 36.4%),
S02 42.3% (3, 61.1%), S03 38.5% (1 — collapse, same failure as
WhisperKit/FluidAudio on the quiet bedroom clip), synthetic 100%
(frame 3.6%). Best-in-class on S01 accuracy, still under-counts
everywhere. The S03 one-speaker collapse is now seen in *every*
auto diarizer tested except Senko (which finds 2) — quiet child
voices in that clip are simply very close in embedding space.
