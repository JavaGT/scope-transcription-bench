#!/usr/bin/env python3
"""Run ONE tool on ONE audio file, safely, and receipt it to disk.

Safety: machine_guard check first, nice 10, hard wall-clock timeout,
peak memory via /usr/bin/time -l, run.json written at start ("running")
and atomically replaced at end ("done"/"error"). Re-running a finished
tool+episode without --force is a no-op (the resume mechanism).

Usage:
  python3 tools/run_one.py --tool whispermlx-medium-mlx-4bit \
      --episode synthetic-speech/clip-01 \
      --audio work/synthetic-speech/clip-01/audio-16k.wav [--timeout 600]
"""
import argparse
import json
import os
import platform
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import machine_guard  # noqa: E402
import normalize as normalize_mod  # noqa: E402


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


def load_bench_cfg():
    with open(os.path.join(REPO, "configs", "bench.json"), encoding="utf-8") as f:
        return json.load(f)["machine_safety"]


def audio_sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_command(tool, audio, out_dir):
    stem = os.path.splitext(os.path.basename(audio))[0]
    if tool == "whispermlx-medium-mlx-4bit":
        cmd = ["whispermlx", audio, "--model", "mlx-community/whisper-medium-mlx-4bit",
               "--output_dir", out_dir, "--output_format", "json",
               "--language", "en", "--verbose", "False"]
        return cmd, os.path.join(out_dir, stem + ".json")
    if tool == "whispermlx-large-v3-turbo":
        cmd = ["whispermlx", audio, "--model", "mlx-community/whisper-large-v3-turbo",
               "--output_dir", out_dir, "--output_format", "json",
               "--language", "en", "--verbose", "False"]
        return cmd, os.path.join(out_dir, stem + ".json")
    if tool == "whispermlx-large-v3-turbo-diarized":
        # HF token is injected at exec time from the HF_TOKEN env var in main()
        # and never written into the committed receipt's command list.
        cmd = ["whispermlx", audio, "--model", "mlx-community/whisper-large-v3-turbo",
               "--output_dir", out_dir, "--output_format", "json",
               "--language", "en", "--verbose", "False", "--diarize"]
        return cmd, os.path.join(out_dir, stem + ".json")
    if tool.startswith("whispercpp-"):
        model = os.environ.get("BENCH_WHISPERCPP_MODEL",
                               os.path.join(REPO, "work", "models", "ggml-large-v3-turbo-q5_0.bin"))
        prefix = os.path.join(out_dir, stem + ".whispercpp")
        cmd = ["whisper-cli", "-m", model, "-f", audio, "-l", "en", "-ojf"]
        if not tool.endswith("-seg"):
            cmd += ["-ml", "1"]  # token mode; -seg variant = natural phrase segments
        cmd += ["-of", prefix]
        return cmd, prefix + ".json"
    if tool.startswith("hex-"):
        hex_models = {
            "hex-parakeet-unified-en": "parakeet_unified_en",
            "hex-granite-speech-5.0": "granite_speech_5",
            "hex-sensevoice-small": "sense_voice_small",
            "hex-cohere-transcribe": "cohere_transcribe",
            "hex-qwen3-asr-0-6b": "qwen3_asr06_b",
            "hex-parakeet-v3": "parakeet_v3",
            "hex-whisper-large-v3-turbo": "whisper_large_v3_turbo",
            "hex-nemotron-3-5": "nemotron_3_5_asr",
            "hex-qwen3-asr-1-7b": "qwen3_asr_1_7b",
            "hex-orukeet": "orukeet",
            "hex-fluid-speech-pro": "fluid_speech_pro",
            "hex-parakeet-ultra": "parakeet_ultra",
            "hex-underdog-bark-3-pro": "underdog_bark_3_pro",
        }
        if tool not in hex_models:
            raise ValueError(f"unknown hex tool {tool!r} (see HEX_MODELS in run_one.py)")
        out = os.path.join(out_dir, stem + ".hex.json")
        inner = f"hex transcribe --model {shlex.quote(hex_models[tool])} --json {shlex.quote(audio)} > {shlex.quote(out)}"
        return ["bash", "-c", inner], out
    if tool == "mlx-whisper-large-v3-turbo":
        cmd = ["mlx_whisper", audio, "--model", "mlx-community/whisper-large-v3-turbo",
               "--output-dir", out_dir, "--output-format", "json",
               "--language", "en", "--word-timestamps", "True"]
        return cmd, os.path.join(out_dir, stem + ".json")
    if tool in ("whisperkit-turbo-ane", "whisperkit-turbo-cpuonly", "whisperkit-turbo-diarized"):
        cmd = ["whisperkit-cli", "transcribe", "--audio-path", audio,
               "--model", "large-v3-v20240930_626MB", "--word-timestamps",
               "--report", "--report-path", out_dir, "--language", "en"]
        if tool == "whisperkit-turbo-cpuonly":
            cmd += ["--audio-encoder-compute-units", "cpuOnly",
                    "--text-decoder-compute-units", "cpuOnly"]
        if tool == "whisperkit-turbo-diarized":
            cmd += ["--diarization"]
        return cmd, os.path.join(out_dir, stem + ".json")
    if tool.startswith("whisperkit-diarize"):
        out = os.path.join(out_dir, stem + ".rttm")
        cmd = ["whisperkit-cli", "diarize", "--audio-path", audio, "--rttm-path", out]
        if tool == "whisperkit-diarize3":
            cmd += ["--num-speakers", "3"]  # configured variant: forced speaker count
        _wkthr = {"whisperkit-diarize-thr02": "0.2", "whisperkit-diarize-thr03": "0.3", "whisperkit-diarize-thr045": "0.45"}
        if tool in _wkthr:
            cmd += ["--cluster-distance-threshold", _wkthr[tool]]
        return cmd, out
    if tool == "apple-speech-analyzer-en":
        binary = os.environ.get("APPLE_SA_BIN",
                                os.path.join(REPO, "work", "apple-speech-analyzer", "transcribe"))
        out = os.path.join(out_dir, stem + ".applesa.json")
        return [binary, audio, "--lang", "en-US", "--out", out], out
    if tool in ("fluidaudio-parakeet-ultra", "fluidaudio-diarize-offline",
                "fluidaudio-diarize-streaming", "fluidaudio-diarize3"):
        binary = os.environ.get("FLUIDAUDIO_BIN",
                                os.path.expanduser("~/Development/FluidAudio/.build/release/fluidaudiocli"))
        if tool == "fluidaudio-parakeet-ultra":
            out = os.path.join(out_dir, stem + ".fluid.json")
            return [binary, "transcribe", audio, "--model-version", "ultra",
                    "--word-timestamps", "--output-json", out], out
        out = os.path.join(out_dir, stem + ".fluid-diarize.json")
        if tool == "fluidaudio-diarize-streaming":
            return [binary, "process", audio, "--output", out], out
        cmd = [binary, "process", audio, "--mode", "offline", "--output", out,
               "--compute-units", "ane"]
        if tool == "fluidaudio-diarize3":
            cmd += ["--num-speakers", "3"]  # configured variant: forced count
        return cmd, out
    if tool == "insanely-fast-whisper-large-v3":
        out = os.path.join(out_dir, stem + ".insanely.json")
        cmd = ["insanely-fast-whisper", "--file-name", audio,
               "--model-name", "openai/whisper-large-v3", "--device-id", "mps",
               "--timestamp", "word", "--transcript-path", out]
        return cmd, out
    if tool in ("sherpa-parakeet-v3-int8", "sherpa-moonshine-base-int8"):
        sherpa_py = os.path.expanduser(os.environ.get(
            "SHERPA_PYTHON", "~/Development/bench-venv-sherpa/bin/python"))
        kind = "parakeet" if "parakeet" in tool else "moonshine"
        model_dir = os.path.join(REPO, "work", "models", tool)
        out = os.path.join(out_dir, stem + ".sherpa.json")
        script = os.path.join(REPO, "tools", "sherpa_transcribe.py")
        cmd = [sherpa_py, script, "--kind", kind, "--model-dir", model_dir,
               "--audio", audio, "--out", out]
        return cmd, out
    if tool.startswith("sherpa-diarize"):
        sherpa_py = os.path.expanduser(os.environ.get(
            "SHERPA_PYTHON", "~/Development/bench-venv-sherpa/bin/python"))
        model_dir = os.path.join(REPO, "work", "models", "sherpa-diarize")
        out = os.path.join(out_dir, stem + ".sherpa-diarize.json")
        cmd = [sherpa_py, os.path.join(REPO, "tools", "sherpa_diarize.py"),
               "--seg-model", os.path.join(model_dir, "model.int8.onnx"),
               "--emb-model", os.path.join(model_dir, "wespeaker_en_voxceleb_resnet34_LM.onnx"),
               "--audio", audio, "--out", out]
        _thr = {"sherpa-diarize-t06": "0.6", "sherpa-diarize-t07": "0.7", "sherpa-diarize-t08": "0.8"}
        if tool in _thr:
            cmd += ["--threshold", _thr[tool]]
        return cmd, out
    if tool == "senko-diarize":
        py = os.path.expanduser(os.environ.get(
            "SENKO_PYTHON", "~/scope-transcription/.venv-senko/bin/python"))
        out = os.path.join(out_dir, stem + ".senko.json")
        cmd = [py, os.path.join(REPO, "tools", "senko_diarize.py"), audio,
               "-o", out, "--format", "json", "--device", "auto"]
        return cmd, out
    raise ValueError(f"unknown tool {tool!r} (see configs/tools.json)")


