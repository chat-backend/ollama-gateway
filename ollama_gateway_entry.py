# ollama_gateway/ollama_gateway_entry.py
# ======================================================================
#  OLLAMA GATEWAY — Integrated Startup (for main.py)
#  Entry point that wires deployment, pre‑checks, and FastAPI app export
# ======================================================================

import os

from core.config.config import get_settings
from ollama_deployer.core.ollama_gateway_app import app as ollama_app
from ollama_deployer.deploy_main import (
    full_deploy,
    health_check,
    auto_drain,
)


# ======================================================================
#  ENV FLAG NORMALIZATION
# ======================================================================

def _env_flag(name: str, default: str = "0") -> bool:
    """
    Chuẩn hóa đọc biến môi trường kiểu boolean:
    - "1", "true", "yes" → True
    - còn lại → False
    """
    value = os.getenv(name, default).strip().lower()
    return value in ("1", "true", "yes")


# ======================================================================
#  STARTUP BANNER
# ======================================================================

def print_startup_banner() -> None:
    settings = get_settings()

    host = os.getenv("GATEWAY_HOST", "0.0.0.0")
    port = int(os.getenv("GATEWAY_PORT", 9200))
    app_env = os.getenv("APP_ENV", settings.app_env).lower()

    print("\n" + "=" * 70)
    print("🚀 OLLAMA GATEWAY — STARTING (INTEGRATED MODE)")
    print("=" * 70)

    print(f"🌐 Environment       : {app_env}")
    print(f"🌐 Listening         : http://{host}:{port}")
    print(f"🔗 Ollama Cluster    : {settings.ollama_url_online or '(not set)'}")

    print("\n--- AUTHENTICATION ---")
    print(f"🔑 Auth Header       : {settings.ai_gateway_auth_header}")
    print(f"🔑 API Keys Loaded   : {len(settings.ai_gateway_keys_list)}")

    print("\n--- OLLAMA GENERATION PARAMS ---")
    print(f"🔥 Temperature       : {settings.ollama_temperature}")
    print(f"🎯 Top P             : {settings.ollama_top_p}")
    print(f"🎯 Top K             : {settings.ollama_top_k}")
    print(f"🔮 Predict Tokens    : {settings.ollama_num_predict}")
    print(f"📦 Max Tokens        : {settings.ollama_max_tokens}")
    print(f"📡 Stream Mode       : {settings.ollama_stream}")
    print(f"🧠 System Prompt     : {settings.ollama_system_prompt}")
    print(f"🤖 Default Model     : {settings.default_model}")

    print("\n--- PERFORMANCE ---")
    print(f"⚡ High Performance  : {settings.hf_xet_high_performance}")
    print(f"🧩 Cache Enabled     : {settings.gateway_enable_cache}")
    print(f"⏱ Cache TTL         : {settings.gateway_cache_ttl}s")

    print("=" * 70 + "\n")


# ======================================================================
#  INTEGRATED STARTUP LOGIC
# ======================================================================

async def init_ollama_gateway() -> None:
    """
    Hàm khởi tạo tích hợp:
    - AUTO_DEPLOY → chạy full_deploy()
    - PRE_HEALTH_CHECK → chạy health_check()
    - PRE_AUTO_DRAIN → chạy auto_drain()
    - In banner cấu hình Gateway
    """
    settings = get_settings()
    app_env = os.getenv("APP_ENV", settings.app_env).lower()

    print(f"🧩 Init Ollama Gateway (env={app_env})")

    # -----------------------------
    # AUTO DEPLOY
    # -----------------------------
    if _env_flag("AUTO_DEPLOY", "0"):
        print("🔧 AUTO-DEPLOY ENABLED → Running full_deploy()...")
        try:
            full_deploy()
        except Exception as e:
            print(f"❌ AUTO-DEPLOY FAILED: {e}")
    else:
        print("⏭ AUTO-DEPLOY SKIPPED")

    # -----------------------------
    # PRE HEALTH CHECK
    # -----------------------------
    if _env_flag("PRE_HEALTH_CHECK", "1"):
        print("🩺 Running health_check() before starting Gateway...")
        try:
            health_check()
        except Exception as e:
            print(f"❌ HEALTH CHECK FAILED: {e}")
    else:
        print("⏭ PRE-HEALTH-CHECK SKIPPED")

    # -----------------------------
    # PRE AUTO DRAIN
    # -----------------------------
    if _env_flag("PRE_AUTO_DRAIN", "1"):
        print("⚙️ Running auto_drain() before starting Gateway...")
        try:
            auto_drain()
        except Exception as e:
            print(f"❌ AUTO-DRAIN FAILED: {e}")
    else:
        print("⏭ PRE-AUTO-DRAIN SKIPPED")

    # -----------------------------
    # PRINT BANNER
    # -----------------------------
    print_startup_banner()


# ======================================================================
#  EXPORT APP FOR main.py / uvicorn
# ======================================================================

ai_gateway_app = ollama_app
