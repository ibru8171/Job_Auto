"""
config.py - Settings management
"""

import json
import os

SETTINGS_FILE = "data/settings.json"

DEFAULT_SETTINGS = {
    "resume_path": "resume.pdf",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_email": "",
    "smtp_password": "",
    "smtp_use_tls": True,
    "jobs_per_run": 20,
    "match_score_threshold": 60,
    "auto_send": False,
    "scheduler_times": ["09:00", "14:00", "18:00"],
    "sources": ["LinkedIn", "Indeed", "Infopark"],
    "keywords": [".NET Developer", "C# Developer", "ASP.NET Developer", "Full Stack Developer"],
    "location": "Kochi",
    "days_filter": 5,
}


def load_settings() -> dict:
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(SETTINGS_FILE):
        save_settings(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    try:
        with open(SETTINGS_FILE, "r") as f:
            data = json.load(f)
        # Merge with defaults for any missing keys
        merged = DEFAULT_SETTINGS.copy()
        merged.update(data)
        return merged
    except Exception:
        return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict):
    os.makedirs("data", exist_ok=True)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)


def get_setting(key: str, default=None):
    return load_settings().get(key, default)


def update_setting(key: str, value):
    settings = load_settings()
    settings[key] = value
    save_settings(settings)
