# tools/diff_env.py

import os
from tools.safe_env import SAFE_ENV_CHANGES, PROTECTED_ENV

ENV_PATH = ".env"
SNAPSHOT_PATH = ".env.snapshot"

def read_env(path):
    env = {}
    if not os.path.exists(path):
        return env

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                env[key] = value
    return env


def diff_env():
    current = read_env(ENV_PATH)
    snapshot = read_env(SNAPSHOT_PATH)

    added = current.keys() - snapshot.keys()
    removed = snapshot.keys() - current.keys()

    changed = {
        k for k in current
        if k in snapshot and current[k] != snapshot[k]
    }

    # Phân loại thay đổi
    dangerous_changes = {k for k in changed if k in PROTECTED_ENV}
    safe_changes = {k for k in changed if k in SAFE_ENV_CHANGES}
    unknown_changes = {k for k in changed if k not in SAFE_ENV_CHANGES and k not in PROTECTED_ENV}

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "dangerous_changes": dangerous_changes,
        "safe_changes": safe_changes,
        "unknown_changes": unknown_changes,
    }

