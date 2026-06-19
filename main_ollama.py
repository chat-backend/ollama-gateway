#!/usr/bin/env python3
#!/usr/bin/env python3
# ======================================================================
#  OLLAMA GATEWAY — MAIN ENTRY (Uvicorn-Compatible)
#  main_ollama.py
# ======================================================================

import os
import uvicorn
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR))

# ============================================================
#  LOAD GATEWAY SETTINGS (core.config — KHÔNG ĐƯỢC ĐỔI)
# ============================================================
from core.config import get_settings
settings = get_settings()

# ============================================================
#  LOAD FASTAPI APP
# ============================================================
from core.ollama_gateway_app import app

# ============================================================
#  INTEGRATE DEPLOYER (ollama_deployer/deploy_main.py)
# ============================================================
from ollama_deployer.deploy_main import (
    full_deploy,
    health_check,
    auto_drain,
)


def print_startup_banner(host: str, port: int, env: str):
    print("\n" + "=" * 70)
    print("🚀 OLLAMA GATEWAY — STARTING")
    print("=" * 70)

    print(f"🌐 Environment       : {env}")
    print(f"🌐 Listening         : http://{host}:{port}")
    print(f"🔗 Ollama Cluster    : {settings.OLLAMA_URL_ONLINE or '(not set)'}")

    print("\n--- AUTHENTICATION ---")
    print(f"🔑 Auth Header       : {settings.AI_GATEWAY_AUTH_HEADER}")
    print(f"🔑 API Keys Loaded   : {len(settings.AI_GATEWAY_KEYS)}")

    print("\n--- OLLAMA GENERATION PARAMS ---")
    print(f"🔥 Temperature       : {settings.OLLAMA_TEMPERATURE}")
    print(f"🎯 Top P             : {settings.OLLAMA_TOP_P}")
    print(f"🎯 Top K             : {settings.OLLAMA_TOP_K}")
    print(f"🔮 Predict Tokens    : {settings.OLLAMA_NUM_PREDICT}")
    print(f"📡 Stream Mode       : {settings.OLLAMA_STREAM}")

    print("\n--- PERFORMANCE ---")
    print(f"⚡ High Performance  : {settings.HF_XET_HIGH_PERFORMANCE}")
    print(f"🧩 Cache Enabled     : {settings.GATEWAY_ENABLE_CACHE}")

    print("=" * 70 + "\n")


if __name__ == "__main__":
    # ============================================================
    #  ENVIRONMENT CONFIG
    # ============================================================
    app_env = os.getenv("APP_ENV", "prod").lower()

    host = os.getenv("GATEWAY_HOST", "0.0.0.0")
    port = int(os.getenv("GATEWAY_PORT", 9200))

    reload = app_env in ["dev", "local", "debug"]
    workers = 1 if reload else max(1, os.cpu_count() or 1)

    # ============================================================
    #  AUTO DEPLOY (OPTIONAL)
    # ============================================================
    if os.getenv("AUTO_DEPLOY", "0") == "1":
        print("🔧 AUTO-DEPLOY ENABLED → Running full_deploy()...")
        full_deploy()

    # ============================================================
    #  HEALTH CHECK BEFORE START
    # ============================================================
    if os.getenv("PRE_HEALTH_CHECK", "1") == "1":
        print("🩺 Running health_check() before starting Gateway...")
        health_check()

    # ============================================================
    #  AUTO-DRAIN BEFORE START
    # ============================================================
    if os.getenv("PRE_AUTO_DRAIN", "1") == "1":
        print("⚙️ Running auto_drain() before starting Gateway...")
        auto_drain()

    # ============================================================
    #  STARTUP BANNER
    # ============================================================
    print_startup_banner(host, port, app_env)

    # ============================================================
    #  START UVICORN SERVER
    # ============================================================
    uvicorn.run(
        "main_ollama:app",
        host=host,
        port=port,
        reload=reload,
        workers=workers,
        loop="uvloop",
        http="httptools",
    )



