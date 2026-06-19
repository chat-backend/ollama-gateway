# tools/generate_env_example.py

import json
from pathlib import Path

SCHEMA_PATH = Path("config_schema.json")
OUTPUT_PATH = Path(".env.example")

def generate_env_example():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    lines = []
    for key, meta in schema.items():
        default = meta["default"]
        if default is None:
            default = ""
        lines.append(f"{key}={default}")

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("Generated:", OUTPUT_PATH)

if __name__ == "__main__":
    generate_env_example()
