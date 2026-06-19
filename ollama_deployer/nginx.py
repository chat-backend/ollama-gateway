# ollama_deployer/nginx.py

import subprocess
from pathlib import Path
from typing import List

from ollama_deployer.config import (
    UPSTREAM_FILE,
    PROJECT_CONFIG_FILE,
    DOMAINS,
)
from ollama_deployer.backends import load_backends


# ============================================================
#  UTILS
# ============================================================
def log(msg: str):
    print(f"[NGINX] {msg}")


def run(cmd: list[str]):
    log(f"RUN: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)


def atomic_write(path: Path, content: str):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content)
    tmp.replace(path)


# ============================================================
#  LOAD PROJECT CONFIG
# ============================================================
def load_project_config() -> dict:
    if not PROJECT_CONFIG_FILE.exists():
        raise RuntimeError(f"Project config not found: {PROJECT_CONFIG_FILE}")

    data = {}
    for line in PROJECT_CONFIG_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()

    return data


# ============================================================
#  GENERATE UPSTREAM BLOCK
# ============================================================
def generate_upstream_block() -> None:
    backends = load_backends()

    lines = [
        "upstream ollama_cluster {",
        "    least_conn;",
    ]

    for be in backends:
        lines.append(f"    server {be} max_fails=3 fail_timeout=30s;")

    lines.append("}")

    atomic_write(UPSTREAM_FILE, "\n".join(lines) + "\n")

    log(f"Updated upstream with backends: {', '.join(backends)}")


# ============================================================
#  CONFIGURE NGINX SITE
# ============================================================
def configure_nginx_site_for_domain(domain: str) -> None:
    cfg = load_project_config()
    api_key = cfg.get("API_KEY", "")

    site_file = Path(f"/etc/nginx/sites-available/ollama-{domain}")

    content = f"""
server {{
    listen 80;
    server_name {domain};
    return 301 https://$host$request_uri;
}}

server {{
    listen 443 ssl http2;
    server_name {domain};

    ssl_certificate /etc/letsencrypt/live/{domain}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{domain}/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    client_max_body_size 100M;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;

    # CORS
    add_header Access-Control-Allow-Origin * always;
    add_header Access-Control-Allow-Methods "GET, POST, OPTIONS" always;
    add_header Access-Control-Allow-Headers "Authorization, Content-Type, x-api-key" always;

    if ($request_method = OPTIONS) {{
        return 204;
    }}

    # Default block
    location / {{
        return 404;
    }}

    # OLLAMA API
    location /ollama/ {{

        # API KEY CHECK
        if ($http_x_api_key = "") {{
            return 401;
        }}

        if ($http_x_api_key != "{api_key}") {{
            return 403;
        }}

        proxy_pass http://ollama_cluster/;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 3600;
        proxy_send_timeout 3600;
        proxy_buffering off;
        proxy_request_buffering off;
    }}
}}
"""

    atomic_write(site_file, content)

    enabled = Path(f"/etc/nginx/sites-enabled/ollama-{domain}")
    enabled.parent.mkdir(parents=True, exist_ok=True)

    if enabled.exists() or enabled.is_symlink():
        enabled.unlink()

    enabled.symlink_to(site_file)

    log(f"Nginx site configured for {domain}")


# ============================================================
#  RELOAD NGINX
# ============================================================
def reload_nginx() -> None:
    log("Testing nginx config...")
    subprocess.run(["nginx", "-t"], check=True)

    log("Reloading nginx...")
    subprocess.run(["nginx", "-s", "reload"], check=True)


# ============================================================
#  ISSUE SSL
# ============================================================
def issue_ssl_for_domain(domain: str) -> None:
    log(f"Requesting SSL for {domain}")

    live_dir = Path(f"/etc/letsencrypt/live/{domain}")
    if live_dir.exists():
        log(f"SSL for {domain} already exists, skipping.")
        return

    # Stop nginx if running
    subprocess.run(["systemctl", "stop", "nginx"], check=False)

    run([
        "certbot", "certonly", "--standalone",
        "-d", domain,
        "--non-interactive",
        "--agree-tos",
        "-m", "openaimanage@gmail.com",
    ])

    log(f"SSL obtained for {domain}")
