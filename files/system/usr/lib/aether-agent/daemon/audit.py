"""Audit-Log & Löschschutz-Protokoll (~/.local/share/aether-agent/audit.json)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sessions import DATA_DIR

AUDIT_PATH = DATA_DIR / "audit.json"
MAX_ENTRIES = 500


class AuditLog:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._entries: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if AUDIT_PATH.is_file():
            try:
                raw = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return raw
            except Exception:
                pass
        return []

    def _save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        AUDIT_PATH.write_text(
            json.dumps(self._entries[:MAX_ENTRIES], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def record(
        self,
        *,
        tool: str,
        args: dict[str, Any],
        status: str,
        duration_ms: int = 0,
        decision: str = "autonomous",
        reason: str = "",
        session_id: str | None = None,
    ) -> dict[str, Any]:
        entry = {
            "id": f"aud-{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": tool,
            "args": args,
            "status": status,
            "duration_ms": int(duration_ms),
            "decision": decision,  # autonomous | pending | approved | denied
            "reason": reason,
            "session_id": session_id,
        }
        self._entries.insert(0, entry)
        self._entries = self._entries[:MAX_ENTRIES]
        self._save()
        return entry

    def list_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._entries[:limit]
