"""Subagent- & Hintergrund-Worker-Manager mit Live-Fortschritt über WebSocket."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from router import AgentRunner


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SubagentManager:
    def __init__(self, emit: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._emit = emit
        self._workers: dict[str, dict[str, Any]] = {}
        self._runners: dict[str, AgentRunner] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}

    def list_subagents(self) -> list[dict[str, Any]]:
        items = list(self._workers.values())
        items.sort(key=lambda w: w.get("started_at") or "", reverse=True)
        return items

    async def spawn(
        self,
        *,
        name: str,
        prompt: str,
        cfg: dict[str, Any],
        context: dict[str, Any],
        audit_log: Any = None,
    ) -> dict[str, Any]:
        wid = f"sub-{uuid.uuid4().hex[:8]}"
        worker: dict[str, Any] = {
            "id": wid,
            "name": (name or "Hintergrund-Worker").strip()[:80],
            "prompt": prompt.strip(),
            "mode": cfg.get("mode", "local"),
            "status": "running",
            "steps": [],
            "result": "",
            "started_at": _now(),
            "finished_at": None,
        }
        self._workers[wid] = worker

        async def worker_emit(ev: dict[str, Any]) -> None:
            etype = ev.get("type")
            if etype == "step":
                worker["steps"].append({"label": ev.get("label", ""), "status": ev.get("status", "running")})
                worker["steps"] = worker["steps"][-20:]
            elif etype == "done":
                worker["result"] = ev.get("text", "")
                worker["status"] = "failed" if ev.get("error") else "completed"
                worker["finished_at"] = _now()
            elif etype == "stopped":
                worker["status"] = "stopped"
                worker["finished_at"] = _now()
            await self._emit({"type": "subagent_update", "worker": worker, "event": ev})

        runner = AgentRunner(emit=worker_emit, audit_log=audit_log)
        self._runners[wid] = runner
        await self._emit({"type": "subagent_update", "worker": worker})

        async def _drive() -> None:
            try:
                await runner.start_prompt(prompt, cfg, context)
                if runner.active_task:
                    await runner.active_task
            except asyncio.CancelledError:
                worker["status"] = "stopped"
                worker["finished_at"] = _now()
                await self._emit({"type": "subagent_update", "worker": worker})
            except Exception as exc:
                worker["status"] = "failed"
                worker["result"] = str(exc)
                worker["finished_at"] = _now()
                await self._emit({"type": "subagent_update", "worker": worker})

        self._tasks[wid] = asyncio.create_task(_drive())
        return worker

    async def stop(self, worker_id: str) -> dict[str, Any] | None:
        worker = self._workers.get(worker_id)
        if not worker:
            return None
        runner = self._runners.get(worker_id)
        if runner:
            await runner.stop()
        task = self._tasks.get(worker_id)
        if task and not task.done():
            task.cancel()
        worker["status"] = "stopped"
        worker["finished_at"] = _now()
        await self._emit({"type": "subagent_update", "worker": worker})
        return worker

    async def stop_all(self) -> None:
        for wid in list(self._workers.keys()):
            if self._workers[wid].get("status") == "running":
                await self.stop(wid)
