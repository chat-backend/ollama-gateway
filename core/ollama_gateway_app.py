# ======================================================================
#  OLLAMA GATEWAY (Standalone, Auto‑Model, HF, Daily Update)
#  ollama_deployer/core/ollama_gateway_app.py — Unified with Settings v9.3
# ======================================================================

import time
import asyncio
from contextlib import asynccontextmanager
from typing import List, Optional, Dict

from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel
from huggingface_hub import HfApi, snapshot_download

from core.config.config import get_settings
from ollama_deployer.core.ai_gateway import (
    ollama_alive,
    ollama_chat,
    ollama_list_models,
    DEFAULT_MODEL,
    load_model,
    detect_lang,
    detect_task,
    detect_code,
)
from ollama_deployer.core.routes.gateway_completions_route import router as completions_router

# ======================================================================
#  FASTAPI APP (lifespan-based)
# ======================================================================

START_TIME = time.time()
settings = get_settings()

hf_api = HfApi()
installed_models: Dict[str, Dict[str, str]] = {}
model_update_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Checking Ollama & model...")
    ok = load_model()
    print("💚 Model loaded" if ok else "⚠️ Failed to ensure model")

    auto_reload_task = asyncio.create_task(auto_reload_model())
    daily_update_task = asyncio.create_task(daily_model_update())

    try:
        yield
    finally:
        auto_reload_task.cancel()
        daily_update_task.cancel()


app = FastAPI(
    title="AI Gateway (Ollama‑Only)",
    version="4.0.0",
    description="Standalone Ollama Gateway — auto model, HF download, daily update",
    lifespan=lifespan,
)

# ======================================================================
#  API KEY PROTECTION (ĐỒNG BỘ VỚI unified config.py v9.3)
# ======================================================================

API_KEYS = settings.ai_gateway_keys_list
API_KEY_HEADER = settings.ai_gateway_auth_header


def require_api_key(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
):
    provided = (x_api_key or authorization or "").strip()

    if provided.lower().startswith("bearer "):
        provided = provided[7:].strip()

    if not API_KEYS:
        return True

    if not provided:
        raise HTTPException(401, "Missing API key")

    if provided not in API_KEYS:
        raise HTTPException(401, "Invalid API key")

    return True


# ======================================================================
#  REQUEST MODELS
# ======================================================================

class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str = "router"
    messages: List[Message]
    max_tokens: int = 512
    temperature: float = 0.7


class InstallModelRequest(BaseModel):
    repo_id: str


# ======================================================================
#  MODEL REGISTRY (HF + VERSION TRACKING)
# ======================================================================

async def safe_ollama_check():
    if not ollama_alive():
        raise HTTPException(503, "Ollama offline — cannot install/update model")


def install_model(repo_id: str) -> Dict[str, str]:
    """
    NOTE:
    - This does NOT install the model into Ollama.
    - It only tracks HF metadata for version checking.
    """
    info = hf_api.model_info(repo_id)
    installed_models[repo_id] = {"sha": info.sha}
    return installed_models[repo_id]


def check_new_version(repo_id: str, last_sha: str):
    info = hf_api.model_info(repo_id)
    return info.sha != last_sha, info.sha


async def check_and_update_models():
    async with model_update_lock:
        for repo_id, meta in installed_models.items():
            has_new, new_sha = check_new_version(repo_id, meta["sha"])
            if has_new:
                print(f"🔄 Updating HF metadata for {repo_id}...")
                install_model(repo_id)
                installed_models[repo_id]["sha"] = new_sha
                print(f"💚 Updated {repo_id} to latest version")


async def daily_model_update():
    while True:
        print("⏳ Daily model update check...")
        try:
            await check_and_update_models()
        except Exception as e:
            print(f"⚠️ Daily model update failed: {e}")
        await asyncio.sleep(24 * 3600)


# ======================================================================
#  AUTO‑LOAD + AUTO‑RELOAD MODEL (Ollama)
# ======================================================================

async def auto_reload_model():
    last_state = None

    while True:
        alive = ollama_alive()

        if alive != last_state:
            if alive:
                print("🔄 Ollama is back — ensuring model is ready...")
                load_model()
                print("💚 Model ready")
            else:
                print("⚠️ Ollama offline — waiting...")

            last_state = alive

        await asyncio.sleep(10)


