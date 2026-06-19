# ======================================================================
#  OLLAMA GATEWAY — CORE API DIRECT (ONLINE ONLY — PRO+ CLUSTER MODE)
#  core/ai_gateway.py
# ======================================================================

import re
from typing import List, Optional
import httpx

from core.config import get_settings

settings = get_settings()

# ======================================================================
#  URL RESOLVER (ONLINE ONLY)
# ======================================================================

def get_ollama_url() -> str:
    if not settings.OLLAMA_URL_ONLINE:
        raise RuntimeError("❌ Missing OLLAMA_URL_ONLINE in settings.")
    return settings.OLLAMA_URL_ONLINE.rstrip("/")


OLLAMA_URL = get_ollama_url()
AUTO_OLLAMA_URL = OLLAMA_URL

# ======================================================================
#  CONFIG (SYNC WITH Settings)
# ======================================================================

DEFAULT_MODEL = settings.DEFAULT_MODEL
REQUEST_TIMEOUT = settings.OLLAMA_REQUEST_TIMEOUT
MAX_RETRIES = settings.OLLAMA_MAX_RETRIES

# API key để client gọi vào Gateway
GATEWAY_API_KEY_HEADER = settings.AI_GATEWAY_AUTH_HEADER
GATEWAY_API_KEYS = settings.AI_GATEWAY_KEYS
GATEWAY_API_KEY = GATEWAY_API_KEYS[0].strip() if GATEWAY_API_KEYS else ""

# API key để Gateway gọi vào Ollama PRO+ Cluster
OLLAMA_API_KEY = settings.OLLAMA_API_KEY

# ======================================================================
#  DETECTORS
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
        "def ", "class ", "import ", "console.log", "function ",
        "var ", "let ", "const ", "#include", "public static",
    ])


def detect_lang(text: str) -> str:
    t = text.lower()
    if any(c in t for c in "àáạảãâầấậẩẫăằắặẳẵđêềếệểễôồốộổỗơờớợởỡưừứựửữíìịỉĩòóọỏõùúụủũ"):
        return "vi"
    if any(w in t.split() for w in ["toi", "minh", "ban", "viet", "nam"]):
        return "vi"
    if re.search(r"[\u3040-\u30ff]", text):
        return "jp"
    if re.search(r"[\uac00-\ud7af]", text):
        return "kr"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[a-zA-Z]", text):
        return "en"
    return "unknown"

# ======================================================================
#  HTTP HELPERS (LEVEL 4: REUSE CLIENT + PRO+ AUTH)
# ======================================================================

def _base_headers() -> dict:
    """
    Header gửi tới Ollama PRO+ Cluster.
    Không dùng API key của Gateway.
    """
    headers = {}

    # API key để gọi vào Ollama PRO+ Cluster
    if OLLAMA_API_KEY:
        headers["x-api-key"] = OLLAMA_API_KEY

    return headers


def _get(url: str, timeout: int = 3) -> httpx.Response:
    return httpx.get(url, timeout=timeout, headers=_base_headers())


def _post(url: str, json: dict, timeout: Optional[int] = None) -> httpx.Response:
    return httpx.post(url, json=json, timeout=timeout, headers=_base_headers())


_async_client: Optional[httpx.AsyncClient] = None


async def _get_async_client() -> httpx.AsyncClient:
    global _async_client
    if _async_client is None:
        _async_client = httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT,
            headers=_base_headers(),
            limits=httpx.Limits(
                max_keepalive_connections=100,
                max_connections=200,
            ),
        )
    return _async_client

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
        r = _post(f"{OLLAMA_URL}/api/pull", json={"name": name}, timeout=None)
        r.raise_for_status()
        print(f"💚 Ollama pulled model: {name}")
        return True
    except Exception as e:
        print("⚠️ Ollama pull model failed:", e)
        return False

# ======================================================================
#  CHAT COMPLETION (LEVEL 4: REUSE CLIENT + PRO+ AUTH)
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
            client = await _get_async_client()
            r = await client.post(url, json=payload)
            r.raise_for_status()
            return r.json()["message"]["content"]
        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES:
                continue
            raise RuntimeError(f"Ollama chat failed after retries: {last_error}") from e

    raise RuntimeError(f"Ollama chat failed after retries: {last_error}")

# ======================================================================
#  ROUTER (ALWAYS DEFAULT — ONLINE ONLY)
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
    return True if DEFAULT_MODEL in models else ollama_pull_model(DEFAULT_MODEL)
