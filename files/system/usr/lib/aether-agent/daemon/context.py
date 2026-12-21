"""Leichtgewichtiger Live-Kontext-Tracker (Fenstertitel & Zwischenablage, 0 GPU-Last, keine Screenshots)."""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable


class ContextTracker:
    def __init__(self, on_change: Callable[[dict[str, Any]], Awaitable[None]] | None = None) -> None:
        self._on_change = on_change
        self._task: asyncio.Task[None] | None = None
        self.snapshot: dict[str, Any] = {
            "active_window": "",
            "clipboard_preview": "",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "screen_vision_mode": "on_demand",
        }

    async def _read_cmd(self, argv: list[str], timeout: float = 1.5) -> str:
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            if proc.returncode == 0:
                return out.decode("utf-8", errors="replace").strip()
        except Exception:
            pass
        return ""

    async def poll_once(self) -> dict[str, Any]:
        window = ""
        if shutil.which("kdotool"):
            window = await self._read_cmd(["kdotool", "getactivewindow", "getwindowname"])
        elif shutil.which("xdotool"):
            window = await self._read_cmd(["xdotool", "getactivewindow", "getwindowname"])

        clipboard = ""
        if shutil.which("wl-paste"):
            clipboard = await self._read_cmd(["wl-paste", "--no-newline", "--type", "text/plain"])

        clipboard_preview = clipboard.replace("\n", " ").strip()[:160]
        changed = (
            window != self.snapshot["active_window"]
            or clipboard_preview != self.snapshot["clipboard_preview"]
        )
        self.snapshot = {
            "active_window": window,
            "clipboard_preview": clipboard_preview,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "screen_vision_mode": "on_demand",
        }
        if changed and self._on_change is not None:
            await self._on_change(self.snapshot)
        return self.snapshot

    async def _loop(self, interval: float = 2.5) -> None:
        while True:
            try:
                await self.poll_once()
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(interval)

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
