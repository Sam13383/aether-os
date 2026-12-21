"""Proaktive Hintergrund-Routinen-Engine (~/.config/aether-agent/routines.json)."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

from config import CONFIG_DIR

ROUTINES_PATH = CONFIG_DIR / "routines.json"

DEFAULT_ROUTINES: list[dict[str, Any]] = [
    {
        "id": "downloads-tidy",
        "name": "Downloads automatisch sortieren",
        "prompt": "Prüfe ~/Downloads und sortiere Dokumente, Bilder und Archive sauber in Unterordner ein (ohne etwas zu löschen).",
        "schedule": "Alle 60 Min.",
        "interval_minutes": 60,
        "enabled": False,
        "last_run": None,
        "last_status": "bereit",
    },
    {
        "id": "battery-health-check",
        "name": "System- & Akku-Status prüfen",
        "prompt": "Prüfe Power-Profil, Speicherplatz und ob llama-server im Leerlauf sauber gestoppt ist.",
        "schedule": "Alle 30 Min.",
        "interval_minutes": 30,
        "enabled": False,
        "last_run": None,
        "last_status": "bereit",
    },
]


class RoutineManager:
    def __init__(self, on_trigger: Callable[[dict[str, Any]], Awaitable[None]] | None = None) -> None:
        self._on_trigger = on_trigger
        self._task: asyncio.Task[None] | None = None
        self._routines: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if ROUTINES_PATH.exists():
            try:
                data = json.loads(ROUTINES_PATH.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except (OSError, json.JSONDecodeError):
                pass
        self._save(DEFAULT_ROUTINES)
        return [dict(r) for r in DEFAULT_ROUTINES]

    def _save(self, items: list[dict[str, Any]]) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        ROUTINES_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def list_routines(self) -> list[dict[str, Any]]:
        return list(self._routines)

    def create_routine(self, payload: dict[str, Any]) -> dict[str, Any]:
        interval = max(1, int(payload.get("interval_minutes", 60)))
        item = {
            "id": payload.get("id") or f"rt-{uuid.uuid4().hex[:8]}",
            "name": str(payload.get("name", "Neue Routine")).strip() or "Neue Routine",
            "prompt": str(payload.get("prompt", "")).strip(),
            "schedule": str(payload.get("schedule") or f"Alle {interval} Min."),
            "interval_minutes": interval,
            "enabled": bool(payload.get("enabled", True)),
            "last_run": None,
            "last_status": "bereit",
        }
        self._routines.append(item)
        self._save(self._routines)
        return item

    def update_routine(self, routine_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        for r in self._routines:
            if r["id"] == routine_id:
                for key in ("name", "prompt", "schedule", "enabled"):
                    if key in updates:
                        r[key] = updates[key]
                if "interval_minutes" in updates:
                    r["interval_minutes"] = max(1, int(updates["interval_minutes"]))
                self._save(self._routines)
                return r
        return None

    def delete_routine(self, routine_id: str) -> bool:
        before = len(self._routines)
        self._routines = [r for r in self._routines if r["id"] != routine_id]
        if len(self._routines) != before:
            self._save(self._routines)
            return True
        return False

    async def _loop(self) -> None:
        while True:
            try:
                now = datetime.now(timezone.utc)
                for r in list(self._routines):
                    if not r.get("enabled") or not r.get("prompt"):
                        continue
                    interval_s = max(60, int(r.get("interval_minutes", 60)) * 60)
                    last_raw = r.get("last_run")
                    due = True
                    if last_raw:
                        try:
                            last_dt = datetime.fromisoformat(last_raw)
                            due = (now - last_dt).total_seconds() >= interval_s
                        except ValueError:
                            due = True
                    if due and self._on_trigger is not None:
                        r["last_run"] = now.isoformat()
                        r["last_status"] = "läuft"
                        self._save(self._routines)
                        try:
                            await self._on_trigger(r)
                            r["last_status"] = "ok"
                        except Exception as exc:
                            r["last_status"] = f"fehler: {exc}"
                        self._save(self._routines)
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(30)

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
