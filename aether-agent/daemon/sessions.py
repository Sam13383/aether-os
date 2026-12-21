"""Persistenter Multi-Session-Store (~/.local/share/aether-agent/sessions/)."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.environ.get("AETHER_DATA_DIR", Path.home() / ".local" / "share" / "aether-agent"))
SESSIONS_DIR = DATA_DIR / "sessions"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionStore:
    def __init__(self) -> None:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id: str) -> Path:
        safe = "".join(c for c in session_id if c.isalnum() or c in ("-", "_"))
        return SESSIONS_DIR / f"{safe}.json"

    def _save(self, session: dict[str, Any]) -> dict[str, Any]:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        session["updated_at"] = _now()
        self._path(session["id"]).write_text(
            json.dumps(session, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return session

    def list_sessions(self) -> list[dict[str, Any]]:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        items: list[dict[str, Any]] = []
        for p in SESSIONS_DIR.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                items.append({
                    "id": data["id"],
                    "title": data.get("title", "Unbenannter Thread"),
                    "mode": data.get("mode", "local"),
                    "created_at": data.get("created_at"),
                    "updated_at": data.get("updated_at"),
                    "message_count": len(data.get("messages", [])),
                    "trace_count": len(data.get("traces", [])),
                })
            except Exception:
                continue
        items.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
        return items

    def create_session(self, title: str = "Neuer Thread", mode: str = "local") -> dict[str, Any]:
        sid = f"ses-{uuid.uuid4().hex[:10]}"
        now = _now()
        session = {
            "id": sid,
            "title": (title or "Neuer Thread").strip()[:120],
            "mode": mode if mode in ("local", "cloud") else "local",
            "created_at": now,
            "updated_at": now,
            "messages": [],
            "traces": [],
        }
        return self._save(session)

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        p = self._path(session_id)
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None

    def update_session(self, session_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        session = self.get_session(session_id)
        if not session:
            return None
        if "title" in updates and str(updates["title"]).strip():
            session["title"] = str(updates["title"]).strip()[:120]
        if "mode" in updates and updates["mode"] in ("local", "cloud"):
            session["mode"] = updates["mode"]
        return self._save(session)

    def delete_session(self, session_id: str) -> bool:
        p = self._path(session_id)
        if p.is_file():
            p.unlink()
            return True
        return False

    def append_message(
        self,
        session_id: str,
        role: str,
        text: str,
        *,
        step_labels: list[str] | None = None,
    ) -> dict[str, Any] | None:
        session = self.get_session(session_id)
        if not session:
            return None
        msg = {
            "id": f"msg-{uuid.uuid4().hex[:8]}",
            "role": role,
            "text": text,
            "steps": step_labels or [],
            "timestamp": _now(),
        }
        session.setdefault("messages", []).append(msg)
        if role == "user" and session.get("title") in ("Neuer Thread", ""):
            session["title"] = text.strip().splitlines()[0][:56] or "Neuer Thread"
        self._save(session)
        return msg

    def append_trace(self, session_id: str, trace: dict[str, Any]) -> dict[str, Any] | None:
        session = self.get_session(session_id)
        if not session:
            return None
        entry = {
            "id": trace.get("id") or f"tr-{uuid.uuid4().hex[:8]}",
            "tool": trace.get("tool", ""),
            "args": trace.get("args", {}),
            "result": trace.get("result", {}),
            "duration_ms": int(trace.get("duration_ms", 0)),
            "status": trace.get("status", "ok"),
            "timestamp": trace.get("timestamp") or _now(),
        }
        session.setdefault("traces", []).append(entry)
        self._save(session)
        return entry
