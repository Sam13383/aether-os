# Aether OS (Phasen 1–4: Komplettes OS, KDE-Monochrom, System-AI-Agent & Rust-File-Explorer)

**Aether OS** ist ein minimalistisches, rein monochromes und flach-mattes KDE-Plasma-6-Derivat auf Basis von **Bazzite** (`ghcr.io/ublue-os/bazzite-nvidia-open:stable`), optimiert für das **Razer Blade 15 Advanced** (Intel Core i7-10875H, 16 GB RAM, NVIDIA RTX 3070 Laptop GPU 8 GB) und tief integriert mit einem autonomen System-AI-Agenten.

---

## Enthaltene Bausteine (Phasen 1–3)

### Phase 1 – BlueBuild-Fundament, Privacy, Power & On-Demand-KI
| Bereich | Umsetzung |
| :--- | :--- |
| **Basis-Image** | `ghcr.io/ublue-os/bazzite-nvidia-open:stable` (reiner KDE-Desktop ohne Gaming-Mode-UI) |
| **Build & VM-ISO** | `.github/workflows/build.yml` (signiertes OCI-Image auf `ghcr.io`) & `.github/workflows/build-iso.yml` (bootbare VM-Test-ISO) |
| **Brave & Privacy** | Managed Policy (Rewards, Wallet, News, Talk, Leo AI, VPN, P3A & Telemetrie aus), DNS-over-TLS (`10-aether-dot.conf`), KDE-Telemetrie aus |
| **Razer Blade Power** | NVIDIA RTD3-Tiefschlaf (`0x02`), automatische AC-/Akku-Hooks (`aether-power-switch`: 60 Hz, `power-saver`, Stopp von `llama-server` auf Akku) |
| **Lokale KI** | `llama-server.socket` auf `127.0.0.1:11435` (reiner On-Demand-Start, **0 VRAM** im Leerlauf) |

### Phase 2 – KDE Plasma 6 Monochrom-Defaults & LUKS2/TPM2-Helper
| Datei | Funktion |
| :--- | :--- |
| `usr/share/color-schemes/AetherMonochrome.colors` | Reines Monochrom-Schema (`#0A0A0B`, `#121214`, `#18181B`, `#26262A`, `#F4F4F5`, `#8E8E93`) |
| `etc/xdg/kdeglobals` & `etc/xdg/kwinrc` | Flach & matt (Blur/Transparenz/Wobbly deaktiviert), monochrome Fensterbuttons links (`ButtonsOnLeft=XIA`, `ButtonsOnRight=`) |
| `usr/libexec/aether-apply-layout` | Einmaliges First-Login-Setup: dauerhaft sichtbare 26px Top-Bar, dauerhaft sichtbares Floating-Dock (ohne Textlabels), mattes Wallpaper & `Meta+Space`-Shortcut |
| `usr/local/bin/aether-setup-tpm2` | Interaktiver deutscher Assistent für LUKS2-Recovery-Key + TPM2-PIN-Unlock (`PCR 7`, Dual-Boot-kompatibel) |

### Phase 3 – Aether System-Agent-Daemon & Eigene Monochrom-UI (Tauri v2 + Rust)
| Komponente | Details |
| :--- | :--- |
| **Daemon** (`aether-agent/daemon/`, installiert unter `/usr/lib/aether-agent/daemon/`) | Async Python-Server (`aiohttp`) auf `127.0.0.1:11436` mit HTTP-API, WebSocket-Live-Streaming (`/ws`), Hybrid-Router (lokales `llama-server` + beliebige OpenAI-kompatible Cloud-API), Push-to-Talk (`whisper.cpp`), Live-Kontext (Fenstertitel & Zwischenablage, Screen-Vision streng on-demand) und Hintergrund-Routinen-Engine |
| **Sicherheitswächter** | Voll autonom für System-, Datei-, KDE-, GUI- & Brave-Aktionen; zwingende Inline-Bestätigung **nur** vor unwiderruflichem Löschen (`delete_file`, `rm -rf`, `mkfs`, `dd of=/dev/`, `wipefs`, `shred`) + sofortiger 1-Klick-**Stopp**-Button |
| **System-Integration** | `50-aether-agent.rules` (Polkit), `/usr/libexec/aether-root-helper`, `aether-agent-daemon.service` (User-Unit) |
| **Eigene UI** (`aether-agent/ui/`) | Kompaktes rahmenloses Overlay (`Meta+Space`) + erweiterbarer Side-Drawer (**Chat**, **Routinen**, **Kontext**, **Einstellungen**) in Tauri v2 + Rust + direkt vom Daemon auslieferbarem Monochrom-Frontend |

