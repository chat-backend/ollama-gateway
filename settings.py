# ollama_gateway/ollama_deployer/settings.py

from pathlib import Path
from dataclasses import dataclass, field
from typing import List


# ============================================================
#  DOMAIN & EMAIL CONFIG
# ============================================================

# Danh sách domain mà gateway sẽ quản lý
DOMAINS: List[str] = [
    "api.aiallplatform.com",
]

# Email dùng cho Certbot
EMAIL: str = "openaimanage@gmail.com"


# ============================================================
#  BASE DIRECTORIES
# ============================================================

# Thư mục chứa toàn bộ config của Ollama Gateway
CONFIG_DIR = Path("/etc/ollama")

# Đảm bảo thư mục tồn tại (không crash nếu import)
CONFIG_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
#  PROJECT CONFIG FILES
# ============================================================

PROJECT_CONFIG_FILE = CONFIG_DIR / "project.conf"
API_KEY_FILE = CONFIG_DIR / "api_key"

# File chứa danh sách backend
BACKENDS_CONFIG = CONFIG_DIR / "backends.conf"

# File chứa danh sách backend đang draining
DRAIN_CONFIG = CONFIG_DIR / "backends.drain"

# Backend mặc định nếu chưa có file backends.conf
DEFAULT_BACKENDS = ["127.0.0.1:11434"]


# ============================================================
#  NGINX CONFIG PATHS
# ============================================================

# File upstream cho Nginx
UPSTREAM_FILE = Path("/etc/nginx/conf.d/ollama-upstream.conf")

# Log file cho toàn bộ hệ thống deploy
LOG_FILE = Path("/var/log/ollama-deploy.log")


# ============================================================
#  PROJECT CONFIG STRUCTURE
# ============================================================

@dataclass
class ProjectConfig:
    """
    Cấu trúc chuẩn cho project.conf
    Dùng để load config một cách typed & an toàn.
    """

    config_version: str = "1.0"
    base_url: str = "https://api.aiallplatform.com"

    # API endpoints
    api_base: str = "/ollama/api"
    api_health: str = "/ollama/api/health"
    api_tags: str = "/ollama/api/tags"
    api_generate: str = "/ollama/api/generate"
    api_pull: str = "/ollama/api/pull"

    # Security
    api_key: str = ""
    token_secret: str = ""

    @staticmethod
    def from_dict(data: dict) -> "ProjectConfig":
        """
        Tạo ProjectConfig từ dict đọc từ project.conf.
        Nếu thiếu key → dùng default.
        """
        return ProjectConfig(
            config_version=data.get("CONFIG_VERSION", "1.0"),
            base_url=data.get("BASE_URL", "https://api.aiallplatform.com"),
            api_base=data.get("API_BASE", "/ollama/api"),
            api_health=data.get("API_HEALTH", "/ollama/api/health"),
            api_tags=data.get("API_TAGS", "/ollama/api/tags"),
            api_generate=data.get("API_GENERATE", "/ollama/api/generate"),
            api_pull=data.get("API_PULL", "/ollama/api/pull"),
            api_key=data.get("API_KEY", ""),
            token_secret=data.get("TOKEN_SECRET", ""),
        )
