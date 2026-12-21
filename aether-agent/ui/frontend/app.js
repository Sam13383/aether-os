(() => {
  const DAEMON = window.location.port === "11436"
    ? window.location.origin
    : "http://127.0.0.1:11436";
  const WS_URL = DAEMON.replace(/^http/, "ws") + "/ws";

  const $ = (id) => document.getElementById(id);
  const state = {
    mode: "local",
    running: false,
    drawerOpen: false,
    pendingActionId: null,
    steps: new Map(),
    history: [],
    recorder: null,
    audioChunks: [],
  };

  function setRunning(running) {
    state.running = running;
    $("statusDot").classList.toggle("running", running);
    $("stateLabel").textContent = running ? "Aktiv" : "Bereit";
    $("stopBtn").classList.toggle("hidden", !running);
  }

  function updateModeUI(mode) {
    state.mode = mode;
    $("modeLabel").textContent = mode === "cloud" ? "Cloud" : "Lokal · RTX 3070";
    $("cfgMode").value = mode;
  }

  function updateContextUI(ctx) {
    const win = ctx?.active_window || "—";
    const clip = ctx?.clipboard_preview || "leer";
    $("ctxWindow").textContent = win;
    $("ctxClipboard").textContent = clip;
    $("ctxWindowFull").textContent = win;
    $("ctxClipboardFull").textContent = clip;
  }

  function renderSteps() {
    const list = $("stepsList");
    list.innerHTML = "";
    if (state.steps.size === 0) return;
    $("stepsPanel").classList.remove("hidden");
    for (const s of state.steps.values()) {
      const li = document.createElement("li");
      li.className = "step-row " + (s.status || "");
      const icon = s.status === "done" ? "✓" : s.status === "error" ? "×" : "●";
      li.innerHTML = '<span class="step-icon">' + icon + "</span><span></span>";
      li.lastChild.textContent = s.label;
      list.appendChild(li);
    }
  }

  function renderChat() {
    const box = $("chatHistory");
    if (state.history.length === 0) {
      box.innerHTML = '<div class="empty-state">Noch keine Nachrichten. Starte oben einen Befehl – Aether zeigt jeden Schritt live an.</div>';
      return;
    }
    box.innerHTML = "";
    for (const m of state.history) {
      const div = document.createElement("div");
      div.className = "chat-msg " + m.role;
      const role = document.createElement("div");
      role.className = "chat-role";
      role.textContent = m.role === "user" ? "Du" : "Aether";
      const body = document.createElement("div");
      body.textContent = m.text;
      div.appendChild(role);
      div.appendChild(body);
      box.appendChild(div);
    }
    box.scrollTop = box.scrollHeight;
  }

  async function api(path, opts = {}) {
    const res = await fetch(DAEMON + path, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    return res.json();
  }

  async function loadInitial() {
    try {
      const [status, cfg] = await Promise.all([api("/api/status"), api("/api/config")]);
      $("statusDot").classList.remove("offline");
      setRunning(status.state === "running");
      updateModeUI(cfg.mode || "local");
      updateContextUI(status.context);

      $("cfgLocalUrl").value = cfg.local_url || "http://127.0.0.1:11435/v1";
      $("cfgLocalModel").value = cfg.local_model || "local-model";
      $("cfgCloudUrl").value = cfg.cloud_base_url || "https://api.openai.com/v1";
      $("cfgCloudKey").value = "";
      $("cfgCloudKey").placeholder = cfg.has_cloud_api_key ? cfg.cloud_api_key_masked + " (gespeichert)" : "sk-...";
      $("cfgCloudModel").value = cfg.cloud_model || "gpt-4o-mini";
      $("cfgAutonomy").value = cfg.autonomy_mode || "autonomous_confirm_delete";
    } catch {
      $("statusDot").classList.add("offline");
      $("stateLabel").textContent = "Daemon offline";
    }
    await loadRoutines();
  }

  async function loadRoutines() {
    try {
      const data = await api("/api/routines");
      const list = $("routinesList");
      list.innerHTML = "";
      for (const rt of data.routines || []) {
        const li = document.createElement("li");
        li.className = "routine-item";
        li.innerHTML =
          '<div class="routine-meta">' +
          '<span class="routine-name"></span>' +
          '<span class="routine-sub"></span>' +
          "</div>" +
          '<div class="routine-actions">' +
          '<button class="pill-btn toggle-rt" type="button"></button>' +
          '<button class="pill-btn del-rt" type="button" title="Routine löschen">×</button>' +
          "</div>";
        li.querySelector(".routine-name").textContent = rt.name;
        li.querySelector(".routine-sub").textContent =
          (rt.schedule || "Alle " + rt.interval_minutes + " Min.") + " · Status: " + (rt.last_status || "bereit");
        const tBtn = li.querySelector(".toggle-rt");
        tBtn.textContent = rt.enabled ? "Aktiv" : "Pausiert";
        if (rt.enabled) tBtn.classList.add("primary-btn");
        tBtn.addEventListener("click", async () => {
          await api("/api/routines/" + encodeURIComponent(rt.id), {
            method: "PATCH",
            body: JSON.stringify({ enabled: !rt.enabled }),
          });
          await loadRoutines();
        });
        li.querySelector(".del-rt").addEventListener("click", async () => {
          await api("/api/routines/" + encodeURIComponent(rt.id), { method: "DELETE" });
          await loadRoutines();
        });
        list.appendChild(li);
      }
    } catch {
      /* Daemon offline */
    }
  }

  function connectWS() {
    const ws = new WebSocket(WS_URL);
    ws.onopen = () => $("statusDot").classList.remove("offline");
    ws.onclose = () => {
      $("statusDot").classList.add("offline");
      setTimeout(connectWS, 2500);
    };
    ws.onmessage = (ev) => {
      let msg;
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (msg.type === "context_update") {
        updateContextUI(msg.context);
      } else if (msg.type === "step") {
        setRunning(true);
        state.steps.set(msg.step_id, { label: msg.label, status: msg.status });
        renderSteps();
      } else if (msg.type === "delta") {
        const box = $("liveAnswer");
        box.classList.remove("hidden");
        box.textContent = msg.text || "";
      } else if (msg.type === "confirm_required") {
        state.pendingActionId = msg.action_id;
        $("confirmReason").textContent = msg.reason || "Unwiderruflicher Löschvorgang";
        $("confirmBar").classList.remove("hidden");
      } else if (msg.type === "done") {
        setRunning(false);
        $("confirmBar").classList.add("hidden");
        state.pendingActionId = null;
        if (msg.text) {
          const box = $("liveAnswer");
          box.classList.remove("hidden");
          box.textContent = msg.text;
          state.history.push({ role: "assistant", text: msg.text });
          renderChat();
        }
      } else if (msg.type === "stopped") {
        setRunning(false);
        $("confirmBar").classList.add("hidden");
        state.pendingActionId = null;
        state.steps.set("stopped", { label: "Vom Nutzer gestoppt", status: "error" });
        renderSteps();
      }
    };
  }

  // Events
  $("promptForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = $("promptInput").value.trim();
    if (!text) return;
    $("promptInput").value = "";
    state.steps.clear();
    $("liveAnswer").classList.add("hidden");
    $("liveAnswer").textContent = "";
    state.history.push({ role: "user", text });
    renderChat();
    setRunning(true);
    try {
      await api("/api/prompt", {
        method: "POST",
        body: JSON.stringify({ prompt: text, mode: state.mode }),
      });
    } catch (err) {
      setRunning(false);
      $("stepsPanel").classList.remove("hidden");
      $("liveAnswer").classList.remove("hidden");
      $("liveAnswer").textContent = "Daemon nicht erreichbar: " + err;
    }
  });

  $("stopBtn").addEventListener("click", async () => {
    await api("/api/stop", { method: "POST" });
  });

  $("modeToggle").addEventListener("click", async () => {
    const next = state.mode === "local" ? "cloud" : "local";
    updateModeUI(next);
    try {
      await api("/api/config", { method: "PUT", body: JSON.stringify({ mode: next }) });
    } catch {
      /* ignore */
    }
  });

  $("drawerToggle").addEventListener("click", () => {
    state.drawerOpen = !state.drawerOpen;
    $("drawer").classList.toggle("hidden", !state.drawerOpen);
    $("app").classList.toggle("drawer-open", state.drawerOpen);
    $("drawerToggle").setAttribute("aria-expanded", String(state.drawerOpen));
    if (window.__TAURI__?.core?.invoke) {
      window.__TAURI__.core.invoke("set_drawer_expanded", { expanded: state.drawerOpen }).catch(() => {});
    }
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      $("tab-" + btn.dataset.tab).classList.add("active");
    });
  });

  $("confirmApprove").addEventListener("click", async () => {
    if (!state.pendingActionId) return;
    await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), {
      method: "POST",
      body: JSON.stringify({ approved: true }),
    });
    $("confirmBar").classList.add("hidden");
    state.pendingActionId = null;
  });

  $("confirmDeny").addEventListener("click", async () => {
    if (!state.pendingActionId) return;
    await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), {
      method: "POST",
      body: JSON.stringify({ approved: false }),
    });
    $("confirmBar").classList.add("hidden");
    state.pendingActionId = null;
  });

  $("newRoutineToggle").addEventListener("click", () => {
    $("newRoutineForm").classList.toggle("hidden");
  });

  $("cancelRoutineBtn").addEventListener("click", () => {
    $("newRoutineForm").classList.add("hidden");
  });

  $("newRoutineForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await api("/api/routines", {
      method: "POST",
      body: JSON.stringify({
        name: $("rtName").value.trim(),
        prompt: $("rtPrompt").value.trim(),
        interval_minutes: Number($("rtInterval").value) || 60,
        enabled: true,
      }),
    });
    $("rtName").value = "";
    $("rtPrompt").value = "";
    $("newRoutineForm").classList.add("hidden");
    await loadRoutines();
  });

  $("visionBtn").addEventListener("click", async () => {
    const preview = $("visionPreview");
    preview.classList.remove("hidden");
    preview.textContent = "Erstelle On-Demand-Screenshot via Spectacle …";
    try {
      const res = await api("/api/screen-vision", { method: "POST" });
      if (res.ok && res.image_base64) {
        preview.innerHTML = '<img alt="Screen-Vision" src="data:image/png;base64,' + res.image_base64 + '" />';
      } else {
        preview.textContent = res.error || "Screenshot nicht verfügbar.";
      }
    } catch (err) {
      preview.textContent = "Fehler: " + err;
    }
  });

  $("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      mode: $("cfgMode").value,
      local_url: $("cfgLocalUrl").value.trim(),
      local_model: $("cfgLocalModel").value.trim(),
      cloud_base_url: $("cfgCloudUrl").value.trim(),
      cloud_model: $("cfgCloudModel").value.trim(),
      autonomy_mode: $("cfgAutonomy").value,
    };
    const key = $("cfgCloudKey").value.trim();
    if (key) payload.cloud_api_key = key;
    await api("/api/config", { method: "PUT", body: JSON.stringify(payload) });
    updateModeUI(payload.mode);
    $("settingsSaved").classList.remove("hidden");
    setTimeout(() => $("settingsSaved").classList.add("hidden"), 2000);
  });

  // Push-to-Talk (lokales Whisper)
  $("micBtn").addEventListener("click", async () => {
    const btn = $("micBtn");
    if (state.recorder && state.recorder.state === "recording") {
      state.recorder.stop();
      btn.classList.remove("recording");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      state.audioChunks = [];
      state.recorder = new MediaRecorder(stream);
      state.recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) state.audioChunks.push(ev.data);
      };
      state.recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(state.audioChunks, { type: "audio/webm" });
        const form = new FormData();
        form.append("audio", blob, "ptt.webm");
        try {
          const res = await fetch(DAEMON + "/api/voice/transcribe", { method: "POST", body: form });
          const data = await res.json();
          if (data.ok && data.text) {
            $("promptInput").value = data.text;
            $("promptInput").focus();
          } else {
            $("stepsPanel").classList.remove("hidden");
            $("liveAnswer").classList.remove("hidden");
            $("liveAnswer").textContent = data.error || "Transkription fehlgeschlagen.";
          }
        } catch (err) {
          $("stepsPanel").classList.remove("hidden");
          $("liveAnswer").classList.remove("hidden");
          $("liveAnswer").textContent = "Whisper-Fehler: " + err;
        }
      };
      state.recorder.start();
      btn.classList.add("recording");
    } catch {
      $("stepsPanel").classList.remove("hidden");
      $("liveAnswer").classList.remove("hidden");
      $("liveAnswer").textContent = "Mikrofon-Zugriff nicht verfügbar.";
    }
  });

  loadInitial();
  connectWS();
})();
