# ollama_gateway/ollama_deployer/deploy_main.py

#!/usr/bin/env python3
"""
Ollama PRO+ Cluster Deployer (Python V15 core)
Unified CLI + deploy logic (no circular imports).

Chức năng:
- Khởi tạo project config (API endpoints, API key, token secret)
- Triển khai full stack: Ollama, Nginx, Certbot, Firewall, Monitoring, Backup
- Quản lý backend: add/remove/drain/undrain
- Chạy health-check, auto-drain, rolling-restart, auto-update
"""

import argparse
import os
import subprocess
from secrets import token_hex

from ollama_deployer.settings import (
    DOMAINS,
    CONFIG_DIR,
    PROJECT_CONFIG_FILE,
    API_KEY_FILE,
    ProjectConfig,
)

import ollama_deployer.backends as be
import ollama_deployer.nginx as ngx

from ollama_deployer.auto_update import auto_update_mode
from ollama_deployer.rolling_restart import rolling_restart
from ollama_deployer.monitoring import setup_monitoring
from ollama_deployer.firewall import setup_firewall
from ollama_deployer.backup import setup_backup

from ollama_deployer.system_services import (
    install_ollama,
    configure_ollama_service,
    install_nginx,
    install_certbot,
    issue_ssl_for_domain,
)

from ollama_deployer.health_cluster import main as health_check
from ollama_deployer.auto_drain import main as auto_drain


# ============================================================
#  UTILS
# ============================================================
def is_linux() -> bool:
    return os.name == "posix"


def require_root() -> None:
    """
    Root check:
    - Linux: enforce root
    - Windows: skip (dev / pytest / non‑system deploy)
    """
    if hasattr(os, "geteuid"):
        if os.geteuid() != 0:
            raise SystemExit("Please run as root (sudo).")


def log(msg: str) -> None:
    print(msg)


def run(cmd: list[str], check: bool = True):
    log(f"[RUN] {' '.join(cmd)}")
    return subprocess.run(cmd, check=check)


# ============================================================
#  PROJECT CONFIG
# ============================================================
def init_project_config() -> ProjectConfig:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    base_url = f"https://{DOMAINS[0]}"
    api_base = f"{base_url}/ollama"

    api_health = f"{api_base}/api/health"
    api_tags = f"{api_base}/api/tags"
    api_generate = f"{api_base}/api/generate"
    api_pull = f"{api_base}/api/pull"

    if not PROJECT_CONFIG_FILE.exists():
        log("[INFO] Creating new project config (v0.7)...")

        api_key = token_hex(64)
        token_secret = token_hex(64)

        PROJECT_CONFIG_FILE.write_text(
            "CONFIG_VERSION=0.7\n"
            f"BASE_URL={base_url}\n"
            f"API_BASE={api_base}\n"
            f"API_HEALTH={api_health}\n"
            f"API_TAGS={api_tags}\n"
            f"API_GENERATE={api_generate}\n"
            f"API_PULL={api_pull}\n"
            f"API_KEY={api_key}\n"
            f"TOKEN_SECRET={token_secret}\n"
        )
    else:
        log(f"[INFO] Using existing project config at {PROJECT_CONFIG_FILE}")

    data: dict[str, str] = {}
    for line in PROJECT_CONFIG_FILE.read_text().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()

    API_KEY_FILE.write_text(f"OLLAMA_API_KEY={data['API_KEY']}\n")

    cfg = ProjectConfig(
        config_version=data["CONFIG_VERSION"],
        base_url=data["BASE_URL"],
        api_base=data["API_BASE"],
        api_health=data["API_HEALTH"],
        api_tags=data["API_TAGS"],
        api_generate=data["API_GENERATE"],
        api_pull=data["API_PULL"],
        api_key=data["API_KEY"],
        token_secret=data["TOKEN_SECRET"],
    )

    log("[INFO] Project config loaded:")
    for k, v in data.items():
        log(f"  {k} = {v}")

    return cfg


