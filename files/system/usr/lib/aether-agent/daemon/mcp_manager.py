"""MCP-Server-Manager (stdio & HTTP/SSE) unter ~/.config/aether-agent/mcp.json."""

from __future__ import annotations

import json
import shutil
import uuid
from typing import Any

import aiohttp

from config import CONFIG_DIR

MCP_PATH = CONFIG_DIR / "mcp.json"

DEFAULT_SERVERS: list[dict[str, Any]] = [
    {
        "id": "mcp-filesystem",
        "name": "filesystem",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home"],
        "url": "",
        "enabled": False,
        "status": "inaktiv",
        "description": "Lokaler Dateisystem-Zugriff via MCP stdio",
    },
    {
        "id": "mcp-git",
        "name": "git",
        "transport": "stdio",
        "command": "uvx",
        "args": ["mcp-server-git"],
        "url": "",
        "enabled": False,
        "status": "inaktiv",
        "description": "Git-Repository-Analyse & Diffs via MCP stdio",
    },
    {
        "id": "mcp-browser-cdp",
        "name": "browser-cdp",
        "transport": "http",
        "command": "",
        "args": [],
        "url": "http://127.0.0.1:9222/json/version",
        "enabled": False,
        "status": "inaktiv",
        "description": "Brave Chrome DevTools Protocol Bridge (Port 9222)",
    },
]


class McpManager:
    def __init__(self) -> None:
        self._servers: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if MCP_PATH.is_file():
            try:
                raw = json.loads(MCP_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return raw
            except Exception:
                pass
        self._save(DEFAULT_SERVERS)
        return [dict(s) for s in DEFAULT_SERVERS]

    def _save(self, items: list[dict[str, Any]]) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        MCP_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def list_servers(self) -> list[dict[str, Any]]:
        return list(self._servers)

    def create_server(self, payload: dict[str, Any]) -> dict[str, Any]:
        transport = str(payload.get("transport", "stdio"))
        if transport not in ("stdio", "http", "sse"):
            transport = "stdio"
        raw_args = payload.get("args", [])
        if isinstance(raw_args, str):
            raw_args = [a for a in raw_args.split() if a]
        item = {
            "id": payload.get("id") or f"mcp-{uuid.uuid4().hex[:8]}",
            "name": str(payload.get("name", "neuer-mcp")).strip() or "neuer-mcp",
            "transport": transport,
            "command": str(payload.get("command", "")).strip(),
            "args": list(raw_args) if isinstance(raw_args, list) else [],
            "url": str(payload.get("url", "")).strip(),
            "enabled": bool(payload.get("enabled", False)),
            "status": "bereit" if payload.get("enabled") else "inaktiv",
            "description": str(payload.get("description", "")).strip(),
        }
        self._servers.append(item)
        self._save(self._servers)
        return item

    def update_server(self, server_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        for s in self._servers:
            if s["id"] == server_id:
                for key in ("name", "transport", "command", "url", "enabled", "description"):
                    if key in updates:
                        s[key] = updates[key]
                if "args" in updates:
                    val = updates["args"]
                    s["args"] = val.split() if isinstance(val, str) else list(val)
                s["status"] = "bereit" if s.get("enabled") else "inaktiv"
                self._save(self._servers)
                return s
        return None

    def delete_server(self, server_id: str) -> bool:
        before = len(self._servers)
        self._servers = [s for s in self._servers if s["id"] != server_id]
        if len(self._servers) != before:
            self._save(self._servers)
            return True
        return False

    async def test_server(self, server_id: str) -> dict[str, Any]:
        target = next((s for s in self._servers if s["id"] == server_id), None)
        if not target:
            return {"ok": False, "error": "MCP-Server nicht gefunden"}

        if target["transport"] == "stdio":
            cmd = target.get("command", "")
            resolved = shutil.which(cmd) if cmd else None
            ok = bool(resolved)
            target["status"] = "ok" if ok else "binary fehlt"
            self._save(self._servers)
            return {
                "ok": ok,
                "server": target,
                "detail": f"Binary gefunden: {resolved}" if ok else f"Binary '{cmd}' nicht im PATH gefunden",
            }

        url = target.get("url", "")
        if not url:
            return {"ok": False, "server": target, "detail": "Keine URL konfiguriert"}
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as sess:
                async with sess.get(url) as resp:
                    ok = resp.status < 500
                    target["status"] = f"HTTP {resp.status}" if ok else "nicht erreichbar"
                    self._save(self._servers)
                    return {"ok": ok, "server": target, "detail": f"Antwort HTTP {resp.status}"}
        except Exception as exc:
            target["status"] = "nicht erreichbar"
            self._save(self._servers)
            return {"ok": False, "server": target, "detail": str(exc)}
