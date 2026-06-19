# ollama_deployer/auto_drain.py

#!/usr/bin/env python3
import subprocess
from pathlib import Path
from time import sleep

from ollama_deployer.config import BACKENDS_CONFIG, DRAIN_CONFIG
import ollama_deployer.backends as be


LOG_FILE = Path("/var/log/ollama-auto-drain.log")
STATE_DIR = Path("/var/lib/ollama-auto-drain")
SCALE_STATE_DIR = Path("/var/lib/ollama-auto-scale")

STATE_DIR.mkdir(parents=True, exist_ok=True)
SCALE_STATE_DIR.mkdir(parents=True, exist_ok=True)

# Thresholds
CPU_DRAIN_THRESHOLD = 85
CPU_UNDRAIN_THRESHOLD = 60

CPU_SCALE_OUT_THRESHOLD = 90
CPU_SCALE_IN_THRESHOLD = 30

# Max scale-out nodes
MAX_SCALE_OUT = 1


def log(msg: str):
    line = f"[DRAIN] {msg}"
    print(line)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a") as f:
        f.write(line + "\n")


def curl_metrics(url: str) -> str | None:
    try:
        out = subprocess.check_output(
            ["curl", "-fsS", "--max-time", "2", url],
            stderr=subprocess.DEVNULL,
        )
        return out.decode()
    except:
        return None


def parse_cpu(metrics: str) -> tuple[float, float]:
    idle = 0.0
    busy = 0.0
    for line in metrics.splitlines():
        if "node_cpu_seconds_total" not in line:
            continue
        if 'mode="idle"' in line:
            idle += float(line.split()[-1])
        elif 'mode="' in line:
            busy += float(line.split()[-1])
    return idle, busy


def main():
    backends = be.load_backends()
    drains = be.load_drain_list()

    if len(backends) == 1:
        log("Single-backend mode — skip auto-drain/scale")
        return

    for backend in backends:
        host, port = backend.split(":")
        metrics_url = f"http://{host}:9100/metrics"
        health_url = f"http://{backend}/api/health"

        # ============================================================
        # HEALTH CHECK
        # ============================================================
        try:
            subprocess.run(
                ["curl", "-fsS", "--max-time", "2", health_url],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except:
            log(f"{backend} unhealthy → draining")
            be.drain_backend(backend)
            continue

        # ============================================================
        # METRICS CHECK
        # ============================================================
        metrics = curl_metrics(metrics_url)
        if not metrics:
            log(f"Node Exporter unreachable for {backend} → draining")
            be.drain_backend(backend)
            continue

        idle, busy = parse_cpu(metrics)

        # ============================================================
        # CPU CALCULATION
        # ============================================================
        state_file = STATE_DIR / f"cpu_{host}.state"

        if not state_file.exists():
            state_file.write_text(f"{idle} {busy}")
            log(f"Init CPU state for {backend}")
            continue

        prev_idle, prev_busy = map(float, state_file.read_text().split())
        delta_idle = idle - prev_idle
        delta_busy = busy - prev_busy
        delta_total = delta_idle + delta_busy

        state_file.write_text(f"{idle} {busy}")

        if delta_total <= 0:
            continue

        cpu_percent = int((delta_busy / delta_total) * 100)
        log(f"{backend} CPU≈{cpu_percent}%")

        # ============================================================
        # AUTO-DRAIN
        # ============================================================
        if cpu_percent >= CPU_DRAIN_THRESHOLD:
            if backend not in drains:
                log(f"High load → draining {backend}")
                be.drain_backend(backend)

        elif cpu_percent <= CPU_UNDRAIN_THRESHOLD:
            if backend in drains:
                log(f"CPU normal → undraining {backend}")
                be.undrain_backend(backend)

        # ============================================================
        # AUTO-SCALE
        # ============================================================
        scale_file = SCALE_STATE_DIR / f"scale_{host}.state"
        count = int(scale_file.read_text().strip()) if scale_file.exists() else 0

        # SCALE OUT
        if cpu_percent >= CPU_SCALE_OUT_THRESHOLD:
            count += 1
            scale_file.write_text(str(count))

            if count >= 3:
                current = [b for b in backends if b.startswith("127.0.0.1:11435")]
                if len(current) < MAX_SCALE_OUT:
                    log("Scale-out triggered → adding backend 127.0.0.1:11435")
                    be.add_backend("127.0.0.1:11435")
                else:
                    log("Scale-out skipped (max reached)")
                scale_file.write_text("0")

        # SCALE IN
        elif cpu_percent <= CPU_SCALE_IN_THRESHOLD:
            count += 1
            scale_file.write_text(str(count))

            if count >= 3:
                if "127.0.0.1:11435" in backends:
                    log("Scale-in triggered → removing backend 127.0.0.1:11435")
                    be.remove_backend("127.0.0.1:11435")
                scale_file.write_text("0")

        else:
            scale_file.write_text("0")


if __name__ == "__main__":
    main()
