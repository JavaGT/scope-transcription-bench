# media/ — receipts only, never media

One folder per series, one per season, one small JSON receipt per episode.
A receipt records: exact file name, episode folder name, size in bytes,
SHA-256 fingerprint, duration, stream list (including subtitle tracks),
and where the original lives (`source_full_path` on the owner’s Mac).
It never contains audio, video, or full subtitle files.

Adding a new series = adding `media/<new-series>/<season>/*.json`
receipts (built on the machine holding the files with
`tools/ingest_manifest.py`). Nothing else in the repo changes shape.

Current series: **Bluey** — 3 seasons × 50 episodes inventoried on the
Server Mac mini (2026-12-10); full receipts written for the first episode
of each season to start. See `bluey/catalog.json`.
