"""
job_offset.py - Track processed job offsets per source
"""

import json
import os

OFFSET_FILE = "data/job_offset.json"


def load_offsets() -> dict:
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(OFFSET_FILE):
        return {}
    try:
        with open(OFFSET_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def get_offset(source: str) -> int:
    return load_offsets().get(source, 0)


def set_offset(source: str, offset: int):
    offsets = load_offsets()
    offsets[source] = offset
    os.makedirs("data", exist_ok=True)
    with open(OFFSET_FILE, "w") as f:
        json.dump(offsets, f, indent=2)


def advance_offset(source: str, count: int):
    current = get_offset(source)
    set_offset(source, current + count)


def reset_offset(source: str):
    set_offset(source, 0)


def reset_all_offsets():
    os.makedirs("data", exist_ok=True)
    with open(OFFSET_FILE, "w") as f:
        json.dump({}, f, indent=2)
