# Machines and how the episodes are reached

## Machines

| Machine | Role | Notes |
| --- | --- | --- |
| Admin MacBook Air | Benchmark runner (first results) | Apple M1, 8 cores, 8 GB RAM, macOS 26.4. Hostname `Admins-MacBook-Air-6.local`. Disk 87% full (25 GiB free) on 2026-12-10. Long uptime; load average reads ~5 while CPU is mostly idle — `tools/machine_guard.py` therefore judges “busy” from load + idle % + heat together. |
| Server’s Mac mini (`servers-mac-mini.local`, 192.168.68.111 on the home LAN) | Holds the media | Bluey at `/Volumes/Bard/Series/Bluey` (seasons `Bluey 1/2/3`). SMB advertised; SSH port open. |

## Episode access — exact situation (2026-12-10)

- Episodes are **not** on the Admin MacBook; no Bard mount exists there.
- On the Server Mac mini they **are** at `/Volumes/Bard/Series/Bluey`,
  verified read-only in stages 1–2b (150 episodes inventoried; first
  episode of each season hashed/probed; derived WAVs and extracted SRTs
  staged in `/Users/server/Public/scope-transcription-bench-bluey/`).
- **Bard itself is not shared:** `sharing -l` on the Mac mini lists only
  `server’s Public Folder` → `/Users/server/Public` (guest access on).
- Fetch tests from the Admin MacBook, all timed and all failed without any
  settings being changed:
  - `ssh server@servers-mac-mini.local` → Permission denied (publickey)
    (Admin MacBook has no SSH keypair);
  - guest SMB mount of the Public share (CLI) → Authentication error;
  - reverse direction, tested on the Mac mini: `ssh admin@Admins-MacBook-Air-6.local`
    → Permission denied (publickey), exit 255, nothing sent.

To fetch the staged WAV/SRT files, the owner picks one path:
**(a)** mount the Public share in Finder signed in as the `server`
account and copy `scope-transcription-bench-bluey/` to the Admin MacBook;
**(b)** authorise an SSH public key between the two Macs; or
**(c)** share Bard (or the bench folder) over SMB to the Admin account.
After a verified copy on the Admin MacBook, the Public-folder copies on
the Mac mini should be removed (that folder is guest-readable on the LAN).

## Verify / fetch commands (once a path exists)

```bash
# Verify local copies against manifest receipts (size + SHA-256)
BENCH_MEDIA_ROOT=/path/to/local/media \
  python3 tools/fetch_verify.py media/bluey/catalog.json --print-fetch-commands

# LAN fetch example (only works once SSH/SMB authorisation exists):
rsync -av --progress \
  server@servers-mac-mini.local:/Volumes/Bard/Series/Bluey/<season>/<episode-folder>/<file> \
  "$BENCH_MEDIA_ROOT/bluey/<season>/"
```

Extracted clip audio and subtitle files live under git-ignored `work/`
(or the local media root) only — never in this repo.

## Building manifests on the media machine

Run this **on the Server Mac mini** (reads/hash­es real files, writes only
receipts; per-file time limits; existing receipts skipped):

```bash
python3 tools/ingest_manifest.py \
  --root /Volumes/Bard/Series/Bluey \
  --out media/bluey \
  --pick-first-per-season \
  --source-series-root /Volumes/Bard/Series
```

The first-episode receipts committed here were produced by equivalent
stage-1/2/2b read-only passes on that machine (2026-12-10); a full
147-episode ingest is queued in `docs/RESUME.md`.
