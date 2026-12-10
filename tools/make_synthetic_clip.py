#!/usr/bin/env python3
"""Make synthetic-speech clip-01: two macOS voices taking turns.

Each sentence is generated as its own file (known exact text), converted to
16 kHz mono WAV, then joined with 0.4 s of silence. Sentence start/end
times are measured from the generated WAVs (wave module), never guessed.
Writes the audio (git-ignored work/) and references/.../reference.json.
This clip proves the harness works; it is NOT a Bluey result.
"""
import json
import os
import subprocess
import wave

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(REPO, "work", "synthetic-speech", "clip-01")
REF_DIR = os.path.join(REPO, "references", "synthetic-speech", "clip-01")
SILENCE_S = 0.4

LINES = [
    ("SPEAKER_A", "Samantha",
     "Hello, my name is Maker One, and I am testing the transcription bench."),
    ("SPEAKER_B", "Daniel",
     "Hello, my name is Maker Two, and I will check the words and the timing."),
    ("SPEAKER_A", "Samantha",
     "The quick brown fox jumps over the lazy dog near the river bank."),
    ("SPEAKER_B", "Daniel",
     "Please put the blue notebook on the table beside the yellow pencil."),
    ("SPEAKER_A", "Samantha",
     "Today the weather is sunny, so we can walk to the park after lunch."),
    ("SPEAKER_B", "Daniel",
     "Thank you for listening, and goodbye for now."),
]


def run(cmd, timeout=60):
    subprocess.run(cmd, check=True, timeout=timeout,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read_wav(path):
    with wave.open(path, "rb") as w:
        return w.getframerate(), w.readframes(w.getnframes())


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(REF_DIR, exist_ok=True)
    segments = []
    cursor = 0.0
    frames_all = []
    for i, (speaker, voice, text) in enumerate(LINES, 1):
        aiff = os.path.join(WORK, f"line-{i:02d}.aiff")
        wav = os.path.join(WORK, f"line-{i:02d}.wav")
        run(["say", "-v", voice, "-o", aiff, text])
        run(["ffmpeg", "-nostdin", "-y", "-i", aiff,
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
        rate, frames = read_wav(wav)
        duration = len(frames) // (2 * rate)
        start = cursor
        end = start + len(frames) / (2 * rate)
        segments.append({"start": round(start, 3), "end": round(end, 3),
                         "speaker": speaker, "voice": voice,
                         "text": text, "words": []})
        frames_all.append(frames)
        silence = b"\x00" * int(SILENCE_S * rate * 2)
        frames_all.append(silence)
        cursor = end + SILENCE_S
        print(f"line {i}: {speaker} {voice} {start:.2f}-{end:.2f}s")

    out_wav = os.path.join(WORK, "audio-16k.wav")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"".join(frames_all))

    reference = {
        "episode": "synthetic-speech/clip-01",
        "kind": "synthetic-known-script",
        "method": ("Exact script fed to macOS say voices Samantha (SPEAKER_A) "
                   "and Daniel (SPEAKER_B), one sentence per generated file; "
                   "segment times measured from the generated 16 kHz WAVs by "
                   "tools/make_synthetic_clip.py. Word times inside segments "
                   "are intentionally absent (null), not guessed."),
        "checked_by": "script-authored 2026-12-10 (owner may listen-check; "
                      "no human-ear claim is made beyond construction)",
        "checked_on": "2026-12-10",
        "audio_file": "work/synthetic-speech/clip-01/audio-16k.wav (git-ignored)",
        "segments": segments,
    }
    ref_path = os.path.join(REF_DIR, "reference.json")
    with open(ref_path, "w", encoding="utf-8") as f:
        json.dump(reference, f, indent=2)
    print(f"wrote {out_wav}")
    print(f"wrote {ref_path}")


if __name__ == "__main__":
    main()
