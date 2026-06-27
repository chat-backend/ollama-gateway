# ======================================================================
#  OLLAMA GATEWAY — CORE API DIRECT (ONLINE ONLY — NO FALLBACK)
#  ollama_deployer/core/ai_gateway.py — Unified with Settings v9.3
# ======================================================================

import httpx
import re
from typing import List, Optional

from core.config.config import get_settings

settings = get_settings()

# ======================================================================
#  URL RESOLVER (ONLINE ONLY)
# ======================================================================

# Dùng đúng field trong Settings v9.3
OLLAMA_URL: Optional[str] = settings.ollama_url_online

if not OLLAMA_URL:
    raise RuntimeError("❌ Missing ollama_url_online in configuration (.env: OLLAMA_URL_ONLINE).")

# ======================================================================
#  CONFIG (SYNC WITH unified config.py v9.3)
# ======================================================================

DEFAULT_MODEL: str = settings.default_model
REQUEST_TIMEOUT: int = settings.ollama_request_timeout
MAX_RETRIES: int = settings.ollama_max_retries

# ENV: AI_GATEWAY_KEYS (string) → Settings.ai_gateway_keys_list (list)
API_KEYS: List[str] = settings.ai_gateway_keys_list
API_KEY_HEADER: str = settings.ai_gateway_auth_header

# ======================================================================
#  HELPERS
# ======================================================================

def _base_headers() -> dict:
    """
    Dùng API key đầu tiên (nếu có) cho request từ Gateway → Ollama cluster.
    """
    if not API_KEYS:
        return {}
    return {API_KEY_HEADER: API_KEYS[0]}


def _get(url: str, timeout: int = 3) -> httpx.Response:
    return httpx.get(url, timeout=timeout, headers=_base_headers())


def _post(url: str, json: dict, timeout: Optional[int] = None) -> httpx.Response:
    return httpx.post(url, json=json, timeout=timeout, headers=_base_headers())


# ======================================================================
#  DETECTORS (USED BY ROUTER)
# ======================================================================

def detect_task(text: str) -> str:
    t = text.lower()
    if any(x in t for x in ["dịch", "translate", "dịch sang", "translate to"]):
        return "translate"
    if any(x in t for x in ["tóm tắt", "summary", "summarize", "rút gọn"]):
        return "summary"
    if any(x in t for x in ["viết bài", "content", "quảng cáo", "caption"]):
        return "content"
    if any(x in t for x in ["viết code", "debug", "refactor", "sql", "function"]):
        return "code"
    if any(x in t for x in ["viết thơ", "bài thơ", "làm thơ", "poem", "story", "creative", "kể chuyện", "truyện"]):
        return "creative"
    return "general"


def detect_code(text: str) -> bool:
    return any(k in text for k in [
        "def ", "class ", "import ", "console.log",
        "function ", "var ", "let ", "const ",
        "#include", "public static"
    ])


def detect_lang(text: str) -> str:
    t = text.lower()

    # Vietnamese unicode detection
    if re.search(r"[àáạảãâầấậẩẫăằắặẳẵđêềếệểễôồốộổỗơờớợởỡưừứựửữíìịỉĩòóọỏõùúụủũ]", t):
        return "vi"

    # Japanese
    if re.search(r"[\u3040-\u30ff]", text):
        return "jp"

    # Korean
    if re.search(r"[\uac00-\ud7af]", text):
        return "kr"

    # Chinese
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"

    # English fallback
    if re.search(r"[a-zA-Z]", text):
        return "en"

    return "unknown"


# ======================================================================
#  HEALTH CHECK
# ======================================================================

def ollama_alive() -> bool:
    try:
        r = _get(f"{OLLAMA_URL}/api/tags", timeout=2)
        return r.status_code == 200
    except Exception:
        return False


# ======================================================================
#  LIST MODELS
# ======================================================================

def ollama_list_models() -> List[str]:
    try:
        r = _get(f"{OLLAMA_URL}/api/tags", timeout=3)
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []


# ======================================================================
#  PULL MODEL
# ======================================================================

def ollama_pull_model(name: str) -> bool:
    try:
        r = _post(
            f"{OLLAMA_URL}/api/pull",
            json={"name": name},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
        print(f"💚 Ollama pulled model: {name}")
        return True
    except Exception as e:
        print("⚠️ Ollama pull model failed:", e)
        return False


# ======================================================================
#  CHAT COMPLETION
# ======================================================================

async def ollama_chat(
    prompt: str,
    max_tokens: int = 512,
    temperature: float = 0.7,
    model: Optional[str] = None,
) -> str:

    url = f"{OLLAMA_URL}/api/chat"
    model_name = model or DEFAULT_MODEL

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    last_error: Optional[Exception] = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                headers=_base_headers(),
            ) as client:
                r = await client.post(url, json=payload)
                r.raise_for_status()
                return r.json()["message"]["content"]

        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES:
                continue
            raise RuntimeError(f"Ollama chat failed after retries: {last_error}")


# ======================================================================
#  ROUTER (ALWAYS DEFAULT)
# ======================================================================

def route_model_internal(prompt: str) -> str:
    if not ollama_alive():
        raise RuntimeError("Ollama server không hoạt động — kiểm tra server ONLINE.")
    return DEFAULT_MODEL


# ======================================================================
#  LOAD MODEL
# ======================================================================

def load_model() -> bool:
    if not ollama_alive():
        return False

    models = ollama_list_models()
    if DEFAULT_MODEL in models:
        return True

    return ollama_pull_model(DEFAULT_MODEL)
