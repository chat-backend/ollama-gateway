# ======================================================================
#  OLLAMA GATEWAY — URL RESOLVER (ONLINE ONLY, NO FALLBACK)
#  core/url_resolver.py
# ======================================================================

import os

# ============================================================
# CONFIG — CHỈ DÙNG ONLINE URL
# ============================================================

OLLAMA_URL_ONLINE = os.getenv("OLLAMA_URL_ONLINE", "").strip()

if not OLLAMA_URL_ONLINE:
    raise RuntimeError("❌ Missing OLLAMA_URL_ONLINE in environment variables.")

# ============================================================
# PUBLIC API — TRẢ VỀ URL ONLINE DUY NHẤT
# ============================================================

def get_ollama_url() -> str:
    return OLLAMA_URL_ONLINE

# GIỮ TÊN CŨ ĐỂ CÁC MODULE KHÁC KHÔNG LỖI
AUTO_OLLAMA_URL = OLLAMA_URL_ONLINE
