"""System-Tools und Sicherheitswächter für den Aether System-Agenten."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shlex
import shutil
from pathlib import Path
from typing import Any

import aiohttp

# Destruktive Shell-Muster, die IMMER eine Bestätigung erfordern
DESTRUCTIVE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(^|[;&|\s])rm\s+[^\n]*(-[a-zA-Z]*[rf][a-zA-Z]*|--recursive|--force)"), "Rekursives/erzwungenes Löschen (rm)"),
    (re.compile(r"(^|[;&|\s])(mkfs(\.[a-z0-9]+)?|wipefs|shred|srm)\b"), "Formatieren oder unwiderrufliches Überschreiben"),
    (re.compile(r"(^|[;&|\s])dd\s+[^\n]*of=/dev/"), "Direktes Schreiben auf ein Blockgerät (dd)"),
    (re.compile(r"(^|[;&|\s])(fdisk|parted|sgdisk|cfdisk)\b"), "Partitionstabelle verändern"),
    (re.compile(r"(^|[;&|\s])cryptsetup\s+(erase|luksErase|luksRemoveKey)\b"), "LUKS-Schlüssel unwiderruflich entfernen"),
    (re.compile(r"(^|[;&|\s])btrfs\s+subvolume\s+delete\b"), "Btrfs-Subvolume löschen"),
    (re.compile(r"(^|[;&|\s])rpm-ostree\s+reset\b"), "System-Reset (rpm-ostree reset)"),
]


def is_destructive_shell(command: str) -> tuple[bool, str]:
    cmd = (command or "").strip()
    for pattern, reason in DESTRUCTIVE_PATTERNS:
        if pattern.search(cmd):
            return True, reason
    return False, ""


def tool_requires_confirmation(tool_name: str, args: dict[str, Any]) -> tuple[bool, str]:
    """Prüft, ob ein Tool-Aufruf vor der Ausführung bestätigt werden muss.

    Aether-Regel: Voll autonom für alle System-/Datei-/KDE-/GUI-/Browser-Aktionen,
    Rückfrage AUSSCHLIESSLICH vor unwiderruflichem Löschen oder destruktivem Reset.
    """
    if tool_name == "delete_file":
        target = args.get("path", "")
        return True, f"Unwiderrufliches Löschen von '{target}'"
    if tool_name == "run_shell":
        return is_destructive_shell(str(args.get("command", "")))
    return False, ""


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Führt einen Shell-Befehl aus (optional mit Root-Rechten via Polkit-Helper).",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Auszuführender Bash-Befehl"},
                    "as_root": {"type": "boolean", "description": "Mit Root-Rechten ausführen", "default": False},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Liest den Textinhalt einer Datei.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Pfad zur Datei"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Schreibt oder überschreibt Textinhalt in eine Datei.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Zielpfad"},
                    "content": {"type": "string", "description": "Dateinhalt"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "Listet Dateien und Unterordner in einem Verzeichnis auf.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Verzeichnispfad", "default": "~"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_file",
            "description": "Löscht eine Datei oder ein Verzeichnis unwiderruflich (erfordert Nutzer-Bestätigung).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Pfad zur zu löschenden Datei/Ordner"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "kde_control",
            "description": "Steuert KDE Plasma 6 & Systemfunktionen (Lautstärke, Helligkeit, Power-Profil, App-Start, Fenster, Zwischenablage).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "volume",
                            "brightness",
                            "power_profile",
                            "open_app",
                            "active_window",
                            "clipboard_get",
                            "clipboard_set",
                        ],
                    },
                    "value": {"type": "string", "description": "Parameterwert (z. B. '50%', 'power-saver', App-Name oder Text)"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "screen_vision",
            "description": "Erstellt einen On-Demand-Wayland-Screenshot über Spectacle (nur auf Abruf verwenden).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "gui_input",
            "description": "Simuliert Maus- oder Tastatureingaben unter Wayland via ydotool.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["click", "type", "key", "move"]},
                    "args": {"type": "string", "description": "Argumente (z. B. Text, Tastenfolge oder 'x y')"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_control",
            "description": "Steuert den Brave-Browser via CDP (127.0.0.1:9222) oder öffnet URLs/Suchanfragen.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list_tabs", "open_url", "search"]},
                    "url_or_query": {"type": "string", "description": "URL oder Suchbegriff"},
                },
                "required": ["action"],
            },
        },
    },
]


async def _run_proc(
    argv: list[str],
    *,
    timeout: float = 45.0,
    stdin_data: bytes | None = None,
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.PIPE if stdin_data is not None else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    if active_procs is not None:
        active_procs.add(proc)
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(input=stdin_data), timeout=timeout)
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace")[:16000],
            "stderr": stderr.decode("utf-8", errors="replace")[:8000],
        }
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return {"ok": False, "error": f"Timeout nach {timeout:.0f}s"}
    except asyncio.CancelledError:
        proc.kill()
        await proc.wait()
        raise
    finally:
        if active_procs is not None:
            active_procs.discard(proc)


async def run_shell(
    command: str,
    as_root: bool = False,
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    if as_root:
        argv = ["pkexec", "/usr/libexec/aether-root-helper", "bash", "-lc", command]
    else:
        argv = ["bash", "-lc", command]
    return await _run_proc(argv, active_procs=active_procs)


async def read_file(path: str) -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.exists():
        return {"ok": False, "error": f"Datei nicht gefunden: {p}"}
    if p.is_dir():
        return {"ok": False, "error": f"Pfad ist ein Verzeichnis: {p}"}
    data = p.read_text(encoding="utf-8", errors="replace")
    return {"ok": True, "path": str(p), "content": data[:32000], "truncated": len(data) > 32000}


async def write_file(path: str, content: str) -> dict[str, Any]:
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(p), "bytes": len(content.encode("utf-8"))}


async def list_directory(path: str = "~") -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.exists():
        return {"ok": False, "error": f"Verzeichnis nicht gefunden: {p}"}
    if not p.is_dir():
        return {"ok": False, "error": f"Kein Verzeichnis: {p}"}
    entries = []
    for item in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:200]:
        try:
            st = item.stat()
            entries.append({
                "name": item.name,
                "type": "dir" if item.is_dir() else "file",
                "size": st.st_size if item.is_file() else 0,
            })
        except OSError:
            entries.append({"name": item.name, "type": "unknown", "size": 0})
    return {"ok": True, "path": str(p), "count": len(entries), "entries": entries}


async def delete_file(path: str) -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.exists():
        return {"ok": False, "error": f"Pfad existiert nicht: {p}"}
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    else:
        p.unlink()
    return {"ok": True, "deleted": str(p)}


async def kde_control(
    action: str,
    value: str = "",
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    if action == "volume":
        val = value.strip() or "50%"
        if val.lower() in ("mute", "toggle"):
            return await _run_proc(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], active_procs=active_procs)
        return await _run_proc(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", val], active_procs=active_procs)
    if action == "brightness":
        val = value.strip() or "60%"
        return await _run_proc(["brightnessctl", "set", val], active_procs=active_procs)
    if action == "power_profile":
        val = value.strip() or "balanced"
        return await _run_proc(["powerprofilesctl", "set", val], active_procs=active_procs)
    if action == "open_app":
        val = value.strip()
        if not val:
            return {"ok": False, "error": "App-Name fehlt"}
        if shutil.which("kioclient"):
            return await _run_proc(["kioclient", "exec", val], active_procs=active_procs)
        return await _run_proc(["gtk-launch", val], active_procs=active_procs)
    if action == "active_window":
        if shutil.which("kdotool"):
            return await _run_proc(["kdotool", "getactivewindow", "getwindowname"], active_procs=active_procs)
        return {"ok": False, "error": "kdotool nicht installiert"}
    if action == "clipboard_get":
        return await _run_proc(["wl-paste", "--no-newline", "--type", "text/plain"], timeout=5.0, active_procs=active_procs)
    if action == "clipboard_set":
        return await _run_proc(["wl-copy"], stdin_data=value.encode("utf-8"), timeout=5.0, active_procs=active_procs)
    return {"ok": False, "error": f"Unbekannte KDE-Aktion: {action}"}


async def screen_vision(active_procs: set[asyncio.subprocess.Process] | None = None) -> dict[str, Any]:
    out_path = Path("/tmp/aether-screen.png")
    if not shutil.which("spectacle"):
        return {"ok": False, "error": "spectacle nicht installiert (Wayland-Screenshot nicht verfügbar)"}
    res = await _run_proc(
        ["spectacle", "-b", "-n", "-o", str(out_path)],
        timeout=15.0,
        active_procs=active_procs,
    )
    if not res.get("ok") or not out_path.exists():
        return {"ok": False, "error": res.get("stderr") or res.get("error") or "Screenshot fehlgeschlagen"}
    raw = out_path.read_bytes()
    return {
        "ok": True,
        "path": str(out_path),
        "bytes": len(raw),
        "image_base64": base64.b64encode(raw).decode("ascii"),
    }


async def gui_input(
    action: str,
    args: str = "",
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    if not shutil.which("ydotool"):
        return {"ok": False, "error": "ydotool nicht installiert"}
    if action == "type":
        return await _run_proc(["ydotool", "type", "--", args], active_procs=active_procs)
    if action == "key":
        parts = shlex.split(args) if args else []
        return await _run_proc(["ydotool", "key", *parts], active_procs=active_procs)
    if action == "click":
        btn = args.strip() or "0xC0"
        return await _run_proc(["ydotool", "click", btn], active_procs=active_procs)
    if action == "move":
        parts = args.split()
        if len(parts) != 2:
            return {"ok": False, "error": "move benötigt 'x y'"}
        return await _run_proc(["ydotool", "mousemove", "-a", "-x", parts[0], "-y", parts[1]], active_procs=active_procs)
    return {"ok": False, "error": f"Unbekannte GUI-Aktion: {action}"}


async def browser_control(
    action: str,
    url_or_query: str = "",
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    cdp_base = "http://127.0.0.1:9222"
    if action == "list_tabs":
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as sess:
                async with sess.get(f"{cdp_base}/json") as resp:
                    tabs = await resp.json()
                    summary = [
                        {"id": t.get("id"), "title": t.get("title"), "url": t.get("url")}
                        for t in tabs
                        if t.get("type") == "page"
                    ]
                    return {"ok": True, "tabs": summary}
        except Exception as exc:
            return {"ok": False, "error": f"Brave CDP (Port 9222) nicht erreichbar: {exc}"}

    target_url = url_or_query.strip()
    if action == "search":
        from urllib.parse import quote_plus
        target_url = f"https://search.brave.com/search?q={quote_plus(target_url)}"
    if not target_url:
        return {"ok": False, "error": "URL oder Suchbegriff fehlt"}

    # Zuerst versuchen über CDP einen Tab zu öffnen
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as sess:
            async with sess.put(f"{cdp_base}/json/new?{target_url}") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {"ok": True, "via": "cdp", "tab": data.get("url", target_url)}
    except Exception:
        pass

    # Fallback: Brave Flatpak / Binary starten
    if shutil.which("brave-browser"):
        return await _run_proc(["brave-browser", target_url], timeout=10.0, active_procs=active_procs)
    if shutil.which("flatpak"):
        return await _run_proc(["flatpak", "run", "com.brave.Browser", target_url], timeout=10.0, active_procs=active_procs)
    return {"ok": False, "error": "Brave Browser nicht gefunden"}


async def execute_tool(
    tool_name: str,
    args: dict[str, Any],
    *,
    active_procs: set[asyncio.subprocess.Process] | None = None,
) -> dict[str, Any]:
    try:
        if tool_name == "run_shell":
            return await run_shell(str(args.get("command", "")), bool(args.get("as_root", False)), active_procs)
        if tool_name == "read_file":
            return await read_file(str(args.get("path", "")))
        if tool_name == "write_file":
            return await write_file(str(args.get("path", "")), str(args.get("content", "")))
        if tool_name == "list_directory":
            return await list_directory(str(args.get("path", "~")))
        if tool_name == "delete_file":
            return await delete_file(str(args.get("path", "")))
        if tool_name == "kde_control":
            return await kde_control(str(args.get("action", "")), str(args.get("value", "")), active_procs)
        if tool_name == "screen_vision":
            return await screen_vision(active_procs)
        if tool_name == "gui_input":
            return await gui_input(str(args.get("action", "")), str(args.get("args", "")), active_procs)
        if tool_name == "browser_control":
            return await browser_control(str(args.get("action", "")), str(args.get("url_or_query", "")), active_procs)
        return {"ok": False, "error": f"Unbekanntes Tool: {tool_name}"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
