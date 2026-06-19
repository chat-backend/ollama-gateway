# ollama_deployer/config.py

from pathlib import Path
from dataclasses import dataclass

DOMAINS = ["api.aiallplatform.com"]
EMAIL = "openaimanage@gmail.com"

CONFIG_DIR = Path("/etc/ollama")
PROJECT_CONFIG_FILE = CONFIG_DIR / "project.conf"
API_KEY_FILE = CONFIG_DIR / "api_key"

BACKENDS_CONFIG = CONFIG_DIR / "backends.conf"
DRAIN_CONFIG = CONFIG_DIR / "backends.drain"
DEFAULT_BACKENDS = ["127.0.0.1:11434"]

UPSTREAM_FILE = Path("/etc/nginx/conf.d/ollama-upstream.conf")
LOG_FILE = Path("/var/log/ollama-deploy.log")

@dataclass
class ProjectConfig:
    config_version: str
    base_url: str
    api_base: str
    api_health: str
    api_tags: str
    api_generate: str
    api_pull: str
    api_key: str
    token_secret: str
