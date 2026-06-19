# ollama_deployer/health_cluster.py

#!/usr/bin/env python3
import subprocess
from pathlib import Path
from time import sleep, time

from ollama_deployer.config import BACKENDS_CONFIG, DRAIN_CONFIG, UPSTREAM_FILE
from ollama_deployer.backends import (
    load_backends,
    load_drain_list,
    drain_backend,
    undrain_backend,
)


HEAL_STATE_DIR = Path("/var/lib/ollama-auto-heal")
HEAL_STATE_DIR.mkdir(parents=True, exist_ok=True)

MAX_FAILS_BEFORE_HEAL = 3
LOG_FILE = Path("/var/log/ollama-cluster-health.log")


# ============================================================
#  UTILS
# ============================================================
def log(msg: str):
    line = f"[HEALTH] {msg}"
    print(line)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a") as f:
        f.write(line + "\n")


def atomic_write(path: Path, content: str):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content)
    tmp.replace(path)


def curl_health(backend: str, timeout: int = 3) -> bool:
    try:
        subprocess.run(
            [
                "curl", "-fsS",
                "--max-time", str(timeout),
                f"http://{backend}/api/health"
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False


# ============================================================
#  HEAL LOGIC
# ============================================================
def heal_backend(backend: str):
    host, port = backend.split(":")
    state_file = HEAL_STATE_DIR / f"heal_{host}_{port}.state"

    # Load fail count
    fail_count = 0
    if state_file.exists():
        try:
            fail_count = int(state_file.read_text().strip())
        except:
            fail_count = 0

    fail_count += 1
    state_file.write_text(str(fail_count))

    log(f"{backend} unhealthy (fail={fail_count})")

    if fail_count < MAX_FAILS_BEFORE_HEAL:
        log(f"Not healing yet (need {MAX_FAILS_BEFORE_HEAL})")
        return False

    log(f"Starting heal sequence for {backend}")

    # Drain backend
    drain_backend(backend)
    sleep(1)

    # Restart local node only
    if host in ("127.0.0.1", "localhost"):
        log(f"Restarting local Ollama for {backend}")
        subprocess.run(["systemctl", "restart", "ollama"], check=False)
        sleep(5)

        # Check health after restart
        if curl_health(backend):
            log(f"{backend} recovered after restart")
            undrain_backend(backend)
            state_file.write_text("0")
            return True

        log(f"{backend} still unhealthy after restart")
        return False

    log(f"{backend} is remote — manual heal required")
    return False


# ============================================================
#  UPDATE UPSTREAM
# ============================================================
def update_upstream(healthy: list[str]):
    if not healthy:
        log("WARNING: No healthy backends — keeping previous upstream")
        return

    log(f"Updating upstream: {healthy}")

    lines = ["upstream ollama_cluster {", "    least_conn;"]
    for be in healthy:
        lines.append(f"    server {be} max_fails=3 fail_timeout=30s;")
    lines.append("}")

    atomic_write(UPSTREAM_FILE, "\n".join(lines) + "\n")

    # Reload nginx
    if subprocess.run(["nginx", "-t"]).returncode == 0:
        subprocess.run(["nginx", "-s", "reload"], check=False)
        log("Nginx reloaded")
    else:
        log("ERROR: invalid nginx config")


# ============================================================
#  MAIN LOOP
# ============================================================
def main():
    backends = load_backends()
    drains = load_drain_list()

    healthy = []

    for backend in backends:
        if backend in drains:
            log(f"{backend} draining — skip")
            continue

        if curl_health(backend):
            log(f"{backend} healthy")
            # Reset fail counter
            host, port = backend.split(":")
            (HEAL_STATE_DIR / f"heal_{host}_{port}.state").write_text("0")
            healthy.append(backend)
        else:
            log(f"{backend} UNHEALTHY")
            heal_backend(backend)

    update_upstream(healthy)


if __name__ == "__main__":
    main()
