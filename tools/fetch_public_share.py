#!/usr/bin/env python3
"""Fetch staged bench files (WAVs + SRTs) from the Server Mac mini Public share.

Mounts the SMB share once with mount_smbfs (credentials come from a private
password file, e.g. delivered by T3 request_secret --delivery file; the
password is never printed or stored), copies the files named in the Bluey
manifests, verifies size+SHA-256 against those manifests, then unmounts.

Usage:
  python3 tools/fetch_public_share.py --password-file <private-file> \
      [--username server] [--host servers-mac-mini.local]
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def expected_files(manifest_dir):
    """{filename: (size_bytes, sha256)} from Bluey episode receipts."""
    expected = {}
    for season in sorted(os.listdir(manifest_dir)):
        sdir = os.path.join(manifest_dir, season)
        if not os.path.isdir(sdir):
            continue
        for fn in sorted(os.listdir(sdir)):
            if not fn.endswith(".json"):
                continue
            with open(os.path.join(sdir, fn), encoding="utf-8") as f:
                m = json.load(f)
            d = m.get("derived_audio") or {}
            if d.get("file_name"):
                expected[d["file_name"]] = (d.get("size_bytes"), d.get("sha256"))
            for st in m.get("subtitle_tracks") or []:
                if st.get("extracted_file"):
                    expected[st["extracted_file"]] = (st.get("size_bytes"), st.get("sha256"))
    return expected


def run(cmd, timeout):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--password-file", required=True)
    p.add_argument("--username", default="server")
    p.add_argument("--host", default="servers-mac-mini.local")
    p.add_argument("--share", default="server’s Public Folder")
    p.add_argument("--src-folder", default="scope-transcription-bench-bluey")
    p.add_argument("--dest", default=os.path.join(REPO, "work", "bluey-from-server"))
    p.add_argument("--manifest-dir", default=os.path.join(REPO, "media", "bluey"))
    a = p.parse_args()
    # Strip only the trailing newline the card file may add; keep any other
    # whitespace that could be part of the password.
    password = open(a.password_file, encoding="utf-8").read().rstrip("\r\n")
    if not password:
        print("password file is empty", file=sys.stderr)
        return 2

    expected = expected_files(a.manifest_dir)
    if not expected:
        print(f"no files listed in manifests under {a.manifest_dir}", file=sys.stderr)
        return 2
    print(f"expecting {len(expected)} staged file(s)")

    mountpoint = os.path.join(REPO, "work", "mnt-public")
    os.makedirs(mountpoint, exist_ok=True)
    os.makedirs(a.dest, exist_ok=True)
    url = "//{}:{}@{}/{}".format(
        urllib.parse.quote(a.username, safe=""),
        urllib.parse.quote(password, safe=""),
        a.host,
        urllib.parse.quote(a.share, safe=""),
    )
    rc, out = run(["mount_smbfs", url, mountpoint], timeout=30)
    if rc != 0:
        # mount_smbfs errors are generic, but scrub just in case.
        safe = out.replace(password, "<hidden>")
        print(f"mount failed rc={rc}: {safe}", file=sys.stderr)
        return 1
    print("mounted Public share")
    ok = True
    try:
        src_dir = os.path.join(mountpoint, a.src_folder)
        if not os.path.isdir(src_dir):
            print(f"staged folder not found in share: {a.src_folder}", file=sys.stderr)
            return 1
        for fname, (size, digest) in sorted(expected.items()):
            src = os.path.join(src_dir, fname)
            dst = os.path.join(a.dest, fname)
            if not os.path.exists(src):
                print(f"MISSING {fname}")
                ok = False
                continue
            shutil.copyfile(src, dst)
            got_size = os.path.getsize(dst)
            got_hash = sha256_of(dst)
            if size is not None and got_size != size:
                print(f"SIZE-MISMATCH {fname}: got {got_size}, manifest {size}")
                ok = False
            elif digest and got_hash != digest:
                print(f"HASH-MISMATCH {fname}: got {got_hash}, manifest {digest}")
                ok = False
            else:
                print(f"OK {fname} ({got_size} bytes) -> {dst}")
    finally:
        rc, out = run(["umount", mountpoint], timeout=15)
        print(f"unmounted (rc={rc})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
