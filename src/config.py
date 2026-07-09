from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = ROOT_DIR / "storage"
BROWSER_STATE_PATH = STORAGE_DIR / "browser_state.json"
SEEN_STATE_PATH = STORAGE_DIR / "seen_state.json"
LOG_FILE_PATH = STORAGE_DIR / "app.log"
CONFIG_PATH = ROOT_DIR / "config.yaml"

DEFAULT_CONFIG: dict[str, Any] = {
    "poll_interval_seconds": 60,
    "jd_pin": "",
    "notify": {
        "desktop": True,
        "open_browser": True,
        "play_sound": True,
    },
    "monitor": {
        "status_codes": [0],
        "page_size": 50,
    },
    "browser": {
        "headless": False,
        "login_timeout_seconds": 300,
        "login_url": "https://passport.jd.com/new/login.aspx?ReturnUrl=https%3A%2F%2Fjos.jd.com%2F",
        "console_url": "https://open-console.jd.com/v2/#/support/work/list",
        "ticket_detail_url_template": (
            "https://open-console.jd.com/v2/#/support/work/detail?ticketId={ticket_id}"
        ),
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: Path | None = None) -> dict[str, Any]:
    config_path = path or CONFIG_PATH
    if not config_path.exists():
        return dict(DEFAULT_CONFIG)

    with config_path.open(encoding="utf-8") as f:
        loaded = yaml.safe_load(f) or {}
    return _deep_merge(DEFAULT_CONFIG, loaded)


def ensure_storage_dir() -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
