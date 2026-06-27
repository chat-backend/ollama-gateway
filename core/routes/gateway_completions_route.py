# ======================================================================
#  OLLAMA GATEWAY — FULL OPENAI-COMPATIBLE ROUTES (ONLINE ONLY)
#  ollama_gateway/core/routes/gateway_completions_route.py — Unified with Settings v9.3
# ======================================================================

from fastapi import APIRouter, HTTPException, Header, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import time
import base64
import httpx

from core.config.config import get_settings
from ollama_deployer.core.ai_gateway import (
    ollama_chat,
    ollama_list_models,
    DEFAULT_MODEL,
)

settings = get_settings()
router = APIRouter()

# ============================================================
# CONFIG (SYNC WITH unified config.py v9.3)
# ============================================================

OLLAMA_URL: Optional[str] = settings.ollama_url_online
if not OLLAMA_URL:
    raise RuntimeError("❌ Missing ollama_url_online in configuration (.env: OLLAMA_URL_ONLINE).")

API_KEYS: List[str] = settings.ai_gateway_keys_list
API_KEY_HEADER: str = settings.ai_gateway_auth_header
REQUEST_TIMEOUT: int = settings.ollama_request_timeout


# ============================================================
# SCHEMAS
# ============================================================

class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str = "router"
    messages: List[Message]
    max_tokens: int = 512
    temperature: float = 0.7


class CompletionRequest(BaseModel):
    model: str = "router"
    prompt: str
    max_tokens: int = 512
    temperature: float = 0.7


class EmbeddingRequest(BaseModel):
    model: str = "router"
    input: str


class ImageRequest(BaseModel):
    prompt: str
    model: str = "router"
    size: str = "512x512"


# ============================================================
# HELPERS
# ============================================================

def clean_output(text: str) -> str:
    if not text:
        return ""
    return (
        text.replace("<|endoftext|>", "")
            .replace("<|assistant|>", "")
            .replace("<|user|>", "")
            .replace("<s>", "")
            .replace("</s>", "")
            .strip()
    )


def _base_headers() -> Dict[str, str]:
    if not API_KEYS:
        return {}
    return {API_KEY_HEADER: API_KEYS[0]}


def verify_key(authorization: Optional[str], x_api_key: Optional[str]) -> None:
    provided = (x_api_key or authorization or "").strip()
    if provided.lower().startswith("bearer "):
        provided = provided[7:].strip()
    if not API_KEYS:
        return
    if not provided:
        raise HTTPException(401, "Missing API key")
    if provided not in API_KEYS:
        raise HTTPException(401, "Invalid API key")


# ======================================================================
# 1) /v1/models — LIST MODELS
# ======================================================================

