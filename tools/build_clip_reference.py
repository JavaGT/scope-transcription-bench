#!/usr/bin/env python3
"""Build a short test clip + subtitle-derived reference from an episode WAV+SRT.

Picks the most dialogue-dense 55 s window (after the intro) from the plain
English subtitle track (stream 3), cleans SDH notes/markers/labels, cuts the
WAV slice with ffmpeg, and writes reference.json with cue-level times rebased
to the clip. Word times are left empty (subtitles are cue-level, not word
level) — never invented. The result is a subtitle-derived DRAFT reference:
`checked_by` states plainly that a human ear-check is still pending.

Usage:
  python3 tools/build_clip_reference.py \
    --wav bluey-s01e01.wav --srt bluey-s01e01-stream3.srt \
    --episode bluey/season-01/s01e01 \
    --out-dir references/bluey/season-01/s01e01/clip-01 \
    --clip-wav work/bluey/season-01/s01e01/clip-01.wav
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

TS = re.compile(r"(\d\d):(\d\d):(\d\d),(\d\d\d)\s*-->\s*(\d\d):(\d\d):(\d\d),(\d\d\d)")
TAG = re.compile(r"<[^>]+>")
SDH = re.compile(r"\([^)]*\)")
LABEL = re.compile(r"^([A-Z][A-Za-z' ]{1,24}):\s*(.+)$")


def parse_srt(path):
    cues = []
    text = open(path, encoding="utf-8", errors="replace").read()
    for block in re.split(r"\n\s*\n", text):
        m = TS.search(block)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        body = TS.sub("", block)
        body = "\n".join(l for l in body.splitlines() if not l.strip().isdigit())
        cues.append({"start": start, "end": end, "raw": body.strip()})
    return cues


def clean_cue(raw):
    """Return (text, speaker_label_or_None, sung) after SDH cleaning.

    Sung lines are marked with #...# in these subtitles (measured on Bluey
    S01E01: scat/song syllables like '# Bom-be-dom-de-dom, bum bongos. #').
    They are flagged, not deleted: word scores are reported dialogue-only
    alongside all-in, because syllable slicing of singing is arbitrary.
    """
    sung = bool(re.search(r"#[^#]*#", TAG.sub("", raw)) or TAG.sub("", raw).strip().startswith("#"))
    t = TAG.sub("", raw)
    t = SDH.sub(" ", t)
    t = t.replace("#", " ")
    t = " ".join(t.split())
    t = t.lstrip("-* ").strip()
    if not t or t == "seg 1":
        return "", None, sung
    m = LABEL.match(t)
    if m and len(m.group(1).split()) <= 3:
        speaker = re.sub(r"[^A-Z0-9]+", "_", m.group(1).strip().upper()).strip("_")
        return m.group(2).strip(), speaker, sung
    return t, None, sung


def cleaned_cues(path):
    out = []
    for c in parse_srt(path):
        text, speaker, sung = clean_cue(c["raw"])
        if text:
            out.append({"start": c["start"], "end": c["end"], "text": text,
                        "speaker": speaker, "sung": sung})
    return out


def pick_window(cues, duration, search_after, search_span=300):
    best = None
    t = float(search_after)
    last_start = search_after + search_span
    while t <= last_start:
        window = [c for c in cues if c["end"] > t and c["start"] < t + duration]
        # Speech density only: sung/chorus chars do not make a good test window.
        chars = sum(len(c["text"]) for c in window if not c.get("sung"))
        score = chars
        if best is None or score > best[0]:
            best = (score, t, window)
        t += 5
    return best  # (chars, start, cues)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--wav", required=True)
    p.add_argument("--srt", required=True)
    p.add_argument("--episode", required=True, help="e.g. bluey/season-01/s01e01")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--clip-wav", required=True)
    p.add_argument("--duration", type=float, default=55)
    p.add_argument("--search-after", type=float, default=45)
    p.add_argument("--window-start", type=float, default=None, help="override auto-pick")
    a = p.parse_args()

    cues = cleaned_cues(a.srt)
    if a.window_start is not None:
        start = a.window_start
        window = [c for c in cues if c["end"] > start and c["start"] < start + a.duration]
        chars = sum(len(c["text"]) for c in window)
    else:
        chars, start, window = pick_window(cues, a.duration, a.search_after)
    if not window:
        print("no dialogue cues found in any window", file=sys.stderr)
        return 1
    print(f"window start={start:.1f}s duration={a.duration}s cues={len(window)} chars={chars}")

    os.makedirs(os.path.dirname(os.path.abspath(a.clip_wav)), exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-ss", str(start), "-t", str(a.duration),
         "-i", a.wav, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", a.clip_wav],
        check=True, timeout=120, capture_output=True)

    segments = []
    for c in window:
        segments.append({
            "start": round(max(0.0, c["start"] - start), 3),
            "end": round(min(a.duration, c["end"] - start), 3),
            "speaker": c["speaker"],
            "sung": bool(c.get("sung")),
            "text": c["text"],
            "words": [],
        })
    speakers = sorted({s["speaker"] for s in segments if s["speaker"]})
    os.makedirs(a.out_dir, exist_ok=True)
    reference = {
        "episode": a.episode + "/clip-01",
        "kind": "bluey-subtitle-derived",
        "method": (
            "Built automatically from the plain English subtitle track (stream 3, "
            "subrip) of the episode: colour tags removed, parenthesised SDH sound "
            "descriptions removed, '*'/'seg 1' markers removed, leading '-' dialogue "
            "marks removed, 'NAME:' speaker labels kept as speaker fields where present. "
            "Window chosen as the most dialogue-dense 55 s after the intro "
            "(sung/chorus cue characters do not count toward density). Cue times "
            "are subtitle times rebased to the clip; word times are absent (null), not guessed. "
            "Sung cue segments are flagged sung=true and also scored dialogue-only (see score.py)."
        ),
        "checked_by": "subtitle-derived draft 2026-12-10, ASR-cross-checked in scoring; HUMAN EAR-CHECK STILL PENDING (owner/listener must listen and correct before any accuracy claim is treated as final)",
        "checked_on": "2026-12-10 (draft)",
        "window_start_seconds_in_episode": round(start, 3),
        "window_duration_seconds": a.duration,
        "source_srt_file_name": os.path.basename(a.srt),
        "source_srt_sha256": sha256_of(a.srt),
        "source_wav_file_name": os.path.basename(a.wav),
        "source_wav_sha256": sha256_of(a.wav),
        "subtitle_speakers_detected_in_cue_labels": speakers,
        "segments": segments,
    }
    out_path = os.path.join(a.out_dir, "reference.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(reference, f, indent=2, ensure_ascii=False)
    print(f"wrote {a.clip_wav}")
    print(f"wrote {out_path} ({len(segments)} segments, speakers={speakers})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
