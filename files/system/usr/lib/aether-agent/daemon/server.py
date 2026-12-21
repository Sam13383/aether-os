#!/usr/bin/env python3
"""Aether OS System-Agent Daemon & Harness Backend (HTTP + WebSocket auf 127.0.0.1:11436)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from aiohttp import WSMsgType, web

from audit import AuditLog
from config import load_config, public_config, save_config
from context import ContextTracker
from hardware import control_llama, get_hardware_status
from mcp_manager import McpManager
from memory import MemoryStore
from router import AgentRunner
from routines import RoutineManager
from sessions import SessionStore
from skills import SkillManager
from subagents import SubagentManager
from tools import screen_vision

HOST = os.environ.get("AETHER_AGENT_HOST", "127.0.0.1")
PORT = int(os.environ.get("AETHER_AGENT_PORT", "11436"))


def _resolve_frontend_dir() -> Path | None:
    candidates = [
        Path(os.environ.get("AETHER_FRONTEND_DIR", "")) if os.environ.get("AETHER_FRONTEND_DIR") else None,
        Path(__file__).resolve().parent.parent / "ui" / "frontend",
        Path("/usr/lib/aether-agent/frontend"),
    ]
    for c in candidates:
        if c and (c / "index.html").is_file():
            return c
    return None


@web.middleware
async def cors_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return resp


class AetherDaemon:
    def __init__(self) -> None:
        self.websockets: set[web.WebSocketResponse] = set()
        self.sessions = SessionStore()
        self.mcp = McpManager()
        self.skills = SkillManager()
        self.memory = MemoryStore()
        self.audit = AuditLog()
        self.context = ContextTracker(on_change=self._on_context_change)
        self.runner = AgentRunner(
            emit=self.broadcast,
            sessions=self.sessions,
            audit_log=self.audit,
            memory_store=self.memory,
        )
        self.subagents = SubagentManager(emit=self.broadcast)
        self.routines = RoutineManager(on_trigger=self._on_routine_trigger)

    async def broadcast(self, event: dict[str, Any]) -> None:
        dead: list[web.WebSocketResponse] = []
        payload = json.dumps(event, ensure_ascii=False)
        for ws in list(self.websockets):
            try:
                await ws.send_str(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.websockets.discard(ws)

    async def _on_context_change(self, snapshot: dict[str, Any]) -> None:
        await self.broadcast({"type": "context_update", "context": snapshot})

    async def _on_routine_trigger(self, routine: dict[str, Any]) -> None:
        if self.runner.is_running:
            return
        cfg = load_config()
        await self.runner.start_prompt(f"[Routine: {routine['name']}] {routine['prompt']}", cfg, self.context.snapshot)

    # --- Health & Status ---

    async def handle_get_theme(self, _request: web.Request) -> web.Response:
        theme = "light"
        switcher = Path("/usr/bin/aether-theme-switch")
        state_file = Path.home() / ".config/aether-theme"
        if switcher.is_file():
            try:
                proc = await asyncio.create_subprocess_exec(
                    str(switcher), "status",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                out, _ = await proc.communicate()
                val = out.decode("utf-8", errors="ignore").strip()
                if val in ("light", "dark"):
                    theme = val
            except Exception:
                pass
        elif state_file.is_file():
            val = state_file.read_text(encoding="utf-8", errors="ignore").strip()
            if val in ("light", "dark"):
                theme = val
        return web.json_response({"theme": theme})

    async def handle_set_theme(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            data = {}
        target = str(data.get("theme", "toggle")).strip().lower()
        if target not in ("light", "dark", "toggle"):
            return web.json_response({"error": "invalid theme"}, status=400)
        switcher = Path("/usr/bin/aether-theme-switch")
        result_theme = target if target in ("light", "dark") else "light"
        if switcher.is_file():
            try:
                proc = await asyncio.create_subprocess_exec(
                    str(switcher), target,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                out, _ = await proc.communicate()
                val = out.decode("utf-8", errors="ignore").strip()
                if val in ("light", "dark"):
                    result_theme = val
            except Exception:
                pass
        else:
            state_file = Path.home() / ".config/aether-theme"
            state_file.parent.mkdir(parents=True, exist_ok=True)
            if target == "toggle":
                cur = state_file.read_text().strip() if state_file.is_file() else "light"
                result_theme = "dark" if cur == "light" else "light"
            state_file.write_text(result_theme + "\n")
        await self.broadcast({"type": "theme_changed", "theme": result_theme})
        return web.json_response({"theme": result_theme})

    async def handle_health(self, _request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "service": "aether-agent-daemon", "version": "0.2.0"})

    async def handle_status(self, _request: web.Request) -> web.Response:
        cfg = load_config()
        routines = self.routines.list_routines()
        mcp_servers = self.mcp.list_servers()
        workers = self.subagents.list_subagents()
        return web.json_response({
            "ok": True,
            "state": "running" if self.runner.is_running else "idle",
            "mode": cfg.get("mode", "local"),
            "active_run_id": self.runner.active_run_id,
            "active_session_id": self.runner.active_session_id,
            "context": self.context.snapshot,
            "routines_total": len(routines),
            "routines_active": sum(1 for r in routines if r.get("enabled")),
            "sessions_total": len(self.sessions.list_sessions()),
            "subagents_running": sum(1 for w in workers if w.get("status") == "running"),
            "mcp_enabled": sum(1 for m in mcp_servers if m.get("enabled")),
            "skills_total": len(self.skills.list_skills()),
            "memory_total": len(self.memory.list_memory()),
        })

    # --- Config ---
    async def handle_get_config(self, _request: web.Request) -> web.Response:
        return web.json_response(public_config(load_config()))

    async def handle_put_config(self, request: web.Request) -> web.Response:
        data = await request.json()
        if not isinstance(data, dict):
            return web.json_response({"ok": False, "error": "JSON-Objekt erwartet"}, status=400)
        updated = save_config(data)
        return web.json_response({"ok": True, "config": public_config(updated)})

    # --- Sessions ---
    async def handle_list_sessions(self, _request: web.Request) -> web.Response:
        return web.json_response({"sessions": self.sessions.list_sessions()})

    async def handle_create_session(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            data = {}
        data = data if isinstance(data, dict) else {}
        ses = self.sessions.create_session(
            title=str(data.get("title", "Neuer Thread")),
            mode=str(data.get("mode", load_config().get("mode", "local"))),
        )
        return web.json_response({"ok": True, "session": ses}, status=201)

    async def handle_get_session(self, request: web.Request) -> web.Response:
        ses = self.sessions.get_session(request.match_info["id"])
        if not ses:
            return web.json_response({"ok": False, "error": "Thread nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "session": ses})

    async def handle_patch_session(self, request: web.Request) -> web.Response:
        data = await request.json()
        ses = self.sessions.update_session(request.match_info["id"], data if isinstance(data, dict) else {})
        if not ses:
            return web.json_response({"ok": False, "error": "Thread nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "session": ses})

    async def handle_delete_session(self, request: web.Request) -> web.Response:
        if not self.sessions.delete_session(request.match_info["id"]):
            return web.json_response({"ok": False, "error": "Thread nicht gefunden"}, status=404)
        return web.json_response({"ok": True})

    # --- Subagents ---
    async def handle_list_subagents(self, _request: web.Request) -> web.Response:
        return web.json_response({"subagents": self.subagents.list_subagents()})

    async def handle_spawn_subagent(self, request: web.Request) -> web.Response:
        data = await request.json()
        if not isinstance(data, dict) or not str(data.get("prompt", "")).strip():
            return web.json_response({"ok": False, "error": "Prompt erforderlich"}, status=400)
        cfg = load_config()
        if data.get("mode") in ("local", "cloud"):
            cfg["mode"] = data["mode"]
        worker = await self.subagents.spawn(
            name=str(data.get("name", "Hintergrund-Worker")),
            prompt=str(data.get("prompt")),
            cfg=cfg,
            context=self.context.snapshot,
            audit_log=self.audit,
        )
        return web.json_response({"ok": True, "worker": worker}, status=201)

    async def handle_stop_subagent(self, request: web.Request) -> web.Response:
        worker = await self.subagents.stop(request.match_info["id"])
        if not worker:
            return web.json_response({"ok": False, "error": "Subagent nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "worker": worker})

    # --- MCP Servers ---
    async def handle_list_mcp(self, _request: web.Request) -> web.Response:
        return web.json_response({"servers": self.mcp.list_servers()})

    async def handle_create_mcp(self, request: web.Request) -> web.Response:
        data = await request.json()
        srv = self.mcp.create_server(data if isinstance(data, dict) else {})
        return web.json_response({"ok": True, "server": srv}, status=201)

    async def handle_patch_mcp(self, request: web.Request) -> web.Response:
        data = await request.json()
        srv = self.mcp.update_server(request.match_info["id"], data if isinstance(data, dict) else {})
        if not srv:
            return web.json_response({"ok": False, "error": "MCP-Server nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "server": srv})

    async def handle_delete_mcp(self, request: web.Request) -> web.Response:
        if not self.mcp.delete_server(request.match_info["id"]):
            return web.json_response({"ok": False, "error": "MCP-Server nicht gefunden"}, status=404)
        return web.json_response({"ok": True})

    async def handle_test_mcp(self, request: web.Request) -> web.Response:
        res = await self.mcp.test_server(request.match_info["id"])
        return web.json_response(res)

    # --- Skills ---
    async def handle_list_skills(self, _request: web.Request) -> web.Response:
        return web.json_response({"skills": self.skills.list_skills()})

    async def handle_create_skill(self, request: web.Request) -> web.Response:
        data = await request.json()
        skill = self.skills.create_skill(data if isinstance(data, dict) else {})
        return web.json_response({"ok": True, "skill": skill}, status=201)

    async def handle_patch_skill(self, request: web.Request) -> web.Response:
        data = await request.json()
        skill = self.skills.update_skill(request.match_info["id"], data if isinstance(data, dict) else {})
        if not skill:
            return web.json_response({"ok": False, "error": "Skill nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "skill": skill})

    async def handle_delete_skill(self, request: web.Request) -> web.Response:
        if not self.skills.delete_skill(request.match_info["id"]):
            return web.json_response({"ok": False, "error": "Skill nicht gefunden"}, status=404)
        return web.json_response({"ok": True})

    # --- Memory ---
    async def handle_list_memory(self, request: web.Request) -> web.Response:
        cat = request.query.get("category")
        return web.json_response({"memory": self.memory.list_memory(cat)})

    async def handle_create_memory(self, request: web.Request) -> web.Response:
        data = await request.json()
        if not isinstance(data, dict) or not str(data.get("text", "")).strip():
            return web.json_response({"ok": False, "error": "Text erforderlich"}, status=400)
        item = self.memory.create_memory(data)
        return web.json_response({"ok": True, "item": item}, status=201)

    async def handle_delete_memory(self, request: web.Request) -> web.Response:
        if not self.memory.delete_memory(request.match_info["id"]):
            return web.json_response({"ok": False, "error": "Eintrag nicht gefunden"}, status=404)
        return web.json_response({"ok": True})

    # --- Audit ---
    async def handle_list_audit(self, request: web.Request) -> web.Response:
        limit = min(500, max(1, int(request.query.get("limit", "100"))))
        return web.json_response({"entries": self.audit.list_entries(limit)})

    # --- Hardware & llama.cpp Cockpit ---
    async def handle_hardware(self, _request: web.Request) -> web.Response:
        return web.json_response(await get_hardware_status(load_config()))

    async def handle_llama_control(self, request: web.Request) -> web.Response:
        action = request.match_info["action"]
        res = await control_llama(action)
        return web.json_response(res, status=200 if res.get("ok") else 503)

    # --- Routines ---
    async def handle_list_routines(self, _request: web.Request) -> web.Response:
        return web.json_response({"routines": self.routines.list_routines()})

    async def handle_create_routine(self, request: web.Request) -> web.Response:
        data = await request.json()
        item = self.routines.create_routine(data if isinstance(data, dict) else {})
        return web.json_response({"ok": True, "routine": item}, status=201)

    async def handle_patch_routine(self, request: web.Request) -> web.Response:
        rid = request.match_info["id"]
        data = await request.json()
        updated = self.routines.update_routine(rid, data if isinstance(data, dict) else {})
        if not updated:
            return web.json_response({"ok": False, "error": "Routine nicht gefunden"}, status=404)
        return web.json_response({"ok": True, "routine": updated})

    async def handle_delete_routine(self, request: web.Request) -> web.Response:
        rid = request.match_info["id"]
        if not self.routines.delete_routine(rid):
            return web.json_response({"ok": False, "error": "Routine nicht gefunden"}, status=404)
        return web.json_response({"ok": True})

    # --- Prompt, Confirm, Stop, Vision, Voice ---
    async def handle_prompt(self, request: web.Request) -> web.Response:
        data = await request.json()
        data = data if isinstance(data, dict) else {}
        prompt = str(data.get("prompt", "")).strip()
        skill_id = data.get("skill_id")
        if skill_id:
            sk = self.skills.get_skill(str(skill_id))
            if sk:
                prompt = f"{sk['prompt']}\n\nZusatz: {prompt}".strip() if prompt else sk["prompt"]
        if not prompt:
            return web.json_response({"ok": False, "error": "Prompt darf nicht leer sein"}, status=400)
        cfg = load_config()
        if data.get("mode") in ("local", "cloud"):
            cfg["mode"] = data["mode"]
        session_id = data.get("session_id")
        if session_id and not self.sessions.get_session(str(session_id)):
            session_id = None
        run_id = await self.runner.start_prompt(prompt, cfg, self.context.snapshot, session_id=session_id)
        return web.json_response({"ok": True, "run_id": run_id, "session_id": session_id})

    async def handle_confirm(self, request: web.Request) -> web.Response:
        action_id = request.match_info["action_id"]
        data = await request.json()
        approved = bool((data or {}).get("approved", False))
        found = self.runner.resolve_confirmation(action_id, approved)
        if not found:
            return web.json_response({"ok": False, "error": "Bestätigung nicht gefunden oder abgelaufen"}, status=404)
        return web.json_response({"ok": True, "approved": approved})

    async def handle_stop(self, _request: web.Request) -> web.Response:
        stopped = await self.runner.stop()
        return web.json_response({"ok": True, "stopped": stopped})

    async def handle_screen_vision(self, _request: web.Request) -> web.Response:
        res = await screen_vision()
        return web.json_response(res, status=200 if res.get("ok") else 503)

    async def handle_voice_transcribe(self, request: web.Request) -> web.Response:
        cfg = load_config()
        whisper_bin = str(cfg.get("whisper_bin", "/usr/local/bin/whisper-cli"))
        whisper_model = str(cfg.get("whisper_model", "/var/lib/aether/whisper/ggml-base.bin"))
        resolved_bin = shutil.which(whisper_bin) or (whisper_bin if Path(whisper_bin).is_file() else None)

        audio_bytes = b""
        if request.content_type.startswith("multipart/"):
            reader = await request.multipart()
            part = await reader.next()
            if part is not None:
                audio_bytes = await part.read()
        else:
            audio_bytes = await request.read()

        if not audio_bytes:
            return web.json_response({"ok": False, "error": "Keine Audiodaten empfangen"}, status=400)

        if not resolved_bin or not Path(whisper_model).is_file():
            return web.json_response({
                "ok": False,
                "error": (
                    f"Lokales whisper.cpp nicht bereit (Binary: {whisper_bin}, Modell: {whisper_model}). "
                    "Bitte Pfad in den Einstellungen hinterlegen."
                ),
            }, status=503)

        with tempfile.TemporaryDirectory(prefix="aether-ptt-") as tmp:
            in_path = Path(tmp) / "input.wav"
            in_path.write_bytes(audio_bytes)
            proc = await asyncio.create_subprocess_exec(
                resolved_bin, "-m", whisper_model, "-l", "de", "-nt", "-f", str(in_path),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            if proc.returncode != 0:
                return web.json_response(
                    {"ok": False, "error": stderr.decode("utf-8", errors="replace")[:400]},
                    status=500,
                )
            return web.json_response({"ok": True, "text": stdout.decode("utf-8", errors="replace").strip()})

    async def handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=30.0)
        await ws.prepare(request)
        self.websockets.add(ws)
        await ws.send_str(json.dumps({"type": "context_update", "context": self.context.snapshot}, ensure_ascii=False))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        if data.get("type") == "ping":
                            await ws.send_str(json.dumps({"type": "pong"}))
                    except json.JSONDecodeError:
                        pass
        finally:
            self.websockets.discard(ws)
        return ws

    def build_app(self) -> web.Application:
        app = web.Application(middlewares=[cors_middleware], client_max_size=25 * 1024 * 1024)
        app.router.add_get("/api/health", self.handle_health)
        app.router.add_get("/api/theme", self.handle_get_theme)
        app.router.add_post("/api/theme", self.handle_set_theme)
        app.router.add_get("/api/status", self.handle_status)
        app.router.add_get("/api/config", self.handle_get_config)
        app.router.add_put("/api/config", self.handle_put_config)

        # Sessions
        app.router.add_get("/api/sessions", self.handle_list_sessions)
        app.router.add_post("/api/sessions", self.handle_create_session)
        app.router.add_get("/api/sessions/{id}", self.handle_get_session)
        app.router.add_patch("/api/sessions/{id}", self.handle_patch_session)
        app.router.add_delete("/api/sessions/{id}", self.handle_delete_session)

        # Subagents
        app.router.add_get("/api/subagents", self.handle_list_subagents)
        app.router.add_post("/api/subagents", self.handle_spawn_subagent)
        app.router.add_post("/api/subagents/{id}/stop", self.handle_stop_subagent)

        # MCP
        app.router.add_get("/api/mcp", self.handle_list_mcp)
        app.router.add_post("/api/mcp", self.handle_create_mcp)
        app.router.add_patch("/api/mcp/{id}", self.handle_patch_mcp)
        app.router.add_delete("/api/mcp/{id}", self.handle_delete_mcp)
        app.router.add_post("/api/mcp/{id}/test", self.handle_test_mcp)

        # Skills
        app.router.add_get("/api/skills", self.handle_list_skills)
        app.router.add_post("/api/skills", self.handle_create_skill)
        app.router.add_patch("/api/skills/{id}", self.handle_patch_skill)
        app.router.add_delete("/api/skills/{id}", self.handle_delete_skill)

        # Memory & Audit
        app.router.add_get("/api/memory", self.handle_list_memory)
        app.router.add_post("/api/memory", self.handle_create_memory)
        app.router.add_delete("/api/memory/{id}", self.handle_delete_memory)
        app.router.add_get("/api/audit", self.handle_list_audit)

        # Hardware & llama-server
        app.router.add_get("/api/hardware", self.handle_hardware)
        app.router.add_post("/api/llama/{action}", self.handle_llama_control)

        # Routines
        app.router.add_get("/api/routines", self.handle_list_routines)
        app.router.add_post("/api/routines", self.handle_create_routine)
        app.router.add_patch("/api/routines/{id}", self.handle_patch_routine)
        app.router.add_delete("/api/routines/{id}", self.handle_delete_routine)

        # Prompt & Actions
        app.router.add_post("/api/prompt", self.handle_prompt)
        app.router.add_post("/api/confirm/{action_id}", self.handle_confirm)
        app.router.add_post("/api/stop", self.handle_stop)
        app.router.add_post("/api/screen-vision", self.handle_screen_vision)
        app.router.add_post("/api/voice/transcribe", self.handle_voice_transcribe)
        app.router.add_get("/ws", self.handle_ws)

        frontend_dir = _resolve_frontend_dir()
        if frontend_dir is not None:
            async def handle_index(_request: web.Request) -> web.FileResponse:
                return web.FileResponse(frontend_dir / "index.html")

            app.router.add_get("/", handle_index)
            app.router.add_static("/", frontend_dir, show_index=False)

        async def on_startup(_app: web.Application) -> None:
            self.context.start()
            self.routines.start()

        async def on_cleanup(_app: web.Application) -> None:
            await self.runner.stop()
            await self.subagents.stop_all()
            await self.context.stop()
            await self.routines.stop()

        app.on_startup.append(on_startup)
        app.on_cleanup.append(on_cleanup)
        return app


def main() -> None:
    daemon = AetherDaemon()
    web.run_app(daemon.build_app(), host=HOST, port=PORT, print=None)


if __name__ == "__main__":
    main()
