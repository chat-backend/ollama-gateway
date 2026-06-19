# ollama_deployer/firewall.py

#!/usr/bin/env python3
import os
import subprocess
import shutil


def log(msg: str):
    print(f"[FIREWALL] {msg}")


def run(cmd: list[str], check=True):
    log(f"RUN: {' '.join(cmd)}")
    return subprocess.run(cmd, check=check)


def require_root():
    # Windows does not have geteuid()
    if hasattr(os, "geteuid"):
        if os.geteuid() != 0:
            raise SystemExit("Please run as root (sudo).")
    else:
        # On Windows: skip root check
        return


def ufw_exists() -> bool:
    return shutil.which("ufw") is not None


def ufw_is_enabled() -> bool:
    """Check if UFW is active."""
    result = subprocess.run(
        ["ufw", "status"],
        capture_output=True,
        text=True
    )
    return "Status: active" in result.stdout


def allow_port(port: str):
    """Add UFW rule only if not already present."""
    result = subprocess.run(
        ["ufw", "status"],
        capture_output=True,
        text=True
    )

    # Avoid substring match (e.g., 22 matching 2222)
    lines = result.stdout.splitlines()
    for line in lines:
        if line.strip().startswith(port + " "):
            log(f"Port {port} already allowed.")
            return

    run(["ufw", "allow", port])


def setup_firewall():
    """
    Setup firewall rules:
    - Safe for multiple runs
    - Does not break SSH
    - Adds rules for 22, 80, 443, 9100
    """
    require_root()

    log("Configuring UFW firewall...")

    # ============================================================
    # 1) Install UFW if missing
    # ============================================================
    if not ufw_exists():
        log("UFW not installed — installing...")
        run(["apt", "install", "ufw", "-y"])
    else:
        log("UFW already installed.")

    # ============================================================
    # 2) Allow essential ports
    # ============================================================
    allow_port("22")     # SSH
    allow_port("80")     # HTTP
    allow_port("443")    # HTTPS
    allow_port("9100")   # Node Exporter

    # ============================================================
    # 3) Enable UFW if not active
    # ============================================================
    if not ufw_is_enabled():
        log("Enabling UFW...")
        run(["ufw", "--force", "enable"])
    else:
        log("UFW already active.")

    log("Firewall configured successfully.")