def gpu_util_percent():
    """System GPU 'Device Utilization %' from ioreg (unprivileged).

    System-wide, not per-process: attributable to the bench run only
    because runs are one-at-a-time. ANE utilization has no equivalent
    unprivileged counter found (powermetrics needs sudo) — not faked.
    """
    try:
        out = subprocess.run(["ioreg", "-r", "-c", "IOAccelerator", "-l"],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r'"Device Utilization %"\s*=\s*(\d+)', out)
    return int(m.group(1)) if m else None


def parse_time_l(path):
    info = {"peak_rss_bytes": None, "peak_rss_mb": None}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return info
    m = re.search(r"(\d+)\s+maximum resident set size", text) \
        or re.search(r"maximum resident set size\s*:\s*(\d+)", text)
    if m:
        info["peak_rss_bytes"] = int(m.group(1))
        info["peak_rss_mb"] = round(int(m.group(1)) / (1024 * 1024), 1)
    m = re.search(r"(\d+)\s+peak memory footprint", text)
    if m:
        info["peak_memory_footprint_bytes"] = int(m.group(1))
        info["peak_memory_footprint_mb"] = round(int(m.group(1)) / (1024 * 1024), 1)
    m = re.search(r"([0-9.]+)\s+real\s+([0-9.]+)\s+user\s+([0-9.]+)\s+sys", text)
    if m:
        real, user, sys_s = float(m.group(1)), float(m.group(2)), float(m.group(3))
        info["elapsed_real_s"] = real
        info["time_l_real_seconds"] = real  # corrected: older receipts held user time here
        info["cpu_user_s"] = user
        info["cpu_sys_s"] = sys_s
        info["cpu_total_s"] = round(user + sys_s, 2)
    for key, pat in (("page_faults", r"(\d+)\s+page faults"),
                     ("instructions_retired", r"(\d+)\s+instructions retired"),
                     ("cycles_elapsed", r"(\d+)\s+cycles elapsed")):
        mm = re.search(pat, text)
        if mm:
            info[key] = int(mm.group(1))
    return info


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--tool", required=True)
    p.add_argument("--episode", required=True, help="e.g. synthetic-speech/clip-01")
    p.add_argument("--audio", required=True, help="16 kHz mono WAV path")
    p.add_argument("--timeout", type=int, default=None, help="seconds; default from configs/bench.json")
    p.add_argument("--force", action="store_true", help="redo even if a done receipt exists")
    a = p.parse_args()

    cfg = load_bench_cfg()
    timeout_s = a.timeout or cfg["per_run_timeout_seconds_clip"]
    out_dir = os.path.join(REPO, "results", a.episode, a.tool)
    os.makedirs(out_dir, exist_ok=True)
    run_path = os.path.join(out_dir, "run.json")

    if not a.force and os.path.exists(run_path):
        with open(run_path, encoding="utf-8") as f:
            prev = json.load(f)
        if prev.get("status") == "done":
            print(f"skip (already done): {run_path}")
            return 0

    if not os.path.exists(a.audio):
        print(f"audio not found: {a.audio}", file=sys.stderr)
        return 2

    guard_check = machine_guard.evaluate(cfg)
    guard = {"report": guard_check}
    if guard_check["decision"] != "GO":
        print(f"NO-GO: load={guard_check['loadavg_1_5_15']} idle={guard_check['cpu_idle_percent']}% thermal_ok={guard_check['thermal_ok']}; paused, nothing run", file=sys.stderr)
        return 3

    cmd, raw_out = build_command(a.tool, a.audio, out_dir)
    exec_cmd = cmd
    if a.tool == "whispermlx-large-v3-turbo-diarized":
        token = os.environ.get("HF_TOKEN", "")
        offline = os.environ.get("HF_HUB_OFFLINE") == "1"
        if not token and not offline:
            print("blocked: HF_TOKEN not in environment (needed for gated pyannote model); nothing run", file=sys.stderr)
            return 2
        exec_cmd = cmd + (["--hf_token", token] if token else [])  # receipt stores `cmd` without the token
    receipt = {
        "tool": a.tool, "episode": a.episode, "audio": a.audio,
        "audio_sha256": audio_sha256(a.audio),
        "status": "running", "started_at": now_iso(),
        "machine": {"hostname": platform.node(), "machine": platform.machine(),
                    "platform": platform.platform()},
        "guard_before": guard, "timeout_seconds": timeout_s,
        "nice": cfg["nice_level"], "command": cmd,
    }
    atomic_write_json(run_path, receipt)
    print(f"started {a.tool} on {a.episode} (timeout {timeout_s}s), receipt: {run_path}", flush=True)

    timing_path = os.path.join(out_dir, "time-l.txt")
    wrapped = ["/usr/bin/time", "-l", "-o", timing_path,
               "nice", "-n", str(cfg["nice_level"])] + exec_cmd
    t0 = time.monotonic()
    status, rc = "error", None
    log_path = os.path.join(out_dir, "run.log")
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            # Own session/process group so a timeout kills the WHOLE job
            # tree (time -> nice -> tool), not just the /usr/bin/time wrapper.
            proc = subprocess.Popen(wrapped, stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            gpu_samples = []
            stop_evt = threading.Event()
            def _sample_gpu():
                while not stop_evt.is_set():
                    v = gpu_util_percent()
                    if v is not None:
                        gpu_samples.append(v)
                    stop_evt.wait(1.0)
            sampler = threading.Thread(target=_sample_gpu, daemon=True)
            sampler.start()
            try:
                rc = proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                proc.wait(timeout=15)
                raise
            finally:
                stop_evt.set()
                sampler.join(timeout=6)
        status = "done" if rc == 0 and os.path.exists(raw_out) else "error"
    except subprocess.TimeoutExpired:
        status = "timeout"
        rc = None
    elapsed = round(time.monotonic() - t0, 2)
    receipt.update({
        "status": status, "finished_at": now_iso(),
        "elapsed_seconds": elapsed, "returncode": rc,
        "guard_after": {"loadavg": list(os.getloadavg())},
        "time_l": parse_time_l(timing_path),
        "gpu": ({"samples_n": len(gpu_samples),
                 "util_mean_pct": round(sum(gpu_samples) / len(gpu_samples), 1) if gpu_samples else None,
                 "util_max_pct": max(gpu_samples) if gpu_samples else None,
                 "note": "system-wide IOAccelerator Device Utilization % sampled ~1/s during run (one heavy job at a time, so attributable to this run); ANE not measurable unprivileged"} if 'gpu_samples' in dir() else {"samples_n": 0}),
        "raw_output": os.path.relpath(raw_out, REPO),
        "log": os.path.relpath(log_path, REPO),
    })
    if status == "done":
        try:
            with open(raw_out, encoding="utf-8") as f:
                try:
                    raw = json.load(f)
                except ValueError:
                    f.seek(0)
                    raw = {"_plain_text": f.read()}  # e.g. hex plain-text fallback
            norm = normalize_mod.normalize(a.tool, raw)
            norm_path = os.path.join(out_dir, "transcript.normalized.json")
            senko_extra = os.path.join(out_dir, "senko.json")
            if a.tool == "senko-diarize":
                atomic_write_json(senko_extra, raw)
                receipt["senko_payload"] = os.path.relpath(senko_extra, REPO)
            atomic_write_json(norm_path, norm)
            receipt["normalized_output"] = os.path.relpath(norm_path, REPO)
            receipt["segments"] = len(norm.get("segments") or [])
        except Exception as exc:  # noqa: BLE001 - receipt must still land
            receipt["normalize_error"] = f"{type(exc).__name__}: {exc}"
    atomic_write_json(run_path, receipt)
    print(f"{status}: {a.tool} on {a.episode} in {elapsed}s -> {run_path}")
    return 0 if status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
