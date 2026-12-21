#!/usr/bin/env python3
"""Aether Einstellungen Hub Backend (127.0.0.1:11439) – Python stdlib."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = os.environ.get("AETHER_SETTINGS_HOST", "127.0.0.1")
PORT = int(os.environ.get("AETHER_SETTINGS_PORT", "11439"))
BASE_DIR = Path(__file__).resolve().parent

ALLOWED_KCMS = {
    "kcm_networkmanagement",
    "kcm_bluetooth",
    "kcm_pulseaudio",
    "kcm_kscreen",
    "kcm_powerdevilprofilesconfig",
    "kcm_keys",
    "kcm_users",
    "kcm_firewall",
    "kcm_updates",
    "kcm_about-distro",
    "systemsettings",
}


def _run(cmd: list[str], timeout: int = 10) -> tuple[int, str, str]:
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


def _get_state() -> dict:
    theme = _get_theme()
    rc, pprof, _ = _run(["powerprofilesctl", "get"], timeout=3)
    power_profile = pprof.strip() if rc == 0 and pprof.strip() else "balanced"

    gpu = "iGPU / Standard"
    if shutil.which("nvidia-smi"):
        rc_g, out_g, _ = _run(["nvidia-smi", "--query-gpu=name,temperature.gpu", "--format=csv,noheader"], timeout=3)
        if rc_g == 0 and out_g.strip():
            gpu = out_g.strip().splitlines()[0]

    rc_l, out_l, _ = _run(["lsblk", "-no", "TYPE"], timeout=3)
    luks = "LUKS2 aktiv" if (rc_l == 0 and "crypt" in out_l) else "Standard-Partition"

    usage = shutil.disk_usage("/")
    free_gb = round(usage.free / (1024 ** 3), 1)
    total_gb = round(usage.total / (1024 ** 3), 1)

    rc_b, blur_val, _ = _run(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "blurEnabled"], timeout=3)
    blur_on = blur_val.strip().lower() != "false"

    return {
        "theme": theme,
        "powerProfile": power_profile,
        "gpu": gpu,
        "luks": luks,
        "diskFreeGb": free_gb,
        "diskTotalGb": total_gb,
        "blur": blur_on,
        "hostname": os.uname().nodename,
        "kernel": os.uname().release,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def _send_json(self, data: dict, status: int = 200) -> None:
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
            return self._send_json({"ok": True, "service": "aether-settings"})
        if parsed.path == "/api/state":
            return self._send_json(_get_state())
        self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        body = self._read_json()

        if parsed.path == "/api/theme":
            target = str(body.get("theme", "light")).lower()
            if target not in ("light", "dark", "toggle"):
                return self._send_json({"error": "invalid theme"}, 400)
            rc, out, _ = _run(["/usr/bin/aether-theme-switch", target], timeout=10)
            val = out.strip() if rc == 0 and out.strip() in ("light", "dark") else _get_theme()
            return self._send_json({"ok": True, "theme": val})

        if parsed.path == "/api/accent":
            rgb = str(body.get("rgb", "37,99,235")).strip()
            parts = rgb.split(",")
            if len(parts) != 3 or not all(p.strip().isdigit() and 0 <= int(p.strip()) <= 255 for p in parts):
                return self._send_json({"error": "invalid rgb"}, 400)
            clean_rgb = ",".join(str(int(p.strip())) for p in parts)
            _run(["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "AccentColor", clean_rgb])
            _run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])
            return self._send_json({"ok": True, "rgb": clean_rgb})

        if parsed.path == "/api/blur":
            enabled = bool(body.get("enabled", True))
            val = "true" if enabled else "false"
            _run(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "blurEnabled", val])
            _run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])
            return self._send_json({"ok": True, "blur": enabled})

        if parsed.path == "/api/power":
            profile = str(body.get("profile", "balanced")).strip()
            if profile not in ("power-saver", "balanced", "performance"):
                return self._send_json({"error": "invalid profile"}, 400)
            rc, _, err = _run(["powerprofilesctl", "set", profile], timeout=5)
            return self._send_json({"ok": rc == 0, "profile": profile, "stderr": err})

        if parsed.path == "/api/kcm":
            mod = str(body.get("module", "")).strip()
            if mod not in ALLOWED_KCMS:
                return self._send_json({"error": "invalid module"}, 400)
            cmd = ["systemsettings"] if mod == "systemsettings" else ["kcmshell6", mod]
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return self._send_json({"ok": True, "module": mod})
            except Exception as exc:
                return self._send_json({"ok": False, "error": str(exc)}, 500)

        self._send_json({"error": "not found"}, 404)


def main() -> None:
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
