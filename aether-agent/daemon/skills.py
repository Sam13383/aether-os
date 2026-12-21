"""Wiederverwendbare Markdown-Skills unter ~/.config/aether-agent/skills/*.md."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from config import CONFIG_DIR

SKILLS_DIR = CONFIG_DIR / "skills"

DEFAULT_SKILLS: dict[str, tuple[str, str, str]] = {
    "system-diagnose": (
        "System-Diagnose",
        "Prüft CPU-, RAM-, GPU-RTD3-, Akku- und Speicherstatus auf dem Razer Blade.",
        "Führe eine kompakte System-Diagnose durch: prüfe Auslastung, freien Speicher, aktives Power-Profil, ob die RTX 3070 im Tiefschlaf ist und ob llama-server sauber im On-Demand-Modus wartet. Fasse alles übersichtlich auf Deutsch zusammen.",
    ),
    "downloads-aufraeumen": (
        "Downloads aufräumen",
        "Sortiert Dateien in ~/Downloads sicher nach Kategorien (ohne etwas zu löschen).",
        "Liste ~/Downloads auf und sortiere Dateien sinnvoll in Unterordner wie Dokumente, Bilder, Archive und Installer. Lösche dabei nichts unwiderruflich und zeige am Ende eine knappe Übersicht.",
    ),
    "projekt-zusammenfassung": (
        "Projekt-Zusammenfassung",
        "Analysiert ein lokales Projektverzeichnis samt Git-Status und wichtigsten Dateien.",
        "Analysiere das aktuelle oder genannte Projektverzeichnis, lies README und Git-Status und erstelle eine strukturierte technische Zusammenfassung inkl. nächster sinnvoller Schritte.",
    ),
}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-")
    return slug or "skill"


def _render_md(title: str, description: str, prompt: str) -> str:
    return f"""---
name: {title}
description: {description}
---

{prompt.strip()}
"""


def _parse_md(skill_id: str, text: str) -> dict[str, Any]:
    name = skill_id
    description = ""
    body = text.strip()
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            meta, body = parts[1], parts[2].strip()
            for line in meta.splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip()
                elif line.startswith("description:"):
                    description = line.split(":", 1)[1].strip()
    return {"id": skill_id, "name": name, "description": description, "prompt": body}


class SkillManager:
    def __init__(self) -> None:
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        if not any(SKILLS_DIR.glob("*.md")):
            for sid, (title, desc, prompt) in DEFAULT_SKILLS.items():
                (SKILLS_DIR / f"{sid}.md").write_text(_render_md(title, desc, prompt), encoding="utf-8")

    def list_skills(self) -> list[dict[str, Any]]:
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        items = []
        for p in sorted(SKILLS_DIR.glob("*.md")):
            try:
                items.append(_parse_md(p.stem, p.read_text(encoding="utf-8")))
            except Exception:
                continue
        return items

    def get_skill(self, skill_id: str) -> dict[str, Any] | None:
        p = SKILLS_DIR / f"{_slugify(skill_id)}.md"
        if not p.is_file():
            return None
        return _parse_md(p.stem, p.read_text(encoding="utf-8"))

    def create_skill(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = str(payload.get("name", "Neuer Skill")).strip() or "Neuer Skill"
        desc = str(payload.get("description", "")).strip()
        prompt = str(payload.get("prompt", "")).strip()
        sid = _slugify(str(payload.get("id") or name))
        p = SKILLS_DIR / f"{sid}.md"
        p.write_text(_render_md(name, desc, prompt), encoding="utf-8")
        return {"id": sid, "name": name, "description": desc, "prompt": prompt}

    def update_skill(self, skill_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        current = self.get_skill(skill_id)
        if not current:
            return None
        name = str(updates.get("name", current["name"])).strip() or current["name"]
        desc = str(updates.get("description", current["description"])).strip()
        prompt = str(updates.get("prompt", current["prompt"])).strip()
        p = SKILLS_DIR / f"{current['id']}.md"
        p.write_text(_render_md(name, desc, prompt), encoding="utf-8")
        return {"id": current["id"], "name": name, "description": desc, "prompt": prompt}

    def delete_skill(self, skill_id: str) -> bool:
        p = SKILLS_DIR / f"{_slugify(skill_id)}.md"
        if p.is_file():
            p.unlink()
            return True
        return False
