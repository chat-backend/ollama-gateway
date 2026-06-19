# test_generated_config.py
import json
import os
from core.config import get_settings

SCHEMA_PATH = "config_schema.json"

def load_schema():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def test_generated_config_fields_exist():
    """Mỗi biến trong schema phải tồn tại trong Settings"""
    schema = load_schema()
    settings = get_settings()

    for key in schema.keys():
        assert hasattr(settings, key), f"❌ Settings thiếu biến: {key}"

def test_generated_config_types():
    """Kiểm tra kiểu dữ liệu của từng biến theo schema"""
    schema = load_schema()
    settings = get_settings()

    for key, meta in schema.items():
        value = getattr(settings, key)
        expected_type = meta["type"]

        if expected_type == "str":
            assert isinstance(value, str), f"❌ {key} phải là str"

        elif expected_type == "int":
            assert isinstance(value, int), f"❌ {key} phải là int"

        elif expected_type == "float":
            assert isinstance(value, float), f"❌ {key} phải là float"

        elif expected_type == "bool":
            assert isinstance(value, bool), f"❌ {key} phải là bool"

        elif expected_type == "list":
            assert isinstance(value, list), f"❌ {key} phải là list[str]"

def test_required_fields_not_empty():
    """Các biến required không được rỗng"""
    schema = load_schema()
    settings = get_settings()

    for key, meta in schema.items():
        if meta.get("required", False):
            value = getattr(settings, key)

            # list required → không được rỗng
            if meta["type"] == "list":
                assert len(value) > 0, f"❌ {key} (list) không được rỗng"

            # string required → không được rỗng
            elif meta["type"] == "str":
                assert value.strip() != "", f"❌ {key} (str) không được rỗng"

            # các loại khác chỉ cần tồn tại
            else:
                assert value is not None, f"❌ {key} không được None"

def test_numeric_constraints():
    """Kiểm tra min/max trong schema"""
    schema = load_schema()
    settings = get_settings()

    for key, meta in schema.items():
        if meta["type"] not in ["int", "float"]:
            continue

        value = getattr(settings, key)

        if "min" in meta and meta["min"] is not None:
            assert value >= meta["min"], f"❌ {key} < min ({meta['min']})"

        if "max" in meta and meta["max"] is not None:
            assert value <= meta["max"], f"❌ {key} > max ({meta['max']})"
