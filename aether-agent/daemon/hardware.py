"""Hardware- & Modell-Cockpit (GPU-Status, AC/Akku, On-Demand llama-server, lokale GGUFs)."""

from __future__ import annotations

import asyncio
import glob
import os
import shutil
import socket
from pathlib import Path
from typing import Any


def _detect_power_source() -> dict[str, Any]:
    ac_online: bool | None = None
    battery_pct: int | None = None
    for online_path in glob.glob("/sys/class/power_supply/A*/online"):
        try:
            ac_online = Path(online_path).read_text(encoding="utf-8").strip() == "1"
            break
        except OSError:
            pass
    for cap_path in glob.glob("/sys/class/power_supply/BAT*/capacity"):
        try:
            battery_pct = int(Path(cap_path).read_text(encoding="utf-8").strip())
            break
        except (OSError, ValueError):
            pass
    return {
        "source": "ac" if ac_online is True else ("battery" if ac_online is False else "unknown"),
        "battery_percent": battery_pct,
    }


def _probe_port(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return True
    except OSError:
        return False


def _scan_gguf_models() -> list[dict[str, Any]]:
    search_dirs = [
        Path("/var/lib/aether/models"),
        Path.home() / ".local" / "share" / "aether-agent" / "models",
        Path.home() / "Models",
    ]
    found: list[dict[str, Any]] = []
    for d in search_dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.gguf")):
            try:
                size_mb = round(p.stat().st_size / (1024 * 1024), 1)
                found.append({"name": p.name, "path": str(p), "size_mb": size_mb})
            except OSError:
                continue
    return found


async def _detect_gpu() -> dict[str, Any]:
    if shutil.which("nvidia-smi"):
        try:
            proc = await asyncio.create_subprocess_exec(
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,power.draw",
                "--format=csv,noheader,nounits",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=2.5)
            if proc.returncode == 0 and out.strip():
                parts = [x.strip() for x in out.decode("utf-8", errors="replace").splitlines()[0].split(",")]
                return {
                    "dgpu": parts[0] if len(parts) > 0 else "NVIDIA RTX 3070 Laptop GPU",
                    "vram_used_mb": parts[1] if len(parts) > 1 else "0",
                    "vram_total_mb": parts[2] if len(parts) > 2 else "8192",
                    "power_w": parts[3] if len(parts) > 3 else "0",
                    "igpu": "Intel UHD Graphics (i7-10875H)",
                    "rtd3_state": "active",
                }
        except Exception:
            pass
    return {
        "dgpu": "NVIDIA RTX 3070 Laptop GPU (RTD3 Tiefschlaf / 0 VRAM)",
        "vram_used_mb": "0",
        "vram_total_mb": "8192",
        "power_w": "0",
        "igpu": "Intel UHD Graphics (Desktop aktiv)",
        "rtd3_state": "suspended",
    }


async def get_hardware_status(cfg: dict[str, Any]) -> dict[str, Any]:
    gpu = await _detect_gpu()
    power = _detect_power_source()
    llama_running = _probe_port("127.0.0.1", 11435)
    models = _scan_gguf_models()
    return {
        "ok": True,
        "gpu": gpu,
        "power": power,
        "llama_server": {
            "status": "running" if llama_running else "on_demand_idle",
            "endpoint": cfg.get("local_url", "http://127.0.0.1:11435/v1"),
            "active_model": cfg.get("local_model", "local-model"),
        },
        "local_models": models,
        "cloud": {
            "base_url": cfg.get("cloud_base_url", "https://api.openai.com/v1"),
            "model": cfg.get("cloud_model", "gpt-4o-mini"),
            "configured": bool(cfg.get("cloud_api_key")),
        },
    }


async def control_llama(action: str) -> dict[str, Any]:
    if action not in ("start", "stop"):
        return {"ok": False, "error": "Ungültige Aktion"}
    if not shutil.which("systemctl"):
        return {"ok": False, "error": "systemctl nicht verfügbar"}
    argv = ["pkexec", "/usr/libexec/aether-root-helper", "systemctl", action, "llama-server.service"]
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=15)
        return {
            "ok": proc.returncode == 0,
            "action": action,
            "stdout": out.decode("utf-8", errors="replace").strip(),
            "stderr": err.decode("utf-8", errors="replace").strip(),
        }
    except Exception as exc:
        return {"ok": False, "action": action, "error": str(exc)}
