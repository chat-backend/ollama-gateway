tools/snapshot_env.py

import shutil
import os

ENV_PATH = ".env"
SNAPSHOT_PATH = ".env.snapshot"

def create_snapshot():
    if not os.path.exists(ENV_PATH):
        raise FileNotFoundError(".env not found")

    shutil.copyfile(ENV_PATH, SNAPSHOT_PATH)
    return SNAPSHOT_PATH