# ============================================================
#  DNS CHECK
# ============================================================
def check_dns() -> None:
    """
    Kiểm tra DNS cho tất cả DOMAINS.
    Chỉ chạy trên Linux (getent).
    """
    if not is_linux():
        log("[WARN] Non-Linux system — skipping DNS check (getent not available).")
        return

    log("[INFO] Checking DNS...")
    for domain in DOMAINS:
        result = subprocess.run(["getent", "hosts", domain], capture_output=True)
        if result.returncode != 0:
            raise SystemExit(f"[ERROR] DNS for {domain} not resolved.")
        log(f"[OK] DNS OK for {domain}")


# ============================================================
#  SYSTEM UPDATE
# ============================================================
def update_system() -> None:
    """
    Update hệ thống (apt) — chỉ trên Linux có apt.
    """
    if not is_linux():
        log("[WARN] Non-Linux system — skipping system update.")
        return

    log("[INFO] Updating system...")
    run(["apt", "update"])
    run(["apt", "upgrade", "-y"])


# ============================================================
#  FULL DEPLOY
# ============================================================
def full_deploy() -> None:
    require_root()
    log(f"[INFO] Starting PRO+ Ollama deployment for: {', '.join(DOMAINS)}")

    cfg = init_project_config()
    be.load_backends()

    check_dns()
    update_system()

    # services
    install_ollama()
    configure_ollama_service()
    install_certbot()
    install_nginx()

    ngx.generate_upstream_block()

    for domain in DOMAINS:
        issue_ssl_for_domain(domain)
        ngx.configure_nginx_site_for_domain(domain)

    ngx.reload_nginx()

    setup_monitoring()
    setup_backup()
    setup_firewall()

    log("[OK] Core deploy completed.")
    log("=== API ENDPOINTS ===")
    log(f"  BASE_URL     : {cfg.base_url}")
    log(f"  API_BASE     : {cfg.api_base}")
    log(f"  HEALTH_URL   : {cfg.api_health}")
    log(f"  TAGS_URL     : {cfg.api_tags}")
    log(f"  GENERATE_URL : {cfg.api_generate}")
    log(f"  PULL_URL     : {cfg.api_pull}")
    log(f"  API_KEY      : {cfg.api_key}")
    log(f"  TOKEN_SECRET : {cfg.token_secret}")


# ============================================================
#  UNIFIED CLI
# ============================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ollama PRO+ Cluster Deployer")

    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("deploy")
    sub.add_parser("update")
    sub.add_parser("health-check")
    sub.add_parser("auto-drain")
    sub.add_parser("rolling-restart")

    add_be = sub.add_parser("add-backend")
    add_be.add_argument("backend")

    rm_be = sub.add_parser("remove-backend")
    rm_be.add_argument("backend")

    dr_be = sub.add_parser("drain-backend")
    dr_be.add_argument("backend")

    undr_be = sub.add_parser("undrain-backend")
    undr_be.add_argument("backend")

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    cmd = args.cmd

    if cmd == "deploy":
        full_deploy()

    elif cmd == "update":
        require_root()
        auto_update_mode()

    elif cmd == "health-check":
        require_root()
        health_check()

    elif cmd == "auto-drain":
        require_root()
        auto_drain()

    elif cmd == "rolling-restart":
        require_root()
        rolling_restart()

    elif cmd == "add-backend":
        require_root()
        be.add_backend(args.backend)
        ngx.generate_upstream_block()
        ngx.reload_nginx()

    elif cmd == "remove-backend":
        require_root()
        be.remove_backend(args.backend)
        ngx.generate_upstream_block()
        ngx.reload_nginx()

    elif cmd == "drain-backend":
        require_root()
        be.drain_backend(args.backend)

    elif cmd == "undrain-backend":
        require_root()
        be.undrain_backend(args.backend)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

