# ollama_deployer/rolling_restart.py

#!/usr/bin/env python3
import subprocess
from time import sleep, time

from ollama_deployer.backends import (
    load_backends,
    drain_backend,
    undrain_backend,
)
from ollama_deployer.health_cluster import main as health_check_once


# ============================================================
#  UTILS
# ============================================================
def log(msg: str):
    print(f"[ROLLING] {msg}")


def curl_health(backend: str, timeout: int = 5) -> bool:
    """Check health of a backend via /api/health."""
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


def restart_local_backend():
    """Restart local Ollama service."""
    subprocess.run(["systemctl", "restart", "ollama"], check=False)


# ============================================================
#  ROLLING RESTART
# ============================================================
def rolling_restart(timeout_per_node: int = 60):
    """
    Rolling restart toàn bộ backend:
    1) drain node
    2) restart node
    3) chờ node healthy
    4) undrain node
    5) sync upstream
    """
    backends = load_backends()
    log(f"Starting rolling restart for: {', '.join(backends)}")

    for backend in backends:
        host, port = backend.split(":")

        log(f"--- Restarting backend: {backend} ---")

        # ============================================================
        # 1) Drain backend
        # ============================================================
        drain_backend(backend)
        health_check_once()  # sync upstream
        sleep(2)

        # ============================================================
        # 2) Restart backend
        # ============================================================
        if host in ("127.0.0.1", "localhost"):
            log(f"Restarting local Ollama for {backend}")
            restart_local_backend()
        else:
            log(f"Remote backend {backend} — restart manually via SSH")
            # (Optional) SSH restart logic có thể thêm sau

        # ============================================================
        # 3) Wait for backend to become healthy
        # ============================================================
        log(f"Waiting for backend {backend} to recover...")

        start = time()
        healthy = False

        while time() - start < timeout_per_node:
            if curl_health(backend):
                healthy = True
                break
            sleep(3)

        if not healthy:
            log(f"❌ Backend {backend} did NOT recover — keeping it drained.")
            continue

        log(f"✅ Backend {backend} healthy again.")

        # ============================================================
        # 4) Undrain backend
        # ============================================================
        undrain_backend(backend)
        sleep(1)

        # ============================================================
        # 5) Sync upstream
        # ============================================================
        health_check_once()

        log(f"--- Backend {backend} restarted successfully ---")

    log("🎉 Rolling restart completed.")
