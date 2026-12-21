"""Persistenter Memory-Store (~/.local/share/aether-agent/memory.json)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sessions import DATA_DIR

MEMORY_PATH = DATA_DIR / "memory.json"
VALID_CATEGORIES = ("user", "system", "rules", "projects")


class MemoryStore:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._items: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if MEMORY_PATH.is_file():
            try:
                raw = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return raw
            except Exception:
                pass
        return []

    def _save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        MEMORY_PATH.write_text(json.dumps(self._items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def list_memory(self, category: str | None = None) -> list[dict[str, Any]]:
        if category and category in VALID_CATEGORIES:
            return [m for m in self._items if m.get("category") == category]
        return list(self._items)

    def create_memory(self, payload: dict[str, Any]) -> dict[str, Any]:
        cat = str(payload.get("category", "user")).lower()
        if cat not in VALID_CATEGORIES:
            cat = "user"
        item = {
            "id": f"mem-{uuid.uuid4().hex[:8]}",
            "category": cat,
            "text": str(payload.get("text", "")).strip(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._items.insert(0, item)
        self._save()
        return item

    def delete_memory(self, mem_id: str) -> bool:
        before = len(self._items)
        self._items = [m for m in self._items if m["id"] != mem_id]
        if len(self._items) != before:
            self._save()
            return True
        return False

    def prompt_summary(self, limit: int = 12) -> str:
        if not self._items:
            return ""
        lines = [f"- [{m['category']}] {m['text']}" for m in self._items[:limit] if m.get("text")]
        return "\n".join(lines)
