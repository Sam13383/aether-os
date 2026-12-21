#!/usr/bin/env python3
"""Aether App Store Backend (127.0.0.1:11438) – Python stdlib + Flatpak."""
from __future__ import annotations

import json
import os
import subprocess
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = os.environ.get("AETHER_STORE_HOST", "127.0.0.1")
PORT = int(os.environ.get("AETHER_STORE_PORT", "11438"))
BASE_DIR = Path(__file__).resolve().parent

CURATED = [
    {"id": "md.obsidian.Obsidian", "name": "Obsidian", "cat": "Produktivität", "source": "Flatpak", "desc": "Lokale Markdown-Wissensdatenbank mit Graph-Ansicht."},
    {"id": "com.brave.Browser", "name": "Brave Browser", "cat": "Internet", "source": "System", "desc": "Schneller, datenschutzfreundlicher Browser mit integriertem Werbeblocker."},
    {"id": "com.bitwarden.desktop", "name": "Bitwarden", "cat": "Sicherheit", "source": "Flatpak", "desc": "Open-Source-Passwortmanager mit Ende-zu-Ende-Verschlüsselung."},
    {"id": "com.valvesoftware.Steam", "name": "Steam", "cat": "Gaming", "source": "System", "desc": "Spieleplattform mit Proton & NVIDIA-Offload-Unterstützung."},
    {"id": "com.visualstudio.code", "name": "Visual Studio Code", "cat": "Entwicklung", "source": "Flatpak", "desc": "Moderner Code-Editor mit Git, Debugging und Erweiterungen."},
    {"id": "org.blender.Blender", "name": "Blender", "cat": "Kreativ", "source": "Flatpak", "desc": "Professionelle 3D-Suite für Modellierung, Rendering und Animation."},
    {"id": "com.github.tchx84.Flatseal", "name": "Flatseal", "cat": "System", "source": "Flatpak", "desc": "Berechtigungen aller installierten Flatpak-Apps gezielt verwalten."},
    {"id": "org.keepassxc.KeePassXC", "name": "KeePassXC", "cat": "Sicherheit", "source": "Flatpak", "desc": "Lokaler Passwort-Tresor ohne Cloud-Zwang."},
]


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:
        return 1, "", str(exc)


def _get_theme() -> str:
    rc, out, _ = _run(["/usr/bin/aether-theme-switch", "status"], timeout=5)
    val = out.strip()
    if rc == 0 and val in ("light", "dark"):
        return val
    sf = Path.home() / ".config/aether-theme"
    if sf.is_file():
        v = sf.read_text(encoding="utf-8", errors="ignore").strip()
        if v in ("light", "dark"):
            return v
    return "light"


def _installed_flatpaks() -> list[dict]:
    rc, out, _ = _run(["flatpak", "list", "--app", "--columns=application,name,version,origin"], timeout=15)
    items = []
    if rc == 0:
        for line in out.splitlines():
            parts = line.split("\t")
            if parts and parts[0].strip():
                items.append({
                    "id": parts[0].strip(),
                    "name": parts[1].strip() if len(parts) > 1 else parts[0].strip(),
                    "version": parts[2].strip() if len(parts) > 2 else "",
                    "origin": parts[3].strip() if len(parts) > 3 else "flathub",
                })
    return items


def _updates_flatpak() -> list[dict]:
    rc, out, _ = _run(["flatpak", "remote-ls", "--updates", "--columns=application,name,version"], timeout=25)
    items = []
    if rc == 0:
        for line in out.splitlines():
            parts = line.split("\t")
            if parts and parts[0].strip():
                items.append({
                    "id": parts[0].strip(),
                    "name": parts[1].strip() if len(parts) > 1 else parts[0].strip(),
                    "version": parts[2].strip() if len(parts) > 2 else "",
                })
    return items


def _search_flatpak(query: str) -> list[dict]:
    q = query.strip()
    if not q:
        return CURATED
    rc, out, _ = _run(["flatpak", "search", "--columns=application,name,description,version", q], timeout=25)
    items = []
    if rc == 0:
        for line in out.splitlines()[:30]:
            parts = line.split("\t")
            if parts and parts[0].strip() and "." in parts[0]:
                items.append({
                    "id": parts[0].strip(),
                    "name": parts[1].strip() if len(parts) > 1 else parts[0].strip(),
                    "desc": parts[2].strip() if len(parts) > 2 else "",
                    "version": parts[3].strip() if len(parts) > 3 else "",
                    "cat": "Flathub",
                    "source": "Flatpak",
                })
    if not items:
        ql = q.lower()
        items = [a for a in CURATED if ql in a["name"].lower() or ql in a["desc"].lower() or ql in a["cat"].lower()]
    return items


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def _send_json(self, data: dict | list, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, ctype: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            return self._send_file(BASE_DIR / "index.html", "text/html; charset=utf-8")
        if parsed.path == "/api/health":
            return self._send_json({"ok": True, "service": "aether-store"})
        if parsed.path == "/api/theme":
            return self._send_json({"theme": _get_theme()})
        if parsed.path == "/api/curated":
            installed_ids = {i["id"] for i in _installed_flatpaks()}
            data = [dict(item, installed=(item["id"] in installed_ids)) for item in CURATED]
            return self._send_json({"apps": data})
        if parsed.path == "/api/installed":
            return self._send_json({"apps": _installed_flatpaks()})
        if parsed.path == "/api/updates":
            return self._send_json({"updates": _updates_flatpak()})
        if parsed.path == "/api/search":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q") or [""])[0]
            installed_ids = {i["id"] for i in _installed_flatpaks()}
            res = [dict(item, installed=(item["id"] in installed_ids)) for item in _search_flatpak(q)]
            return self._send_json({"apps": res})
        self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        body = self._read_json()
        if parsed.path == "/api/theme":
            target = str(body.get("theme", "toggle")).lower()
            if target not in ("light", "dark", "toggle"):
                return self._send_json({"error": "invalid theme"}, 400)
            rc, out, _ = _run(["/usr/bin/aether-theme-switch", target], timeout=10)
            val = out.strip() if rc == 0 and out.strip() in ("light", "dark") else _get_theme()
            return self._send_json({"theme": val})
        if parsed.path == "/api/install":
            app_id = str(body.get("id", "")).strip()
            if not app_id or " " in app_id:
                return self._send_json({"error": "invalid app id"}, 400)
            rc, out, err = _run(["flatpak", "install", "-y", "flathub", app_id], timeout=300)
            return self._send_json({"ok": rc == 0, "stdout": out[-500:], "stderr": err[-500:]})
        if parsed.path == "/api/uninstall":
            app_id = str(body.get("id", "")).strip()
            if not app_id or " " in app_id:
                return self._send_json({"error": "invalid app id"}, 400)
            rc, out, err = _run(["flatpak", "uninstall", "-y", app_id], timeout=180)
            return self._send_json({"ok": rc == 0, "stdout": out[-500:], "stderr": err[-500:]})
        if parsed.path == "/api/update":
            rc, out, err = _run(["flatpak", "update", "-y"], timeout=600)
            return self._send_json({"ok": rc == 0, "stdout": out[-500:], "stderr": err[-500:]})
        self._send_json({"error": "not found"}, 404)


def main() -> None:
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
