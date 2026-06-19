# tools/auto_fix_env.py
import os
import re
import shutil
from dotenv import load_dotenv

load_dotenv(override=True)

# ============================================================
#  DANH SÁCH BIẾN CHUẨN + GIÁ TRỊ MẶC ĐỊNH
# ============================================================

REQUIRED_ENV = {
    "OLLAMA_URL_ONLINE": None,   # bắt buộc
    "OLLAMA_REQUEST_TIMEOUT": "120",
    "OLLAMA_MAX_RETRIES": "2",

    "AI_GATEWAY_KEYS": None,     # bắt buộc
    "AI_GATEWAY_AUTH_HEADER": "x-api-key",

    "OLLAMA_API_KEY": None,      # bắt buộc
    "TOKEN_SECRET": None,        # bắt buộc

    "DEFAULT_MODEL": "llama3.1:latest",

    "OLLAMA_TEMPERATURE": "0.7",
    "OLLAMA_TOP_P": "1.0",
    "OLLAMA_TOP_K": "40",
    "OLLAMA_NUM_PREDICT": "12000",
    "OLLAMA_STREAM": "1",

    "OLLAMA_MAX_TOKENS": "2048",
    "OLLAMA_PRESENCE_PENALTY": "0.2",
    "OLLAMA_FREQUENCY_PENALTY": "0.2",
    "OLLAMA_SYSTEM_PROMPT": "You are a helpful AI assistant.",

    "HF_XET_HIGH_PERFORMANCE": "1",
    "GATEWAY_ENABLE_CACHE": "0",
}

ENV_PATH = ".env"
BACKUP_PATH = ".env.backup"


# ============================================================
#  ĐỌC .env
# ============================================================

def read_env():
    env = {}
    if not os.path.exists(ENV_PATH):
        return env

    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = re.match(r"([A-Z0-9_]+)=(.*)", line)
            if match:
                key, value = match.groups()
                env[key] = value
    return env


# ============================================================
#  VALIDATE + AUTO-FIX GIÁ TRỊ
# ============================================================

def validate_and_fix(env):
    fixed = env.copy()

    # 1. Biến bắt buộc không được rỗng
    mandatory = ["OLLAMA_URL_ONLINE", "AI_GATEWAY_KEYS", "OLLAMA_API_KEY", "TOKEN_SECRET"]
    for key in mandatory:
        if not fixed.get(key):
            raise ValueError(f"❌ Biến bắt buộc '{key}' đang rỗng — cần sửa trong .env")

    # 2. Chuẩn hóa boolean
    for key in ["OLLAMA_STREAM", "HF_XET_HIGH_PERFORMANCE", "GATEWAY_ENABLE_CACHE"]:
        if key in fixed:
            fixed[key] = "1" if fixed[key].lower() in ["1", "true", "yes"] else "0"

    # 3. Chuẩn hóa list
    if "AI_GATEWAY_KEYS" in fixed:
        fixed["AI_GATEWAY_KEYS"] = ",".join(
            [x.strip() for x in fixed["AI_GATEWAY_KEYS"].split(",") if x.strip()]
        )

    # 4. Validate numeric fields
    numeric_fields = {
        "OLLAMA_TEMPERATURE": (0.0, 2.0),
        "OLLAMA_TOP_P": (0.0, 1.0),
        "OLLAMA_TOP_K": (1, None),
        "OLLAMA_NUM_PREDICT": (1, None),
        "OLLAMA_MAX_TOKENS": (1, None),
        "OLLAMA_PRESENCE_PENALTY": (0.0, 2.0),
        "OLLAMA_FREQUENCY_PENALTY": (0.0, 2.0),
    }

    for key, (min_val, max_val) in numeric_fields.items():
        if key in fixed:
            try:
                val = float(fixed[key])
                if min_val is not None and val < min_val:
                    fixed[key] = str(min_val)
                if max_val is not None and val > max_val:
                    fixed[key] = str(max_val)
            except ValueError:
                fixed[key] = str(min_val)

    return fixed


# ============================================================
#  GHI LẠI .env
# ============================================================

def write_env(env_dict):
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        for key, default in REQUIRED_ENV.items():
            value = env_dict.get(key, default if default is not None else "")
            f.write(f"{key}={value}\n")


# ============================================================
#  AUTO-FIX CHÍNH
# ============================================================

def auto_fix_env():
    if os.path.exists(ENV_PATH):
        shutil.copyfile(ENV_PATH, BACKUP_PATH)

    env = read_env()

    # Thêm biến thiếu
    for key, default in REQUIRED_ENV.items():
        if key not in env:
            env[key] = default if default is not None else ""

    # Validate + auto-fix
    env = validate_and_fix(env)

    # Ghi lại file
    write_env(env)

    return env
