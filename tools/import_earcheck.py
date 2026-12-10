#!/usr/bin/env python3
"""Import an owner-pasted/downloaded ear-check JSON into a clip reference.

Owners paste corrected references exactly as downloaded from the ear-check
page (or paste JSON in chat). Real hand edits embed speaker changes inside
one segment's text, e.g.:

    "Daddle-daddle-da! \\n\\nBINGO: Dad, I want to be the piano."

This importer:
  * splits a segment at every embedded `NAME:` speaker label,
  * shares the segment's time span across the parts in proportion to their
    text length (documented in the output `method` — sub-times inside one
    subtitle cue are estimates, the cue boundaries themselves are exact),
  * the first part inherits the segment's speaker/sung flags; later parts
    get their label as speaker and sung=false (a speaker change is a new
    spoken utterance unless the owner re-ticks it),
  * trims whitespace, validates times/speakers, writes reference.json.

Usage:
  python3 tools/import_earcheck.py --input pasted.json \
      --out references/bluey/season-01/s01e01/clip-01/reference.json
"""
import argparse
import json
import re
import sys

LABEL_RE = re.compile(r"(BLUEY|BINGO|DAD|MUM|OTHER|BOTH|UNKNOWN):\s*", re.I)
# Colon-less labels owners write after a line break, e.g. "\n\nbingo Thanks, Dad."
# Anchored to line starts so ordinary mentions ("Okay, Bingo.") are not labels.
LABEL_NOCOLON_RE = re.compile(r"(?m)(?:^|\n)\s*-?\s*(bluey|bingo|dad|mum)\s+(?=[A-Z])")
ALLOWED = {"BLUEY", "BINGO", "DAD", "MUM", "CLERK", "CUSTOMER", "OTHER", "BOTH", "UNKNOWN", None}


def _label_matches(text):
    """All speaker-label matches (colon form wins on overlap), sorted."""
    out = [(m.start(), m.end(), m.group(1).upper()) for m in LABEL_RE.finditer(text)]
    for m in LABEL_NOCOLON_RE.finditer(text):
        s, e = m.span(1)
        if any(not (e <= cs or s >= ce) for cs, ce, _ in out):
            continue
        out.append((m.start(1), m.end(), m.group(1).upper()))
    return sorted(out)


def split_segment(seg):
    text = str(seg.get("text", ""))
    matches = _label_matches(text)
    # Only treat as speaker-change labels when not at the very start with
    # the segment speaker already equal (that is just a redundant label).
    parts = []  # (speaker_or_None_for_first, cleaned_text)
    if not matches:
        return [(seg.get("speaker"), seg.get("sung", False), " ".join(text.split()))]
    pos = 0
    for mstart, mend, spk in matches:
        before = text[pos:mstart].strip()
        if before:
            parts.append((None, " ".join(before.split())))
        parts.append((spk, None))  # placeholder filled below
        pos = mend
    tail = text[pos:].strip()
    if tail:
        # attach tail to the last placeholder
        for i in range(len(parts) - 1, -1, -1):
            if parts[i][1] is None:
                parts[i] = (parts[i][0], " ".join(tail.split()))
                break
    # drop empty placeholders, resolve first-part speaker
    cleaned = []
    for spk, txt in parts:
        if not txt:
            continue
        cleaned.append((spk, txt))
    if not cleaned:
        return [(seg.get("speaker"), seg.get("sung", False), " ".join(text.split()))]
    out = []
    first = True
    for spk, txt in cleaned:
        if first and spk is None:
            out.append((seg.get("speaker"), seg.get("sung", False), txt))
        elif first:
            # label at start equals an explicit speaker: keep it, inherit sung
            out.append((spk, seg.get("sung", False), txt))
        else:
            out.append((spk, False, txt))
        first = False
    return out


def import_ref(data):
    segments = []
    splits = 0
    for seg in data.get("segments") or []:
        parts = split_segment(seg)
        if len(parts) > 1:
            splits += 1
        start, end = float(seg["start"]), float(seg["end"])
        total_chars = sum(len(t) for _, _, t in parts) or 1
        cursor = start
        for j, (spk, sung, txt) in enumerate(parts):
            if j == len(parts) - 1:
                pend = end
            else:
                pend = cursor + (end - start) * (len(txt) / total_chars)
            segments.append({
                "start": round(cursor, 3), "end": round(pend, 3),
                "speaker": spk, "sung": bool(sung), "text": txt, "words": [],
            })
            cursor = pend
    segments.sort(key=lambda s: (s["start"], s["end"]))
    out = dict(data)
    out["segments"] = segments
    out["kind"] = "bluey-hand-checked"
    out["ear_checked"] = True
    out["method"] = (
        str(data.get("method", "")).rstrip()
        + " Ear-checked by owner via T3 ear-check interface; embedded speaker-change"
          " lines inside a cue were split into separate segments by"
          " tools/import_earcheck.py, sharing the cue time span in proportion to"
          " text length (sub-cue times are estimates; cue boundaries are exact)."
          f" Splits applied: {splits}."
    )
    return out, splits


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    with open(a.input, encoding="utf-8") as f:
        data = json.load(f)
    out, splits = import_ref(data)
    # validation
    for s in out["segments"]:
        assert s["speaker"] in ALLOWED, f"bad speaker {s['speaker']!r}"
        assert s["end"] >= s["start"], f"bad times {s}"
        assert s["text"], f"empty text {s}"
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    spk = sorted({s["speaker"] for s in out["segments"] if s["speaker"]})
    print(f"wrote {a.out}: {len(out['segments'])} segments ({splits} split), speakers={spk}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
