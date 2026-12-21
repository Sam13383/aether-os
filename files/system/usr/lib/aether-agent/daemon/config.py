"""Konfigurationsverwaltung für den Aether System-Agenten (~/.config/aether-agent/config.json)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path(os.environ.get("AETHER_CONFIG_DIR", Path.home() / ".config" / "aether-agent"))
CONFIG_PATH = CONFIG_DIR / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "local",  # "local" | "cloud"
    "local_url": "http://127.0.0.1:11435/v1",
    "local_model": "local-model",
    "cloud_base_url": "https://api.openai.com/v1",
    "cloud_api_key": "",
    "cloud_model": "gpt-4o-mini",
    "autonomy_mode": "autonomous_confirm_delete",
    "whisper_bin": "/usr/local/bin/whisper-cli",
    "whisper_model": "/var/lib/aether/whisper/ggml-base.bin",
    "system_prompt": (
        "Du bist Aether, der systemweite KI-Agent von Aether OS (KDE Plasma 6 / Bazzite). "
        "Antworte präzise, knapp und auf Deutsch. Nutze deine System-Tools direkt und autonom. "
        "Nur vor unwiderruflichem Löschen (delete_file oder destruktive Shell-Befehle) holt das System "
        "automatisch eine Bestätigung ein. Erstelle Screenshots (screen_vision) nur, wenn der Nutzer "
        "explizit danach fragt oder visueller Kontext zwingend nötig ist."
    ),
}

ALLOWED_KEYS = set(DEFAULT_CONFIG.keys())


def load_config() -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in ALLOWED_KEYS:
                    if key in raw:
                        cfg[key] = raw[key]
        except (OSError, json.JSONDecodeError):
            pass
    else:
        save_config(cfg)
    return cfg


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    current = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                current.update({k: v for k, v in raw.items() if k in ALLOWED_KEYS})
        except (OSError, json.JSONDecodeError):
            pass

    for key, value in updates.items():
        if key in ALLOWED_KEYS:
            if key == "mode" and value not in ("local", "cloud"):
                continue
            current[key] = value

    CONFIG_PATH.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass
    return current


def public_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Gibt die Konfiguration für die UI zurück (API-Key maskiert anzeigen, aber editierbar)."""
    out = dict(cfg)
    key = str(out.get("cloud_api_key", "") or "")
    out["has_cloud_api_key"] = bool(key)
    out["cloud_api_key_masked"] = f"{key[:4]}…{key[-4:]}" if len(key) > 10 else ("••••" if key else "")
    return out
