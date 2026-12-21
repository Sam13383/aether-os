# Aether OS (Phase 1 – BlueBuild-Grundgerüst)

**Aether OS** ist ein minimalistisches, rein monochromes und flach-mattes KDE-Plasma-6-Derivat auf Basis von **Bazzite** (`ghcr.io/ublue-os/bazzite-nvidia-open:stable`), optimiert für das **Razer Blade 15 Advanced** (Intel Core i7-10875H, 16 GB RAM, NVIDIA RTX 3070 Laptop GPU 8 GB) und tief integriert mit einem lokalen/hybriden System-AI-Agenten.

---

## Was in Phase 1 enthalten ist

| Bereich | Umsetzung in diesem Repository |
| :--- | :--- |
| **Basis-Image** | `ghcr.io/ublue-os/bazzite-nvidia-open:stable` (reiner KDE-Desktop ohne Gaming-Mode-UI) |
| **Build-Pipeline** | `.github/workflows/build.yml` – täglicher & Push-basierter OCI-Build auf `ghcr.io` mit Cosign-Signierung |
| **VM-Test-ISO** | `.github/workflows/build-iso.yml` – manueller Workflow (`workflow_dispatch`) für eine bootbare ISO-Datei |
| **Browser (Brave)** | Vorinstalliert als System-Flatpak inkl. Managed Policy (`/etc/brave/policies/managed/policies.json`: Rewards, Wallet, News, Talk, Leo AI, VPN, Playlist, P3A & Telemetrie deaktiviert) + Flatpak-Override |
| **Standard-Apps** | Steam (aus Bazzite), Brave, Bitwarden, KeePassXC, Flatseal, Polychromatic |
| **Systempakete** | `ydotool`, `wl-clipboard`, `python3-dbus` (Vorbereitung für den System-Agenten) |
| **Netzwerk & Datenschutz** | DNS-over-TLS mit Quad9 (`10-aether-dot.conf`, Modus `opportunistic` für Captive-Portal-Kompatibilität) & KDE-Telemetrie aus (`kuserfeedbackrc`) |
| **Laptop-Akku & GPU** | NVIDIA RTD3-Tiefschlaf (`NVreg_DynamicPowerManagement=0x02`) + automatische udev-Power-Hooks (`aether-power-switch`: Power-Profile, 60 Hz im Akkubetrieb, automatischer `llama-server`-Stopp auf Akku) |
| **Lokale KI (On-Demand)** | `llama-server.socket` auf `127.0.0.1:11435` (startet nur auf Abruf – **0 VRAM** und schlafende RTX 3070 beim Booten) |

> **Hinweis zu OpenRazer auf Bazzite:** Bazzite bringt den `kmod-openrazer`-Kerneltreiber bereits im Basis-Image mit. Das Paket `openrazer-meta` (DKMS) wird bewusst **nicht** über `dnf` gelayert, da DKMS-Skripte auf Fedora Atomic fehlschlagen. **Polychromatic** ist als System-Flatpak enthalten; nach dem ersten Start auf dem Razer Blade aktivierst du den Userspace-Daemon einfach per `ujust install-openrazer`.

---

## Schnellstart: Auf GitHub pushen & erstes Image bauen

### 1. Neues GitHub-Repository anlegen
Erstelle auf GitHub ein neues Repository namens `aether-os` (z. B. `https://github.com/<dein-username>/aether-os`).

### 2. Cosign-Signaturschlüssel erzeugen
BlueBuild signiert dein OCI-Image mit **cosign**. Am einfachsten erzeugst du das Schlüsselpaar lokal mit der BlueBuild-CLI (oder direkt mit `cosign generate-key-pair`):

```bash
# Option A: Mit BlueBuild CLI (empfohlen)
bluebuild generate-signing-key

# Option B: Direkt mit cosign
cosign generate-key-pair
```

Danach:
1. Den öffentlichen Schlüssel `cosign.pub` im Repository-Root speichern und committen.
2. Den gesamten Inhalt von `cosign.key` (**niemals committen!**) in deinem GitHub-Repository unter **Settings → Secrets and variables → Actions → New repository secret** als Secret mit dem Namen `SIGNING_SECRET` hinterlegen.
3. Unter **Settings → Actions → General → Workflow permissions** sicherstellen, dass **Read and write permissions** aktiv ist.

### 3. Code pushen & ersten Build starten
```bash
cd aether-os
git remote add origin https://github.com/<dein-username>/aether-os.git
git push -u origin main
```

Der Workflow **Build Aether OS Image** startet automatisch und veröffentlicht dein signiertes Image unter:
`ghcr.io/<dein-username>/aether-os:latest`

*(Falls das Paket auf GitHub zunächst privat ist, unter GitHub → Packages → `aether-os` → Package settings auf **Public** stellen, damit `bluebuild generate-iso` und `rpm-ostree` ohne Login darauf zugreifen können.)*

---

## Bootbare VM-Test-ISO erzeugen

Sobald der erste Image-Build grün ist, hast du zwei Möglichkeiten:

1. **Direkt über GitHub Actions (empfohlen):**
   - Im Repository auf **Actions → Build Aether OS VM Test ISO → Run workflow** klicken.
   - Nach Abschluss das Artefakt `aether-os-iso-latest` herunterladen und in QEMU/KVM, GNOME Boxes oder VirtualBox booten.
2. **Lokal per BlueBuild CLI:**
   ```bash
   sudo bluebuild generate-iso --iso-name aether-os.iso image ghcr.io/<dein-username>/aether-os:latest
   ```

*(Bei der Installation später auf dem Razer Blade wird im Installer LUKS2-Vollverschlüsselung aktiviert und anschließend per `systemd-cryptenroll --tpm2-device=auto --tpm2-with-pin=yes` TPM2 + PIN eingerichtet.)*

---

## Ausblick auf die nächsten Phasen

- **Phase 2 – System-AI-Agent & On-Demand-Runtime:** Integration von `llama-server`, lokalem Whisper (Push-to-Talk), Hybrid-Router (lokal + OpenAI-kompatible Cloud-APIs), Polkit-Helper und Live-Kontext-Daemon.
- **Phase 3 – Monochromes Design-System & Rust/Tauri-UI:** Kompakte flach-matte Plasma-6-Defaults (`#0A0A0B` bis `#F4F4F5`, monochrome Fensterpunkte links), Spotlight-Overlay (`Meta+Space`), Live-Schritt-Anzeige und der eigene **Rust-+-Tauri-File-Explorer**.
- **Phase 4 – Hardware-Feinschliff fürs Razer Blade 15:** LUKS2 + TPM2-PIN-Skript, Secure-Boot-MOK-Anleitung, finales Testen auf echter Hardware.
