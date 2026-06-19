tools/generate_tests.py

import json
from pathlib import Path

SCHEMA_PATH = Path("config_schema.json")
OUTPUT_PATH = Path("tests/test_generated_config.py")

def generate_tests():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    lines = []
    lines.append("from core.config import get_settings")
    lines.append("import os")
    lines.append("")

    lines.append("def test_generated_config():")
    lines.append("    s = get_settings()")

    for key, meta in schema.items():
        lines.append(f"    assert hasattr(s, '{key}')")

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("Generated:", OUTPUT_PATH)

if __name__ == "__main__":
    generate_tests()
