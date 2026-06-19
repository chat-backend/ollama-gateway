# ollama-deployer/auto_update.py
#!/usr/bin/env python3
"""
Auto-update module for Ollama PRO+ Cluster
Handles system updates, Ollama updates, Nginx reload, Node Exporter, Fail2ban.
"""

import os
import shutil
import subprocess
from pathlib import Path
from time import sleep


# ============================================================
#  UTILS
# ============================================================
def log(msg: str):
    print(f"[AUTO-UPDATE] {msg}")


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


def check_internet():
    """Ping Google để kiểm tra internet trước khi update."""
    result = subprocess.run(
        ["ping", "-c", "1", "8.8.8.8"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        log("❌ No internet connection — aborting update.")
        raise SystemExit(1)


# ============================================================
#  SYSTEM UPDATE
# ============================================================
def update_system():
    log("Updating system packages...")

    # Fix apt lock nếu có
    run(["rm", "-f", "/var/lib/dpkg/lock-frontend"], check=False)
    run(["rm", "-f", "/var/lib/dpkg/lock"], check=False)

    run(["apt", "update", "-y"])
    run(["apt", "upgrade", "-y"])
    run(["apt", "autoremove", "-y"])


# ============================================================
#  UPDATE OLLAMA
# ============================================================
def update_ollama():
    if shutil.which("ollama"):
        log("Updating Ollama (if new version available)...")
        run(["bash", "-c", "curl -fsSL https://ollama.com/install.sh | sh"])
        sleep(2)
        run(["systemctl", "restart", "ollama"], check=False)
        log("Ollama restarted.")
    else:
        log("Ollama not installed — skipping.")


# ============================================================
#  UPDATE NGINX
# ============================================================
def update_nginx():
    if shutil.which("nginx"):
        log("Reloading Nginx...")
        if run(["nginx", "-t"], check=False).returncode == 0:
            run(["nginx", "-s", "reload"], check=False)
            log("Nginx reloaded.")
        else:
            log("❌ Nginx config invalid — NOT reloading.")
    else:
        log("Nginx not installed — skipping.")


# ============================================================
#  UPDATE NODE EXPORTER
# ============================================================
def update_node_exporter():
    if shutil.which("node_exporter"):
        log("Restarting Node Exporter...")
        run(["systemctl", "restart", "node_exporter"], check=False)
    else:
        log("Node Exporter not installed — skipping.")


# ============================================================
#  UPDATE FAIL2BAN
# ============================================================
def update_fail2ban():
    if shutil.which("fail2ban-client"):
        log("Reloading Fail2ban...")
        run(["systemctl", "reload", "fail2ban"], check=False)
        run(["systemctl", "restart", "fail2ban"], check=False)
    else:
        log("Fail2ban not installed — skipping.")


# ============================================================
#  AUTO UPDATE MODE (FULL)
# ============================================================
def auto_update_mode():
    require_root()
    check_internet()

    log("🚀 Starting AUTO-UPDATE mode...")

    update_system()
    update_ollama()
    update_nginx()
    update_node_exporter()
    update_fail2ban()

    log("✅ AUTO-UPDATE completed successfully.")

