# tools/safe_env.py

SAFE_ENV_CHANGES = {
    # Các biến được phép thay đổi mà không fail test
    "DEFAULT_MODEL",
    "OLLAMA_TEMPERATURE",
    "OLLAMA_TOP_P",
    "OLLAMA_TOP_K",
    "OLLAMA_NUM_PREDICT",
    "OLLAMA_MAX_TOKENS",
    "OLLAMA_PRESENCE_PENALTY",
    "OLLAMA_FREQUENCY_PENALTY",
    "OLLAMA_SYSTEM_PROMPT",
    "GATEWAY_ENABLE_CACHE",
    "HF_XET_HIGH_PERFORMANCE",
}

# Các biến tuyệt đối không được thay đổi
PROTECTED_ENV = {
    "OLLAMA_URL_ONLINE",
    "AI_GATEWAY_KEYS",
    "AI_GATEWAY_AUTH_HEADER",
    "OLLAMA_API_KEY",
    "TOKEN_SECRET",
}
