# tools/generate_config.py

import json
from pathlib import Path

SCHEMA_PATH = Path("config_schema.json")
OUTPUT_PATH = Path("core/config.py")

def generate_config():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    lines = []
    lines.append("import os")
    lines.append("from functools import lru_cache")
    lines.append("from dotenv import load_dotenv")
    lines.append("")
    lines.append("load_dotenv(override=True)")
    lines.append("")
    lines.append("class Settings:")

    for key, meta in schema.items():
        default = meta["default"]
        type_ = meta["type"]

        if type_ == "str":
            default_expr = f'"{default}"' if default is not None else '""'
            lines.append(f"    {key}: str = os.getenv('{key}', {default_expr})")

        elif type_ == "int":
            lines.append(f"    {key}: int = int(os.getenv('{key}', {default}))")

        elif type_ == "float":
            lines.append(f"    {key}: float = float(os.getenv('{key}', {default}))")

        elif type_ == "bool":
            default_val = "1" if default else "0"
            lines.append(f"    {key}: bool = os.getenv('{key}', '{default_val}') == '1'")

        elif type_ == "list":
            lines.append(f"    {key}: list[str] = os.getenv('{key}', '').split(',')")

    lines.append("")
    lines.append("@lru_cache()")
    lines.append("def get_settings():")
    lines.append("    return Settings()")

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("Generated:", OUTPUT_PATH)

if __name__ == "__main__":
    generate_config()
