"""
duplicate_detector.py - Advanced duplicate job detection
"""

import re
import json
import os

SEEN_FILE = "data/seen_jobs.json"


def normalize(text: str) -> str:
    """Lowercase, strip special chars, collapse whitespace."""
    if not text:
        return ""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def make_fingerprint(job: dict) -> str:
    company = normalize(job.get("company", ""))
    title = normalize(job.get("job_title", ""))
    location = normalize(job.get("location", ""))
    return f"{company}|{title}|{location}"


def load_seen() -> dict:
    """Load seen jobs: {fingerprint: True, url: True}"""
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(SEEN_FILE):
        return {"fingerprints": [], "urls": []}
    try:
        with open(SEEN_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"fingerprints": [], "urls": []}


def save_seen(seen: dict):
    os.makedirs("data", exist_ok=True)
    with open(SEEN_FILE, "w") as f:
        json.dump(seen, f, indent=2)


def is_duplicate(job: dict) -> bool:
    seen = load_seen()
    fp = make_fingerprint(job)
    url = (job.get("job_url") or "").strip().lower()

    if fp in seen["fingerprints"]:
        return True
    if url and url in seen["urls"]:
        return True
    return False


def mark_seen(job: dict):
    seen = load_seen()
    fp = make_fingerprint(job)
    url = (job.get("job_url") or "").strip().lower()

    if fp not in seen["fingerprints"]:
        seen["fingerprints"].append(fp)
    if url and url not in seen["urls"]:
        seen["urls"].append(url)

    save_seen(seen)


def reset_seen():
    save_seen({"fingerprints": [], "urls": []})
