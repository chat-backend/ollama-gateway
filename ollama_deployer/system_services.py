# ollama_deployer/system_services.py

#!/usr/bin/env python3
import os
import shutil
import subprocess
from pathlib import Path

from ollama_deployer.config import EMAIL


# ============================================================
#  UTILS
# ============================================================
def log(msg: str):
    print(f"[SERVICE] {msg}")


def run(cmd: list[str], check=True):
    log(f"RUN: {' '.join(cmd)}")
    return subprocess.run(cmd, check=check)


def require_root():
    """
    Cross‑platform safe root check:
    - Linux: enforce root
    - Windows: skip (pytest / dev mode)
    """
    if hasattr(os, "geteuid"):
        if os.geteuid() != 0:
            raise SystemExit("Please run as root (sudo).")
    else:
        # Windows → skip root check
        return


def atomic_write(path: Path, content: str):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content)
    tmp.replace(path)


# ============================================================
#  INSTALL OLLAMA
# ============================================================
def install_ollama():
    """Install Ollama if not installed."""
    if shutil.which("ollama"):
        log("Ollama already installed — skipping.")
        return

    log("Installing Ollama...")
    run(["bash", "-c", "curl -fsSL https://ollama.com/install.sh | sh"])
    log("Ollama installed.")


# ============================================================
#  CONFIGURE OLLAMA SERVICE
# ============================================================
def configure_ollama_service():
    """Create and enable systemd service for Ollama."""
    require_root()

    service_file = Path("/etc/systemd/system/ollama.service")

    content = """[Unit]
Description=Ollama Server
After=network.target

[Service]
ExecStart=/usr/local/bin/ollama serve
Restart=always
RestartSec=3
User=root
LimitNOFILE=65535

# Default generation params
Environment=OLLAMA_NUM_THREADS=4
Environment=OLLAMA_TEMPERATURE=0.7
Environment=OLLAMA_TOP_P=1.0
Environment=OLLAMA_TOP_K=40
Environment=OLLAMA_NUM_PREDICT=12000
Environment=OLLAMA_STREAM=1
Environment=OLLAMA_HOST=0.0.0.0

[Install]
WantedBy=multi-user.target
"""

    atomic_write(service_file, content)

    run(["systemctl", "daemon-reload"])
    run(["systemctl", "enable", "ollama"])
    run(["systemctl", "restart", "ollama"])

    log("Ollama service configured and running.")


# ============================================================
#  INSTALL NGINX
# ============================================================
def install_nginx():
    if shutil.which("nginx"):
        log("Nginx already installed — skipping.")
        return

    log("Installing Nginx...")
    run(["apt", "install", "nginx", "-y"])
    log("Nginx installed.")


# ============================================================
#  INSTALL CERTBOT
# ============================================================
def install_certbot():
    if shutil.which("certbot"):
        log("Certbot already installed — skipping.")
        return

    log("Installing Certbot...")
    run(["apt", "install", "certbot", "-y"])
    log("Certbot installed.")


# ============================================================
#  ISSUE SSL
# ============================================================
def issue_ssl_for_domain(domain: str):
    """Issue SSL certificate using certbot standalone."""
    require_root()

    log(f"Requesting SSL for {domain}...")

    live_dir = Path(f"/etc/letsencrypt/live/{domain}")
    if live_dir.exists():
        log(f"SSL for {domain} already exists — skipping.")
        return

    # Stop nginx if running
    subprocess.run(["systemctl", "stop", "nginx"], check=False)

    run([
        "certbot", "certonly", "--standalone",
        "-d", domain,
        "--non-interactive",
        "--agree-tos",
        "--no-eff-email",
        "-m", EMAIL,
    ])

    log(f"SSL obtained for {domain}.")


# ============================================================
#  INSTALL FAIL2BAN
# ============================================================
def install_fail2ban():
    """Install and configure Fail2ban for Nginx."""
    require_root()

    log("Installing Fail2ban...")

    run(["apt", "install", "fail2ban", "-y"])

    jail = Path("/etc/fail2ban/jail.d/nginx-ollama.conf")
    jail_content = """[nginx-ollama]
enabled = true
port = http,https
filter = nginx-ollama
logpath = /var/log/nginx/access.log
maxretry = 20
bantime = 3600
"""
    atomic_write(jail, jail_content)

    flt = Path("/etc/fail2ban/filter.d/nginx-ollama.conf")
    flt_content = """[Definition]
failregex = ^<HOST> -.*"(GET|POST).*"
"""
    atomic_write(flt, flt_content)

    run(["systemctl", "restart", "fail2ban"])

    log("Fail2ban configured for Nginx.")