---


### Dual-Mode: Kompaktes Overlay (`Meta+Space`) & Aether Agent Harness App (Dock)
- **Schnell-Overlay (`Meta+Space` / `/usr/local/bin/aether-agent-toggle`):** Kompaktes Spotlight-Overlay (`/?mode=overlay`) für blitzschnelle Befehle, Push-to-Talk und Live-Schritte.
- **Eigenständige Harness Desktop-App (im Floating Dock angepinnt / `/usr/bin/aether-agent-app`):** Ruhige, Codex-inspirierte Monochrom-Workbench (`/?mode=app`) mit Multi-Session-Threads, aufklappbaren Inline-Tool-Step-Karten, Subagents/Background-Workern, MCP-Server-Manager (`stdio`/`http`/`sse`), Markdown-Skills, dauerhaftem Memory-Store, Audit-Log & Löschschutz, Hardware-/GPU-Cockpit (RTD3, `llama-server` On-Demand) und optionalem rechtem Inspektor-Drawer.


### Phase 4 – Aether Files (Ultraschneller Rust + Tauri v2 Dateimanager)
| Komponente | Details |
| :--- | :--- |
| **Rust-Core** (`aether-files/core/`) | Reiner `std`-Rust-Dateisystem-Engine & lokaler HTTP-Server (`127.0.0.1:11437`, 0 externe Crates, ~567 KB Release-Binary): blitzschnelles Listing mit Ordner-zuerst-Sortierung, rekursive Fuzzy-Suche, Ordner erstellen, Umbenennen, Kopieren, Verschieben, Papierkorb (`~/.local/share/Trash`), Löschschutz (`confirm: true`), Text-/Code-/Bild-Schnellvorschau & Laufwerks-Speicheranzeige |
| **Monochrom-UI & Tauri v2** (`aether-files/ui/`) | Flach-mattes Monochrom-Design (`#0A0A0B` bis `#F4F4F5`), Favoriten- & Laufwerks-Sidebar, Tabs, Breadcrumbs, `Strg+K`-Fuzzy-Suche, Listen-/Raster-Ansicht, aufklappbare Schnellvorschau und dezente Übergabe an Aether Agent |
| **KDE-Integration** | `/usr/bin/aether-files`, `aether-files.desktop` (`MimeType=inode/directory;` als Standard-Dateimanager via `xdg-mime`), eigenes monochromes SVG-Icon `aether-files.svg` und fest im Floating Dock neben Brave & Aether Agent angepinnt |

## Schnellstart: Agent-Daemon & UI lokal testen

```bash
cd aether-agent/daemon
uv run --with aiohttp python3 server.py
# UI im Browser öffnen: http://127.0.0.1:11436/
```

## Hinweis zum Tauri-Binary in GitHub Actions
Das Frontend ist sofort über den laufenden Daemon (`http://127.0.0.1:11436/`) und `/usr/local/bin/aether-agent-toggle` (mit automatischem Brave-App-Fallback) nutzbar. Um das native Rust/Tauri-Binary `aether-agent-ui` direkt ins OCI-Image zu backen, kann im BlueBuild-Workflow ein vorgeschalteter `build-agent-ui`-Job (Ubuntu + `cargo tauri build` mit `libwebkit2gtk-4.1-dev`, `libayatana-appindicator3-dev`) das fertige Binary nach `files/system/usr/local/bin/aether-agent-ui` legen.

---

## Auf GitHub pushen & VM-Test-ISO bauen
1. Repository auf GitHub: `https://github.com/Sam13383/aether-os` (OCI-Image: `ghcr.io/sam13383/aether-os:latest`).
2. `cosign.pub` committen, Inhalt von `cosign.key` als GitHub Secret `SIGNING_SECRET` hinterlegen.
3. Pushen (`git push -u origin main`) – danach unter **Actions → Build Aether OS VM ISO → Run workflow** die bootbare Test-ISO erzeugen.
