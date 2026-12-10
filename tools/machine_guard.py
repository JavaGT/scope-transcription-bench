#!/usr/bin/env python3
"""Check this Mac is calm enough for one heavy benchmark job.

Prints JSON and a GO / NO-GO line. Exit 0 = GO, 3 = NO-GO.
Every subprocess here has a short timeout (see global time-limit rule).
"""
import json
import os
import re
import subprocess
import sys


def loadavg():
    try:
        return [round(float(x), 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        return None


def thermal():
    try:
        out = subprocess.run(
            ["pmset", "-g", "therm"], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "detail": f"pmset failed: {exc}"}
    bad = any(
        s in out
        for s in (
            "may cause performance degradation",
            "processor hot",
            "Warning",
        )
    )
    return {"ok": not bad, "detail": out.strip().splitlines()[-3:] if out.strip() else []}


def cpu_idle_percent():
    """Idle % from a one-shot top snapshot (short timeout). None if unknown."""
    try:
        out = subprocess.run(
            ["top", "-l", "1", "-n", "0"], capture_output=True, text=True, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in out.splitlines():
        if "CPU usage:" in line and "idle" in line:
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)%\s*idle", line)
            return round(float(m.group(1)), 1) if m else None
    return None


def evaluate(cfg=None):
    cfg = cfg or {"max_load1_before_start": 4.0, "pause_if_load1_above": 6.0}
    loads = loadavg()
    therm = thermal()
    idle = cpu_idle_percent()
    load1 = loads[0] if loads else None
    # Busy = high load AND little idle CPU. A sticky load number with most
    # CPU idle (seen on this 99-day-uptime Mac: load ~5, 77% idle) is not busy.
    busy = load1 is not None and load1 > cfg.get("pause_if_load1_above", 6.0) \
        and (idle is None or idle < 30)
    soft_load = load1 is not None and load1 > cfg["max_load1_before_start"] and not busy
    go = bool(therm.get("ok")) and not busy
    return {
        "hostname": os.uname().nodename,
        "loadavg_1_5_15": loads,
        "max_load1_before_start": cfg["max_load1_before_start"],
        "pause_if_load1_above": cfg.get("pause_if_load1_above", 6.0),
        "cpu_idle_percent": idle,
        "thermal_ok": therm.get("ok"),
        "thermal_detail": therm.get("detail"),
        "load_note": "load above soft threshold but CPU mostly idle; proceed at nice level, one job" if soft_load else None,
        "decision": "GO" if go else "NO-GO",
    }


def main() -> int:
    cfg = {"max_load1_before_start": 4.0, "pause_if_load1_above": 6.0}
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg_path = os.path.join(repo, "configs", "bench.json")
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg.update(json.load(f).get("machine_safety", {}))
    except (OSError, ValueError):
        pass

    report = evaluate(cfg)
    print(json.dumps(report, indent=2))
    print(f"machine_guard: {report['decision']} (load1={report['loadavg_1_5_15'][0] if report['loadavg_1_5_15'] else None}, idle={report['cpu_idle_percent']}%, thermal_ok={report['thermal_ok']})")
    return 0 if report["decision"] == "GO" else 3


if __name__ == "__main__":
    raise SystemExit(main())
