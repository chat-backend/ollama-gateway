# core/config.py
import os
from functools import lru_cache
from dotenv import load_dotenv

# Load .env trước khi đọc biến
load_dotenv(override=True)

class Settings:
    # ============================================================
    #  OLLAMA PRO+ CLUSTER CONFIG
    # ============================================================
    OLLAMA_URL_ONLINE: str = os.getenv("OLLAMA_URL_ONLINE", "")
    OLLAMA_REQUEST_TIMEOUT: int = int(os.getenv("OLLAMA_REQUEST_TIMEOUT", 120))
    OLLAMA_MAX_RETRIES: int = int(os.getenv("OLLAMA_MAX_RETRIES", 2))

    # ============================================================
    #  API KEY — PRO+
    # ============================================================
    AI_GATEWAY_KEYS: list[str] = os.getenv("AI_GATEWAY_KEYS", "").split(",")
    AI_GATEWAY_AUTH_HEADER: str = os.getenv("AI_GATEWAY_AUTH_HEADER", "x-api-key")

    OLLAMA_API_KEY: str = os.getenv("OLLAMA_API_KEY", "")
    TOKEN_SECRET: str = os.getenv("TOKEN_SECRET", "")

    # ============================================================
    #  DEFAULT MODEL
    # ============================================================
    DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "llama3.1:latest")

    # ============================================================
    #  OLLAMA GENERATION PARAMS
    # ============================================================
    OLLAMA_TEMPERATURE: float = float(os.getenv("OLLAMA_TEMPERATURE", 0.7))
    OLLAMA_TOP_P: float = float(os.getenv("OLLAMA_TOP_P", 1.0))
    OLLAMA_TOP_K: int = int(os.getenv("OLLAMA_TOP_K", 40))
    OLLAMA_NUM_PREDICT: int = int(os.getenv("OLLAMA_NUM_PREDICT", 12000))
    OLLAMA_STREAM: bool = os.getenv("OLLAMA_STREAM", "1") == "1"

    OLLAMA_MAX_TOKENS: int = int(os.getenv("OLLAMA_MAX_TOKENS", 2048))
    OLLAMA_PRESENCE_PENALTY: float = float(os.getenv("OLLAMA_PRESENCE_PENALTY", 0.2))
    OLLAMA_FREQUENCY_PENALTY: float = float(os.getenv("OLLAMA_FREQUENCY_PENALTY", 0.2))
    OLLAMA_SYSTEM_PROMPT: str = os.getenv("OLLAMA_SYSTEM_PROMPT", "")

    # ============================================================
    #  PERFORMANCE
    # ============================================================
    HF_XET_HIGH_PERFORMANCE: bool = os.getenv("HF_XET_HIGH_PERFORMANCE", "1") == "1"
    GATEWAY_ENABLE_CACHE: bool = os.getenv("GATEWAY_ENABLE_CACHE", "0") == "1"


@lru_cache()
def get_settings():
    return Settings()