@router.get("/v1/models")
def list_models(
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    models = sorted(ollama_list_models())

    return {
        "object": "list",
        "data": [
            {
                "id": m,
                "object": "model",
                "owned_by": "ollama",
            }
            for m in models
        ],
    }


# ======================================================================
# 2) /v1/embeddings — EMBEDDINGS
# ======================================================================

@router.post("/v1/embeddings")
async def embeddings(
    body: EmbeddingRequest,
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    if not body.input.strip():
        raise HTTPException(400, "Input is empty")

    model_name = DEFAULT_MODEL if body.model == "router" else body.model

    payload = {
        "model": model_name,
        "prompt": body.input,
        "stream": False,
        "options": {"embedding_only": True},
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, headers=_base_headers()) as client:
            r = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
        embedding = data.get("embedding", [])
    except Exception as e:
        raise HTTPException(500, f"Embedding error: {str(e)}")

    return {
        "object": "list",
        "data": [
            {
                "object": "embedding",
                "embedding": embedding,
                "index": 0,
            }
        ],
        "model": model_name,
    }


# ======================================================================
# 3) /v1/completions — TEXT COMPLETION
# ======================================================================

@router.post("/v1/completions")
async def completions(
    body: CompletionRequest,
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    prompt = body.prompt.strip()
    if not prompt:
        raise HTTPException(400, "Prompt is empty")

    model_name = DEFAULT_MODEL if body.model == "router" else body.model

    try:
        output = await ollama_chat(
            prompt=prompt,
            max_tokens=body.max_tokens,
            temperature=body.temperature,
            model=model_name,
        )
        output = clean_output(output)
    except Exception as e:
        output = f"[ERROR] {str(e)}"

    return {
        "id": "cmpl-" + str(int(time.time())),
        "object": "text_completion",
        "model": model_name,
        "choices": [
            {
                "text": output,
                "index": 0,
                "finish_reason": "stop",
            }
        ],
    }


# ======================================================================
# 4) /v1/chat/completions — STREAMING SSE
# ======================================================================

async def stream_chat(prompt: str, model: str, max_tokens: int, temperature: float):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    async with httpx.AsyncClient(timeout=None, headers=_base_headers()) as client:
        async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=payload) as r:
            async for line in r.aiter_lines():
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    delta = data.get("message", {}).get("content", "")
                    if delta:
                        chunk = {
                            "id": "chatcmpl-" + str(int(time.time())),
                            "object": "chat.completion.chunk",
                            "choices": [
                                {
                                    "delta": {"content": delta},
                                    "index": 0,
                                    "finish_reason": None,
                                }
                            ],
                        }
                        yield f"data: {json.dumps(chunk)}\n\n"
                except Exception:
                    continue

    yield "data: [DONE]\n\n"


@router.post("/v1/chat/completions/stream")
async def chat_completions_stream(
    body: ChatRequest,
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    if not body.messages:
        raise HTTPException(400, "Messages are empty")

    prompt = body.messages[-1].content.strip()
    if not prompt:
        raise HTTPException(400, "Prompt is empty")

    model_name = DEFAULT_MODEL if body.model == "router" else body.model

    generator = stream_chat(
        prompt=prompt,
        model=model_name,
        max_tokens=body.max_tokens,
        temperature=body.temperature,
    )

    return StreamingResponse(generator, media_type="text/event-stream")


# ======================================================================
# 5) /v1/audio/transcriptions — AUDIO → TEXT
# ======================================================================

@router.post("/v1/audio/transcriptions")
async def audio_transcriptions(
    file: UploadFile = File(...),
    model: str = "router",
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(400, "Audio file is empty")

    model_name = DEFAULT_MODEL if model == "router" else model

    audio_b64 = base64.b64encode(audio_bytes).decode()

    payload = {
        "model": model_name,
        "prompt": "Transcribe this audio.",
        "audio_base64": audio_b64,
        "stream": False,
        "options": {"transcription": True},
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, headers=_base_headers()) as client:
            r = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
        text = clean_output(data.get("response", ""))
    except Exception as e:
        raise HTTPException(500, f"Transcription error: {str(e)}")

    return {
        "object": "transcription",
        "text": text,
        "model": model_name,
    }


# ======================================================================
# 6) /v1/images/generations — IMAGE GENERATION
# ======================================================================

@router.post("/v1/images/generations")
async def image_generations(
    body: ImageRequest,
    authorization: str = Header(None),
    x_api_key: str = Header(None),
):
    verify_key(authorization, x_api_key)

    if not body.prompt.strip():
        raise HTTPException(400, "Prompt is empty")

    model_name = DEFAULT_MODEL if body.model == "router" else body.model

    payload = {
        "model": model_name,
        "prompt": body.prompt,
        "stream": False,
        "options": {"image": True, "size": body.size},
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, headers=_base_headers()) as client:
            r = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
        image_b64 = data.get("image_base64", "")
    except Exception as e:
        raise HTTPException(500, f"Image generation error: {str(e)}")

    return {
        "created": int(time.time()),
        "data": [
            {
                "url": None,
                "b64_json": image_b64,
            }
        ],
    }
