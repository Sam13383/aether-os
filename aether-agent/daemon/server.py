#!/usr/bin/env python3
"""Aether OS System-Agent Daemon (HTTP + WebSocket auf 127.0.0.1:11436)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from aiohttp import WSMsgType, web

from config import load_config, public_config, save_config
from context import ContextTracker
from router import AgentRunner
from routines import RoutineManager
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
        self.context = ContextTracker(on_change=self._on_context_change)
        self.runner = AgentRunner(emit=self.broadcast)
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

    async def handle_health(self, _request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "service": "aether-agent-daemon", "version": "0.1.0"})

    async def handle_status(self, _request: web.Request) -> web.Response:
        cfg = load_config()
        routines = self.routines.list_routines()
        return web.json_response({
            "ok": True,
            "state": "running" if self.runner.is_running else "idle",
            "mode": cfg.get("mode", "local"),
            "active_run_id": self.runner.active_run_id,
            "context": self.context.snapshot,
            "routines_total": len(routines),
            "routines_active": sum(1 for r in routines if r.get("enabled")),
        })

    async def handle_get_config(self, _request: web.Request) -> web.Response:
        return web.json_response(public_config(load_config()))

    async def handle_put_config(self, request: web.Request) -> web.Response:
        data = await request.json()
        if not isinstance(data, dict):
            return web.json_response({"ok": False, "error": "JSON-Objekt erwartet"}, status=400)
        updated = save_config(data)
        return web.json_response({"ok": True, "config": public_config(updated)})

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

    async def handle_prompt(self, request: web.Request) -> web.Response:
        data = await request.json()
        prompt = str((data or {}).get("prompt", "")).strip()
        if not prompt:
            return web.json_response({"ok": False, "error": "Prompt darf nicht leer sein"}, status=400)
        cfg = load_config()
        if data.get("mode") in ("local", "cloud"):
            cfg["mode"] = data["mode"]
        run_id = await self.runner.start_prompt(prompt, cfg, self.context.snapshot)
        return web.json_response({"ok": True, "run_id": run_id})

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
                resolved_bin,
                "-m",
                whisper_model,
                "-l",
                "de",
                "-nt",
                "-f",
                str(in_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            if proc.returncode != 0:
                return web.json_response(
                    {"ok": False, "error": stderr.decode("utf-8", errors="replace")[:400]},
                    status=500,
                )
            text = stdout.decode("utf-8", errors="replace").strip()
            return web.json_response({"ok": True, "text": text})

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
        app.router.add_get("/api/status", self.handle_status)
        app.router.add_get("/api/config", self.handle_get_config)
        app.router.add_put("/api/config", self.handle_put_config)
        app.router.add_get("/api/routines", self.handle_list_routines)
        app.router.add_post("/api/routines", self.handle_create_routine)
        app.router.add_patch("/api/routines/{id}", self.handle_patch_routine)
        app.router.add_delete("/api/routines/{id}", self.handle_delete_routine)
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
