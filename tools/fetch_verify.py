#!/usr/bin/env python3
"""Verify local episode copies against manifest receipts. Print fetch commands.

Usage:
  BENCH_MEDIA_ROOT=/path/to/local/media \
    python3 tools/fetch_verify.py media/bluey/catalog.json [--print-fetch-commands]

Local layout expected: $BENCH_MEDIA_ROOT/<series>/<season_slug>/<file_name>
(or the receipt's relative_path_from_series_root under the series root).
This script only reads local files; it never downloads anything itself.
"""
import argparse
import hashlib
import json
import os
import sys


def load_receipts(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "episodes" in data:
        return data["episodes"]
    return [data]


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def local_candidates(entry, root):
    series = entry.get("series", "")
    cands = []
    if entry.get("relative_path_from_series_root"):
        rel = entry["relative_path_from_series_root"]
        # rel may be "Bluey/Bluey 1/<folder>/<file>" -> try several roots
        cands.append(os.path.join(root, series, rel))
        cands.append(os.path.join(root, rel))
    cands.append(os.path.join(root, series, entry.get("season_slug", ""), entry.get("file_name", "")))
    return cands


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("manifests", nargs="+")
    p.add_argument("--media-root", default=os.environ.get("BENCH_MEDIA_ROOT", ""))
    p.add_argument("--print-fetch-commands", action="store_true")
    p.add_argument("--no-hash", action="store_true", help="size check only (faster)")
    a = p.parse_args()
    if not a.media_root:
        print("set --media-root or BENCH_MEDIA_ROOT", file=sys.stderr)
        return 2

    entries = []
    for m in a.manifests:
        entries.extend(load_receipts(m))

    all_ok = True
    for e in entries:
        found = next((c for c in local_candidates(e, a.media_root) if os.path.exists(c)), None)
        label = e.get("file_name")
        if not found:
            all_ok = False
            print(f"MISSING  {label}")
            continue
        size = os.path.getsize(found)
        if e.get("size_bytes") is not None and size != e["size_bytes"]:
            all_ok = False
            print(f"SIZE-MISMATCH {label}: local {size} != manifest {e['size_bytes']}")
            continue
        if not a.no_hash and e.get("sha256"):
            digest = sha256_of(found)
            if digest != e["sha256"]:
                all_ok = False
                print(f"HASH-MISMATCH {label}: local {digest} != manifest {e['sha256']}")
                continue
        print(f"OK       {label} ({size} bytes) at {found}")

    if a.print_fetch_commands:
        print("\n# Fetch commands (run from the Admin MacBook; media stays off GitHub):")
        for e in entries:
            host = e.get("source_host") or "servers-mac-mini.local"
            src = e.get("source_full_path") or \
                f"/Volumes/Bard/Series/Bluey/{e.get('season_on_disk')}/<episode-folder>/{e.get('file_name')}"
            dst = os.path.join(a.media_root, e.get("series", ""), e.get("season_slug", ""))
            print(f'rsync -av --progress "{host}:{src}" "{dst}/"  # user: server (adjust if needed)')
        print("# If rsync/ssh is not authorised, ask the owner to share Bard over SMB,")
        print("# mount it, and copy the same files; then re-run this verifier.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
