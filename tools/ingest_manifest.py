#!/usr/bin/env python3
"""Build episode manifests (receipts) on the machine that holds the media.

Scans <root>/<season>/<episode-folder>/<file> (and flat files), probes with
ffprobe, hashes with SHA-256, and writes one small JSON receipt per episode
plus catalog.json. Media is never copied or altered. One file at a time,
per-file time limits, existing receipts are skipped unless --force.
Run this on the Server Mac mini (see docs/MACHINES-AND-ACCESS.md).

Usage:
  python3 tools/ingest_manifest.py --root /Volumes/Bard/Series/Bluey \
      --out media/bluey --pick-first-per-season
"""
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import time
from datetime import date

MEDIA_EXTS = {".mp4", ".mkv", ".mov", ".m4v", ".avi", ".webm"}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "episode"


def sha256_of(path, timeout_s):
    h, start, total = hashlib.sha256(), time.monotonic(), 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            total += len(chunk)
            if time.monotonic() - start > timeout_s:
                raise TimeoutError(f"hashing {path} exceeded {timeout_s}s at {total} bytes")
    return h.hexdigest()


def probe(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,codec_name",
             "-of", "json", path],
            capture_output=True, text=True, timeout=30).stdout
        return json.loads(out)
    except Exception as exc:  # noqa: BLE001
        return {"probe_error": f"{type(exc).__name__}: {exc}"}


def find_episodes(root):
    episodes = []  # (season_dir_name, episode_folder_or_None, file_path)
    for season in sorted(os.listdir(root)):
        sp = os.path.join(root, season)
        if not os.path.isdir(sp):
            continue
        for entry in sorted(os.listdir(sp)):
            ep = os.path.join(sp, entry)
            if os.path.isdir(ep):
                for fn in sorted(os.listdir(ep)):
                    if os.path.splitext(fn)[1].lower() in MEDIA_EXTS:
                        episodes.append((season, entry, os.path.join(ep, fn)))
            elif os.path.splitext(entry)[1].lower() in MEDIA_EXTS:
                episodes.append((season, None, ep))
    return episodes


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--series", default="bluey")
    p.add_argument("--source-series-root", default=None,
                   help="e.g. /Volumes/Bard/Series (recorded in receipts)")
    p.add_argument("--source-host", default=socket.gethostname())
    p.add_argument("--pick-first-per-season", action="store_true",
                   help="only hash/write the first episode of each season")
    p.add_argument("--hash-timeout", type=int, default=600)
    p.add_argument("--force", action="store_true")
    a = p.parse_args()

    episodes = find_episodes(a.root)
    print(f"found {len(episodes)} episode file(s) under {a.root}")
    picked, seen_seasons = [], set()
    for season, folder, path in episodes:
        if a.pick_first_per_season and season in seen_seasons:
            continue
        seen_seasons.add(season)
        picked.append((season, folder, path))
    if a.pick_first_per_season:
        print(f"picked first per season: {[os.path.basename(p) for _, _, p in picked]}")

    catalog = []
    for season, folder, path in picked:
        fname = os.path.basename(path)
        season_slug = slug(season)
        out_dir = os.path.join(a.out, season_slug)
        os.makedirs(out_dir, exist_ok=True)
        receipt_path = os.path.join(out_dir, slug(os.path.splitext(fname)[0]) + ".json")
        if os.path.exists(receipt_path) and not a.force:
            print(f"skip (receipt exists): {receipt_path}")
            with open(receipt_path, encoding="utf-8") as f:
                catalog.append(json.load(f))
            continue
        print(f"hashing {fname} ...", flush=True)
        meta = {}
        meta_path = os.path.join(os.path.dirname(path), "metadata.json")
        if os.path.exists(meta_path):
            try:
                with open(meta_path, encoding="utf-8") as f:
                    meta = json.load(f)
            except (OSError, ValueError):
                meta = {"unreadable": True}
        pr = probe(path)
        entry = {
            "series": a.series,
            "season_on_disk": season,
            "season_slug": season_slug,
            "episode_folder_on_disk": folder,
            "episode_title_from_filename": os.path.splitext(fname)[0],
            "file_name": fname,
            "relative_path_from_series_root": os.path.relpath(
                path, a.source_series_root) if a.source_series_root else
                os.path.relpath(path, os.path.dirname(os.path.dirname(a.root))),
            "size_bytes": os.path.getsize(path),
            "sha256": sha256_of(path, a.hash_timeout),
            "duration_seconds": None,
            "streams": [],
            "source_host": a.source_host,
            "source_series_root": a.source_series_root,
            "source_full_path": path,
            "episode_metadata_json": meta,
            "status": "verified-on-source-machine",
            "ingested_on": date.today().isoformat(),
            "ingested_by_hostname": socket.gethostname(),
        }
        try:
            entry["duration_seconds"] = round(float(pr["format"]["duration"]), 3)
            entry["streams"] = [{"codec_type": s.get("codec_type"),
                                 "codec_name": s.get("codec_name")}
                                for s in pr.get("streams") or []]
        except (KeyError, TypeError, ValueError):
            entry["probe"] = pr
        with open(receipt_path, "w", encoding="utf-8") as f:
            json.dump(entry, f, indent=2, ensure_ascii=False)
        print(f"wrote {receipt_path} sha256={entry['sha256'][:12]}...")
        catalog.append(entry)

    catalog_path = os.path.join(a.out, "catalog.json")
    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump({
            "series": a.series,
            "episodes_found_total": len(episodes),
            "pick_first_per_season": bool(a.pick_first_per_season),
            "episodes_in_catalog": len(catalog),
            "generated_on": date.today().isoformat(),
            "generated_by_hostname": socket.gethostname(),
            "episodes": catalog,
        }, f, indent=2, ensure_ascii=False)
    print(f"catalog -> {catalog_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
