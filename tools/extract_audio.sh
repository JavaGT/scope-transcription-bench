#!/usr/bin/env bash
# Extract the 16 kHz mono WAV every bench tool expects.
# Usage: bash tools/extract_audio.sh <input.mp4|wav|...> <output.wav>
# The input stays wherever it lives (e.g. on the Server Mac mini);
# only the small WAV is written locally, under git-ignored work/.
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo "usage: $0 <input-media> <output.wav>" >&2
  exit 2
fi
IN="$1"; OUT="$2"
mkdir -p "$(dirname "$OUT")"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN" || true
# ffmpeg is given its own generous ceiling by the caller (run_one.py timeout);
# interactive use: wrap with `timeout 300s` / perl alarm if available.
ffmpeg -nostdin -y -i "$IN" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$OUT"
ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 "$OUT"
