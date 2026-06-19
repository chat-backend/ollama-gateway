# ollama_deployer/backends.py

from pathlib import Path
from typing import List

from ollama_deployer.config import (
    BACKENDS_CONFIG,
    DRAIN_CONFIG,
    DEFAULT_BACKENDS,
)

# ============================================================
#  UTILS
# ============================================================

def log(msg: str):
    print(f"[BACKENDS] {msg}")


def atomic_write(path: Path, content: str):
    """Ghi file an toàn tránh race-condition."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content)
    tmp.replace(path)


def normalize_backend(backend: str) -> str:
    """Chuẩn hóa backend: strip + lowercase."""
    return backend.strip().lower()


def validate_backend_format(backend: str) -> bool:
    """Kiểm tra backend có dạng host:port."""
    if ":" not in backend:
        return False
    host, port = backend.split(":", 1)
    return bool(host) and port.isdigit()


# ============================================================
#  LOAD / SAVE BACKENDS
# ============================================================

def load_backends() -> List[str]:
    """Load danh sách backend từ backends.conf."""
    if BACKENDS_CONFIG.exists():
        return [
            normalize_backend(line)
            for line in BACKENDS_CONFIG.read_text().splitlines()
            if line.strip()
        ]

    # Nếu chưa có file → tạo mặc định
    BACKENDS_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(BACKENDS_CONFIG, "\n".join(DEFAULT_BACKENDS) + "\n")
    return DEFAULT_BACKENDS.copy()


def save_backends(backends: List[str]) -> None:
    """Ghi danh sách backend."""
    atomic_write(BACKENDS_CONFIG, "\n".join(backends) + "\n")


# ============================================================
#  ADD / REMOVE BACKEND
# ============================================================

def add_backend(backend: str) -> None:
    backend = normalize_backend(backend)

    if not validate_backend_format(backend):
        log(f"❌ Invalid backend format: {backend} (must be host:port)")
        return

    backends = load_backends()

    if backend in backends:
        log(f"ℹ Backend {backend} already exists.")
        return

    backends.append(backend)
    save_backends(backends)

    log(f"✅ Added backend: {backend}")


def remove_backend(backend: str) -> None:
    backend = normalize_backend(backend)

    if not BACKENDS_CONFIG.exists():
        log("⚠ No backends.conf found.")
        return

    backends = load_backends()

    if backend not in backends:
        log(f"⚠ Backend {backend} not found.")
    else:
        backends = [b for b in backends if b != backend]
        save_backends(backends)
        log(f"🗑 Removed backend: {backend}")

    # Remove from drain list
    if DRAIN_CONFIG.exists():
        drains = [
            normalize_backend(line)
            for line in DRAIN_CONFIG.read_text().splitlines()
            if line.strip() and normalize_backend(line) != backend
        ]
        atomic_write(DRAIN_CONFIG, "\n".join(drains) + "\n")


# ============================================================
#  DRAIN / UNDRAIN BACKEND
# ============================================================

def load_drain_list() -> List[str]:
    if not DRAIN_CONFIG.exists():
        return []
    return [
        normalize_backend(line)
        for line in DRAIN_CONFIG.read_text().splitlines()
        if line.strip()
    ]


def drain_backend(backend: str) -> None:
    backend = normalize_backend(backend)

    drains = load_drain_list()
    if backend in drains:
        log(f"ℹ Backend {backend} already draining.")
        return

    drains.append(backend)
    DRAIN_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(DRAIN_CONFIG, "\n".join(drains) + "\n")

    log(f"🟡 Backend {backend} marked as draining.")


def undrain_backend(backend: str) -> None:
    backend = normalize_backend(backend)

    if not DRAIN_CONFIG.exists():
        log("⚠ No drain config file.")
        return

    drains = load_drain_list()
    drains = [d for d in drains if d != backend]
    atomic_write(DRAIN_CONFIG, "\n".join(drains) + "\n")

    log(f"🟢 Backend {backend} removed from draining.")