# ======================================================================
#  MODEL SCORING & AUTO‑SELECT BEST MODEL (Ollama)
# ======================================================================

TASK_FRIENDLY_MODELS = {
    "code": ["coder", "code"],
    "general": ["chat", "instruct", "llama3"],
    "content": ["chat", "instruct", "llama3"],
    "summary": ["chat", "instruct", "llama3"],
    "translate": ["chat", "instruct", "llama3"],
    "creative": ["chat", "instruct", "llama3"],
}


def _size_score(name: str) -> int:
    score = 0
    if "70b" in name:
        score += 3
    if "34b" in name:
        score += 2
    if "13b" in name:
        score += 1
    if "32k" in name:
        score += 2
    if "8k" in name:
        score += 1
    return score


def _task_score(name: str, task: str) -> int:
    name = name.lower()
    score = 0

    if task == "code" and ("coder" in name or "code" in name):
        score += 3

    friendly = TASK_FRIENDLY_MODELS.get(task, [])
    if any(k in name for k in friendly):
        score += 2

    return score


def score_model(model_name: str, prompt: str) -> int:
    task = detect_task(prompt)
    return _size_score(model_name.lower()) + _task_score(model_name.lower(), task)


def choose_best_model(prompt: str) -> str:
    models = ollama_list_models()
    if not models:
        return DEFAULT_MODEL

    scored = sorted(
        [(m, score_model(m, prompt)) for m in models],
        key=lambda x: x[1],
        reverse=True,
    )

    best = scored[0][0]

    # Fallback nếu model không tồn tại
    if best not in models:
        return DEFAULT_MODEL

    return best


# ======================================================================
#  INCLUDE ROUTERS (OpenAI-compatible)
# ======================================================================

app.include_router(completions_router)


# ======================================================================
#  TEXT GENERATION (SIMPLE API)
# ======================================================================

@app.post("/v1/text", dependencies=[Depends(require_api_key)])
async def generate_text(body: ChatRequest):
    if not body.messages:
        raise HTTPException(400, "No messages provided")

    prompt = body.messages[-1].content.strip()
    if not prompt:
        raise HTTPException(400, "Prompt is empty")

    model = choose_best_model(prompt) if body.model == "router" else body.model

    response = await ollama_chat(
        prompt=prompt,
        max_tokens=body.max_tokens,
        temperature=body.temperature,
        model=model,
    )

    return {
        "model": model,
        "prompt": prompt,
        "response": response,
        "usage": {
            "prompt_tokens": len(prompt.split()),
            "completion_tokens": len(response.split()),
        },
    }


# ======================================================================
#  HF MODEL INSTALL API (metadata only)
# ======================================================================

@app.post("/v1/models/install", dependencies=[Depends(require_api_key)])
async def install_model_api(body: InstallModelRequest):
    await safe_ollama_check()
    return install_model(body.repo_id)


# ======================================================================
#  DEBUG & HEALTH
# ======================================================================

@app.post("/v1/router/debug", dependencies=[Depends(require_api_key)])
def router_debug(body: ChatRequest):
    if not body.messages:
        raise HTTPException(400, "No messages provided")

    prompt = body.messages[-1].content.strip()
    chosen = choose_best_model(prompt)

    return {
        "prompt": prompt,
        "chosen_model": chosen,
        "analysis": {
            "lang": detect_lang(prompt),
            "task": detect_task(prompt),
            "is_code": detect_code(prompt),
            "length": len(prompt.split()),
        },
    }


@app.get("/v1/models/ollama", dependencies=[Depends(require_api_key)])
def list_models_ollama():
    return {
        "router_version": "ollama-auto",
        "ollama_alive": ollama_alive(),
        "models": ollama_list_models(),
        "installed_hf": installed_models,
    }


@app.get("/v1/health")
def health_check():
    return {
        "status": "ok",
        "ollama_alive": ollama_alive(),
        "uptime_seconds": round(time.time() - START_TIME, 2),
    }
