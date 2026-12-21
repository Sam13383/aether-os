(() => {
  const DAEMON = window.location.port === "11436" ? window.location.origin : "http://127.0.0.1:11436";
  const WS_URL = DAEMON.replace(/^http/, "ws") + "/ws";
  const params = new URLSearchParams(window.location.search);
  const IS_OVERLAY = params.get("mode") === "overlay";

  const $ = (id) => document.getElementById(id);

  const state = {
    mode: "local",
    running: false,
    view: "workspace",
    sessions: [],
    activeSessionId: null,
    activeSession: null,
    skills: [],
    pendingActionId: null,
    liveSteps: new Map(),
    liveAnswer: "",
    context: { active_window: "", clipboard_preview: "" },
    recorder: null,
    audioChunks: [],
  };

  if (IS_OVERLAY) {
    document.body.classList.remove("mode-app");
    document.body.classList.add("mode-overlay");
    $("appRoot").classList.add("hidden");
    $("overlayRoot").classList.remove("hidden");
  } else {
    $("appRoot").classList.remove("hidden");
    $("overlayRoot").classList.add("hidden");
  }

  async function api(path, opts = {}) {
    const res = await fetch(DAEMON + path, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    return res.json();
  }

  function esc(str) {
    return String(str == null ? "" : str).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  function fmtTime(iso) {
    if (!iso) return "";
    try {
      return new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
  }

  function setRunning(running) {
    state.running = running;
    const label = running ? "Aktiv" : "Bereit";
    if (IS_OVERLAY) {
      $("ovStatusDot").classList.toggle("running", running);
      $("ovStateLabel").textContent = label;
      $("ovStopBtn").classList.toggle("hidden", !running);
    } else {
      $("appStatusDot").classList.toggle("running", running);
      $("appStopBtn").classList.toggle("hidden", !running);
      $("composerSendBtn").classList.toggle("hidden", running);
    }
  }

  function updateModeUI(mode) {
    state.mode = mode;
    const label = mode === "cloud" ? "Cloud" : "Lokal · RTX 3070";
    if (IS_OVERLAY) {
      $("ovModeToggle").textContent = label;
    } else {
      $("appModeToggle").textContent = label;
      $("sidebarHwText").textContent = mode === "cloud" ? "Cloud · API aktiv" : "Lokal · RTX 3070 · On-Demand";
      if ($("cfgMode")) $("cfgMode").value = mode;
    }
  }

  function updateContextUI(ctx) {
    state.context = ctx || {};
    const win = state.context.active_window || "—";
    const clip = state.context.clipboard_preview || "leer";
    if (IS_OVERLAY) {
      $("ovCtxWindow").textContent = win;
      $("ovCtxClipboard").textContent = clip;
    } else {
      $("inspWindow").textContent = win;
      $("inspClipboard").textContent = clip;
      $("composerCtxChip").textContent = win !== "—" ? win : "";
      const pill = $("topbarCtxPill");
      if (win !== "—") {
        pill.textContent = win;
        pill.classList.remove("hidden");
      } else {
        pill.classList.add("hidden");
      }
    }
  }

  function buildToolCard(trace, expanded) {
    const details = document.createElement("details");
    details.className = "tool-card";
    if (expanded) details.open = true;

    const icon = trace.status === "error" ? "×" : trace.status === "running" ? "●" : "✓";
    const argPreview = Object.entries(trace.args || {})
      .map(([k, v]) => k + "=" + String(v).slice(0, 48))
      .join(" ");
    const dur = trace.duration_ms != null ? trace.duration_ms + " ms" : "";

    const summary = document.createElement("summary");
    summary.innerHTML =
      '<span class="tool-status">' + icon + "</span>" +
      '<span class="tool-name">' + esc(trace.tool) + "</span>" +
      '<span class="tool-arg-preview">' + esc(argPreview) + "</span>" +
      '<span class="tool-dur">' + esc(dur) + "</span>";

    const body = document.createElement("div");
    body.className = "tool-body";
    const argsPre = document.createElement("pre");
    argsPre.textContent = JSON.stringify(trace.args || {}, null, 2);
    const outPre = document.createElement("pre");
    const r = trace.result || {};
    if (typeof r.stdout === "string" && r.stdout.trim()) {
      outPre.textContent = r.stdout.trim() + (r.stderr ? "\n[stderr] " + r.stderr.trim() : "");
    } else {
      outPre.textContent = JSON.stringify(r, null, 2);
    }
    body.appendChild(argsPre);
    body.appendChild(outPre);
    details.appendChild(summary);
    details.appendChild(body);
    return details;
  }

  function renderThreadList() {
    const ul = $("threadList");
    ul.innerHTML = "";
    for (const s of state.sessions) {
      const li = document.createElement("li");
      li.className = "thread-item" + (state.view === "workspace" && s.id === state.activeSessionId ? " active" : "");
      li.innerHTML =
        '<span class="thread-title">' + esc(s.title) + "</span>" +
        '<span class="thread-meta">' + fmtTime(s.updated_at) + "</span>" +
        '<button class="thread-del" type="button" title="Thread löschen">×</button>';
      li.addEventListener("click", (ev) => {
        if (ev.target.classList.contains("thread-del")) return;
        selectSession(s.id);
      });
      li.querySelector(".thread-del").addEventListener("click", async () => {
        await api("/api/sessions/" + encodeURIComponent(s.id), { method: "DELETE" });
        if (state.activeSessionId === s.id) {
          state.activeSessionId = null;
          state.activeSession = null;
        }
        await loadSessions();
      });
      ul.appendChild(li);
    }
  }

  function renderWorkspace() {
    const canvas = $("threadCanvas");
    canvas.innerHTML = "";
    const ses = state.activeSession;
    $("mainTitle").textContent = ses ? ses.title : "Neuer Thread";
    $("topbarSub").textContent = ses ? (ses.messages || []).length + " Nachrichten" : "";

    const msgs = ses ? ses.messages || [] : [];
    const traces = ses ? ses.traces || [] : [];

    if (msgs.length === 0 && traces.length === 0 && state.liveSteps.size === 0) {
      canvas.innerHTML =
        '<div class="welcome-empty">' +
        "<h2>Womit soll Aether heute helfen?</h2>" +
        '<p class="muted">Autonomer System-Agent für Dateien, Shell, KDE Plasma, Brave &amp; Routinen – mit Löschschutz.</p>' +
        '<div class="welcome-chips">' +
        '<button class="pill-btn quick-chip" type="button">System-Diagnose ausführen</button>' +
        '<button class="pill-btn quick-chip" type="button">Downloads aufräumen</button>' +
        '<button class="pill-btn quick-chip" type="button">GPU &amp; Akku-Status prüfen</button>' +
        "</div></div>";
      canvas.querySelectorAll(".quick-chip").forEach((b) => {
        b.addEventListener("click", () => {
          $("composerInput").value = b.textContent;
          $("composerInput").focus();
        });
      });
    } else {
      for (let i = 0; i < msgs.length; i++) {
        const m = msgs[i];
        const block = document.createElement("div");
        block.className = "msg-block";
        const div = document.createElement("div");
        div.className = m.role === "user" ? "msg-user" : "msg-assistant";
        div.textContent = m.text;
        block.appendChild(div);
        canvas.appendChild(block);

        if (m.role === "user" && i === msgs.length - 2 && traces.length > 0) {
          const stack = document.createElement("div");
          stack.className = "tool-stack";
          traces.forEach((tr, idx) => stack.appendChild(buildToolCard(tr, idx === traces.length - 1)));
          canvas.appendChild(stack);
        }
      }
      if (msgs.length > 0 && msgs[msgs.length - 1].role === "user" && traces.length > 0) {
        const stack = document.createElement("div");
        stack.className = "tool-stack";
        traces.forEach((tr, idx) => stack.appendChild(buildToolCard(tr, idx === traces.length - 1)));
        canvas.appendChild(stack);
      }

      if (state.liveSteps.size > 0) {
        const stack = document.createElement("div");
        stack.className = "tool-stack";
        for (const s of state.liveSteps.values()) {
          const row = document.createElement("div");
          row.className = "tool-card";
          const icon = s.status === "done" ? "✓" : s.status === "error" ? "×" : "●";
          row.innerHTML = '<summary><span class="tool-status">' + icon + '</span><span class="tool-name">' + esc(s.label) + "</span></summary>";
          stack.appendChild(row);
        }
        canvas.appendChild(stack);
      }
      if (state.liveAnswer) {
        const ans = document.createElement("div");
        ans.className = "msg-assistant";
        ans.textContent = state.liveAnswer;
        canvas.appendChild(ans);
      }
    }

    const insp = $("inspTraces");
    insp.innerHTML = "";
    if (traces.length === 0) {
      insp.innerHTML = '<div class="muted">Keine Tool-Aufrufe in diesem Thread.</div>';
    } else {
      traces.slice().reverse().forEach((tr) => insp.appendChild(buildToolCard(tr, false)));
    }
    $("threadScroll").scrollTop = $("threadScroll").scrollHeight;
  }

  async function loadSessions() {
    const data = await api("/api/sessions");
    state.sessions = data.sessions || [];
    if (!state.activeSessionId && state.sessions.length > 0) {
      await selectSession(state.sessions[0].id, false);
    } else {
      renderThreadList();
      if (state.view === "workspace") renderWorkspace();
    }
  }

  async function selectSession(id, switchToWorkspace = true) {
    state.activeSessionId = id;
    const data = await api("/api/sessions/" + encodeURIComponent(id));
    state.activeSession = data.session || null;
    state.liveSteps.clear();
    state.liveAnswer = "";
    if (switchToWorkspace) switchView("workspace");
    renderThreadList();
    renderWorkspace();
  }

  async function createNewThread() {
    const res = await api("/api/sessions", {
      method: "POST",
      body: JSON.stringify({ title: "Neuer Thread", mode: state.mode }),
    });
    if (res.session) {
      await loadSessions();
      await selectSession(res.session.id);
    }
  }

  const VIEW_TITLES = {
    workspace: "Workspace",
    routines: "Routinen",
    subagents: "Subagents",
    skills: "Skills",
    mcp: "MCP-Server",
    memory: "Memory",
    audit: "Audit-Log",
    hardware: "Modelle & GPU",
  };

  function switchView(view) {
    state.view = view;
    document.querySelectorAll(".view-pane").forEach((p) => p.classList.remove("active"));
    const pane = $("view-" + view);
    if (pane) pane.classList.add("active");
    document.querySelectorAll(".nav-item").forEach((n) => n.classList.toggle("active", n.dataset.view === view));
    if (view !== "workspace") {
      $("mainTitle").textContent = VIEW_TITLES[view] || view;
      $("topbarSub").textContent = "";
    }
    renderThreadList();
    if (view === "routines") loadRoutines();
    if (view === "subagents") loadSubagents();
    if (view === "skills") loadSkills();
    if (view === "mcp") loadMcp();
    if (view === "memory") loadMemory();
    if (view === "audit") loadAudit();
    if (view === "hardware") loadHardware();
  }

  async function loadRoutines() {
    const data = await api("/api/routines");
    const ul = $("rtList");
    ul.innerHTML = "";
    for (const rt of data.routines || []) {
      const li = document.createElement("li");
      li.className = "list-row";
      li.innerHTML =
        '<div class="list-meta"><span class="list-title">' + esc(rt.name) + "</span>" +
        '<span class="list-sub">' + esc(rt.schedule || "Alle " + rt.interval_minutes + " Min.") + " · Status: " + esc(rt.last_status || "bereit") + "</span></div>" +
        '<div class="list-actions"><button class="pill-btn ' + (rt.enabled ? "primary-btn" : "") + ' tgl" type="button">' + (rt.enabled ? "Aktiv" : "Pausiert") + "</button>" +
        '<button class="pill-btn del" type="button">×</button></div>';
      li.querySelector(".tgl").addEventListener("click", async () => {
        await api("/api/routines/" + encodeURIComponent(rt.id), { method: "PATCH", body: JSON.stringify({ enabled: !rt.enabled }) });
        loadRoutines();
      });
      li.querySelector(".del").addEventListener("click", async () => {
        await api("/api/routines/" + encodeURIComponent(rt.id), { method: "DELETE" });
        loadRoutines();
      });
      ul.appendChild(li);
    }
  }

  async function loadSubagents() {
    const data = await api("/api/subagents");
    const ul = $("subList");
    ul.innerHTML = "";
    const workers = data.subagents || [];
    if (workers.length === 0) {
      ul.innerHTML = '<li class="card muted">Noch keine Hintergrund-Worker gestartet.</li>';
      return;
    }
    for (const w of workers) {
      const li = document.createElement("li");
      li.className = "list-row";
      li.innerHTML =
        '<div class="list-meta"><span class="list-title">' + esc(w.name) + ' <span class="tag-mono">' + esc(w.status) + "</span></span>" +
        '<span class="list-sub">' + esc(w.prompt) + "</span></div>" +
        '<div class="list-actions">' + (w.status === "running" ? '<button class="pill-btn primary-btn stp" type="button">Stopp</button>' : "") + "</div>";
      const stp = li.querySelector(".stp");
      if (stp) stp.addEventListener("click", async () => {
        await api("/api/subagents/" + encodeURIComponent(w.id) + "/stop", { method: "POST" });
        loadSubagents();
      });
      ul.appendChild(li);
    }
  }

  async function loadSkills() {
    const data = await api("/api/skills");
    state.skills = data.skills || [];
    const ul = $("skList");
    if (!ul) return;
    ul.innerHTML = "";
    for (const sk of state.skills) {
      const li = document.createElement("li");
      li.className = "list-row";
      li.innerHTML =
        '<div class="list-meta"><span class="list-title">/' + esc(sk.id) + " · " + esc(sk.name) + "</span>" +
        '<span class="list-sub">' + esc(sk.description || sk.prompt.slice(0, 110)) + "</span></div>" +
        '<div class="list-actions"><button class="pill-btn use" type="button">Ausführen</button><button class="pill-btn del" type="button">×</button></div>';
      li.querySelector(".use").addEventListener("click", () => {
        switchView("workspace");
        $("composerInput").value = sk.prompt;
        $("composerInput").focus();
      });
      li.querySelector(".del").addEventListener("click", async () => {
        await api("/api/skills/" + encodeURIComponent(sk.id), { method: "DELETE" });
        loadSkills();
      });
      ul.appendChild(li);
    }
  }

  async function loadMcp() {
    const data = await api("/api/mcp");
    const ul = $("mcpList");
    ul.innerHTML = "";
    let enabledCount = 0;
    for (const s of data.servers || []) {
      if (s.enabled) enabledCount++;
      const li = document.createElement("li");
      li.className = "list-row";
      const target = s.transport === "stdio" ? s.command + " " + (s.args || []).join(" ") : s.url;
      li.innerHTML =
        '<div class="list-meta"><span class="list-title">' + esc(s.name) + ' <span class="tag-mono">' + esc(s.transport) + '</span> <span class="tag-mono">' + esc(s.status || "inaktiv") + "</span></span>" +
        '<span class="list-sub">' + esc(s.description || target) + "</span></div>" +
        '<div class="list-actions"><button class="pill-btn tst" type="button">Testen</button>' +
        '<button class="pill-btn ' + (s.enabled ? "primary-btn" : "") + ' tgl" type="button">' + (s.enabled ? "Aktiv" : "Aus") + "</button>" +
        '<button class="pill-btn del" type="button">×</button></div>';
      li.querySelector(".tst").addEventListener("click", async () => {
        await api("/api/mcp/" + encodeURIComponent(s.id) + "/test", { method: "POST" });
        loadMcp();
      });
      li.querySelector(".tgl").addEventListener("click", async () => {
        await api("/api/mcp/" + encodeURIComponent(s.id), { method: "PATCH", body: JSON.stringify({ enabled: !s.enabled }) });
        loadMcp();
      });
      li.querySelector(".del").addEventListener("click", async () => {
        await api("/api/mcp/" + encodeURIComponent(s.id), { method: "DELETE" });
        loadMcp();
      });
      ul.appendChild(li);
    }
    if ($("inspMcpCount")) $("inspMcpCount").textContent = String(enabledCount);
  }

  async function loadMemory() {
    const data = await api("/api/memory");
    const ul = $("memList");
    ul.innerHTML = "";
    const items = data.memory || [];
    if (items.length === 0) {
      ul.innerHTML = '<li class="card muted">Noch keine dauerhaften Memory-Einträge gespeichert.</li>';
      return;
    }
    for (const m of items) {
      const li = document.createElement("li");
      li.className = "list-row";
      li.innerHTML =
        '<div class="list-meta"><span class="list-title"><span class="tag-mono">' + esc(m.category) + "</span> " + esc(m.text) + "</span></div>" +
        '<div class="list-actions"><button class="pill-btn del" type="button">×</button></div>';
      li.querySelector(".del").addEventListener("click", async () => {
        await api("/api/memory/" + encodeURIComponent(m.id), { method: "DELETE" });
        loadMemory();
      });
      ul.appendChild(li);
    }
  }

  async function loadAudit() {
    const data = await api("/api/audit");
    const ul = $("auditList");
    ul.innerHTML = "";
    const items = data.entries || [];
    if (items.length === 0) {
      ul.innerHTML = '<li class="card muted">Noch keine Tool-Aufrufe protokolliert.</li>';
      return;
    }
    for (const a of items) {
      const li = document.createElement("li");
      li.className = "list-row";
      li.innerHTML =
        '<div class="list-meta"><span class="list-title">' + esc(a.tool) + ' <span class="tag-mono">' + esc(a.decision) + '</span> <span class="tag-mono">' + esc(a.status) + "</span></span>" +
        '<span class="list-sub">' + esc(JSON.stringify(a.args || {}).slice(0, 120)) + " · " + (a.duration_ms || 0) + " ms · " + fmtTime(a.timestamp) + "</span></div>";
      ul.appendChild(li);
    }
  }

  async function loadHardware() {
    const [hw, cfg] = await Promise.all([api("/api/hardware"), api("/api/config")]);
    const grid = $("hwCards");
    const pwr = hw.power && hw.power.source === "battery"
      ? "Akku (" + (hw.power.battery_percent == null ? "?" : hw.power.battery_percent) + "%)"
      : (hw.power && hw.power.source === "ac" ? "Netzteil (AC)" : "Desktop / VM");
    const llamaSt = hw.llama_server && hw.llama_server.status === "running" ? "Aktiv (Port 11435)" : "On-Demand (0 VRAM)";
    grid.innerHTML =
      '<div class="card hw-stat"><span>GPU / RTD3</span><strong>' + esc(hw.gpu ? hw.gpu.dgpu : "RTX 3070") + '</strong><small class="muted">' + esc(hw.gpu ? hw.gpu.igpu : "") + "</small></div>" +
      '<div class="card hw-stat"><span>llama.cpp Server</span><strong>' + esc(llamaSt) + '</strong><small class="muted">' + (hw.local_models || []).length + " lokale GGUF-Modelle</small></div>" +
      '<div class="card hw-stat"><span>Stromversorgung</span><strong>' + esc(pwr) + '</strong><small class="muted">Cloud API: ' + (hw.cloud && hw.cloud.configured ? "konfiguriert" : "optional") + "</small></div>";
    if ($("inspPower")) $("inspPower").textContent = pwr + " · " + llamaSt;

    $("cfgMode").value = cfg.mode || "local";
    $("cfgLocalUrl").value = cfg.local_url || "http://127.0.0.1:11435/v1";
    $("cfgLocalModel").value = cfg.local_model || "local-model";
    $("cfgCloudUrl").value = cfg.cloud_base_url || "https://api.openai.com/v1";
    $("cfgCloudModel").value = cfg.cloud_model || "gpt-4o-mini";
    $("cfgCloudKey").value = "";
    $("cfgCloudKey").placeholder = cfg.has_cloud_api_key ? cfg.cloud_api_key_masked + " (gespeichert)" : "sk-...";
  }

  async function sendPrompt(text) {
    const clean = text.trim();
    if (!clean) return;
    state.liveSteps.clear();
    state.liveAnswer = "";
    setRunning(true);

    let sessionId = state.activeSessionId;
    if (!IS_OVERLAY && !sessionId) {
      const created = await api("/api/sessions", {
        method: "POST",
        body: JSON.stringify({ title: clean.slice(0, 56), mode: state.mode }),
      });
      if (created.session) {
        sessionId = created.session.id;
        state.activeSessionId = sessionId;
        state.activeSession = created.session;
      }
    }

    if (!IS_OVERLAY && state.activeSession) {
      state.activeSession.messages.push({ role: "user", text: clean });
      renderWorkspace();
    }

    await api("/api/prompt", {
      method: "POST",
      body: JSON.stringify({ prompt: clean, mode: state.mode, session_id: sessionId }),
    });
  }

  async function toggleMic(btn, targetInput) {
    if (state.recorder && state.recorder.state === "recording") {
      state.recorder.stop();
      btn.classList.remove("recording");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      state.audioChunks = [];
      state.recorder = new MediaRecorder(stream);
      state.recorder.ondataavailable = (ev) => { if (ev.data.size > 0) state.audioChunks.push(ev.data); };
      state.recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const form = new FormData();
        form.append("audio", new Blob(state.audioChunks, { type: "audio/webm" }), "ptt.webm");
        const res = await fetch(DAEMON + "/api/voice/transcribe", { method: "POST", body: form });
        const data = await res.json();
        if (data.ok && data.text) {
          targetInput.value = data.text;
          targetInput.focus();
        }
      };
      state.recorder.start();
      btn.classList.add("recording");
    } catch {
      /* Mikrofon nicht verfügbar */
    }
  }

  function connectWS() {
    const ws = new WebSocket(WS_URL);
    ws.onopen = () => {
      if (IS_OVERLAY) $("ovStatusDot").classList.remove("offline");
      else $("appStatusDot").classList.remove("offline");
    };
    ws.onclose = () => {
      if (IS_OVERLAY) $("ovStatusDot").classList.add("offline");
      else $("appStatusDot").classList.add("offline");
      setTimeout(connectWS, 2500);
    };
    ws.onmessage = async (ev) => {
      let msg;
      try { msg = JSON.parse(ev.data); } catch { return; }

      if (msg.type === "context_update") {
        updateContextUI(msg.context);
      } else if (msg.type === "step") {
        setRunning(true);
        state.liveSteps.set(msg.step_id, { label: msg.label, status: msg.status });
        if (IS_OVERLAY) {
          $("ovStepsPanel").classList.remove("hidden");
          const ul = $("ovStepsList");
          ul.innerHTML = "";
          for (const s of state.liveSteps.values()) {
            const li = document.createElement("li");
            li.className = "step-row " + (s.status || "");
            li.textContent = (s.status === "done" ? "✓ " : s.status === "error" ? "× " : "● ") + s.label;
            ul.appendChild(li);
          }
        } else if (state.view === "workspace") {
          renderWorkspace();
        }
      } else if (msg.type === "tool_trace" && !IS_OVERLAY && state.activeSession && msg.session_id === state.activeSessionId) {
        state.activeSession.traces.push(msg.trace);
        renderWorkspace();
      } else if (msg.type === "delta") {
        state.liveAnswer = msg.text || "";
        if (IS_OVERLAY) {
          $("ovLiveAnswer").classList.remove("hidden");
          $("ovLiveAnswer").textContent = state.liveAnswer;
        } else if (state.view === "workspace") {
          renderWorkspace();
        }
      } else if (msg.type === "confirm_required") {
        state.pendingActionId = msg.action_id;
        if (IS_OVERLAY) {
          $("ovConfirmReason").textContent = msg.reason || "Unwiderruflicher Löschvorgang";
          $("ovConfirmBar").classList.remove("hidden");
        } else {
          $("appConfirmReason").textContent = msg.reason || "Unwiderruflicher Löschvorgang";
          $("appConfirmBar").classList.remove("hidden");
        }
      } else if (msg.type === "done" || msg.type === "stopped") {
        setRunning(false);
        state.pendingActionId = null;
        if (IS_OVERLAY) {
          $("ovConfirmBar").classList.add("hidden");
          if (msg.text) {
            $("ovLiveAnswer").classList.remove("hidden");
            $("ovLiveAnswer").textContent = msg.text;
          }
        } else {
          $("appConfirmBar").classList.add("hidden");
          if (state.activeSessionId) await selectSession(state.activeSessionId, false);
          await loadSessions();
        }
      } else if (msg.type === "subagent_update" && !IS_OVERLAY && state.view === "subagents") {
        loadSubagents();
      }
    };
  }

  if (IS_OVERLAY) {
    $("ovPromptForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const v = $("ovPromptInput").value;
      $("ovPromptInput").value = "";
      sendPrompt(v);
    });
    $("ovStopBtn").addEventListener("click", () => api("/api/stop", { method: "POST" }));
    $("ovMicBtn").addEventListener("click", () => toggleMic($("ovMicBtn"), $("ovPromptInput")));
    $("ovModeToggle").addEventListener("click", async () => {
      const next = state.mode === "local" ? "cloud" : "local";
      updateModeUI(next);
      await api("/api/config", { method: "PUT", body: JSON.stringify({ mode: next }) });
    });
    $("ovOpenAppBtn").addEventListener("click", () => {
      if (window.__TAURI__ && window.__TAURI__.core && window.__TAURI__.core.invoke) {
        window.__TAURI__.core.invoke("open_harness_app").catch(() => {});
      } else {
        window.location.href = "/?mode=app";
      }
    });
    $("ovConfirmApprove").addEventListener("click", async () => {
      if (!state.pendingActionId) return;
      await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), { method: "POST", body: JSON.stringify({ approved: true }) });
      $("ovConfirmBar").classList.add("hidden");
    });
    $("ovConfirmDeny").addEventListener("click", async () => {
      if (!state.pendingActionId) return;
      await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), { method: "POST", body: JSON.stringify({ approved: false }) });
      $("ovConfirmBar").classList.add("hidden");
    });
  } else {
    $("newThreadBtn").addEventListener("click", createNewThread);
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("inspectorToggle").addEventListener("click", () => {
      const open = $("inspectorDrawer").classList.toggle("hidden") === false;
      $("inspectorToggle").setAttribute("aria-expanded", String(open));
    });
    $("inspectorClose").addEventListener("click", () => {
      $("inspectorDrawer").classList.add("hidden");
      $("inspectorToggle").setAttribute("aria-expanded", "false");
    });

    $("composerForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const v = $("composerInput").value;
      $("composerInput").value = "";
      sendPrompt(v);
    });
    $("composerInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        $("composerForm").requestSubmit();
      }
    });

    $("appStopBtn").addEventListener("click", () => api("/api/stop", { method: "POST" }));
    $("appMicBtn").addEventListener("click", () => toggleMic($("appMicBtn"), $("composerInput")));
    $("appModeToggle").addEventListener("click", async () => {
      const next = state.mode === "local" ? "cloud" : "local";
      updateModeUI(next);
      await api("/api/config", { method: "PUT", body: JSON.stringify({ mode: next }) });
    });

    $("appVisionBtn").addEventListener("click", async () => {
      const res = await api("/api/screen-vision", { method: "POST" });
      if (res.ok) {
        $("composerInput").value = ($("composerInput").value + " [Screen-Vision aufgenommen: /tmp/aether-screen.png]").trim();
      }
    });

    $("skillPickerBtn").addEventListener("click", async () => {
      const pop = $("skillPopover");
      if (!pop.classList.contains("hidden")) {
        pop.classList.add("hidden");
        return;
      }
      if (state.skills.length === 0) await loadSkills();
      pop.innerHTML = "";
      for (const sk of state.skills) {
        const b = document.createElement("button");
        b.className = "skill-opt";
        b.type = "button";
        b.innerHTML = "<span>/" + esc(sk.id) + " · " + esc(sk.name) + "</span><span>" + esc(sk.description) + "</span>";
        b.addEventListener("click", () => {
          $("composerInput").value = sk.prompt;
          pop.classList.add("hidden");
          $("composerInput").focus();
        });
        pop.appendChild(b);
      }
      pop.classList.remove("hidden");
    });

    $("appConfirmApprove").addEventListener("click", async () => {
      if (!state.pendingActionId) return;
      await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), { method: "POST", body: JSON.stringify({ approved: true }) });
      $("appConfirmBar").classList.add("hidden");
    });
    $("appConfirmDeny").addEventListener("click", async () => {
      if (!state.pendingActionId) return;
      await api("/api/confirm/" + encodeURIComponent(state.pendingActionId), { method: "POST", body: JSON.stringify({ approved: false }) });
      $("appConfirmBar").classList.add("hidden");
    });

    $("rtAddToggle").addEventListener("click", () => $("rtForm").classList.toggle("hidden"));
    $("rtCancel").addEventListener("click", () => $("rtForm").classList.add("hidden"));
    $("rtForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/routines", { method: "POST", body: JSON.stringify({ name: $("rtName").value, prompt: $("rtPrompt").value, interval_minutes: Number($("rtInterval").value) || 60, enabled: true }) });
      $("rtForm").reset();
      $("rtForm").classList.add("hidden");
      loadRoutines();
    });

    $("subAddToggle").addEventListener("click", () => $("subForm").classList.toggle("hidden"));
    $("subCancel").addEventListener("click", () => $("subForm").classList.add("hidden"));
    $("subForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/subagents", { method: "POST", body: JSON.stringify({ name: $("subName").value, prompt: $("subPrompt").value, mode: state.mode }) });
      $("subForm").reset();
      $("subForm").classList.add("hidden");
      loadSubagents();
    });

    $("skAddToggle").addEventListener("click", () => $("skForm").classList.toggle("hidden"));
    $("skCancel").addEventListener("click", () => $("skForm").classList.add("hidden"));
    $("skForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/skills", { method: "POST", body: JSON.stringify({ name: $("skName").value, description: $("skDesc").value, prompt: $("skPrompt").value }) });
      $("skForm").reset();
      $("skForm").classList.add("hidden");
      loadSkills();
    });

    $("mcpAddToggle").addEventListener("click", () => $("mcpForm").classList.toggle("hidden"));
    $("mcpCancel").addEventListener("click", () => $("mcpForm").classList.add("hidden"));
    $("mcpForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/mcp", { method: "POST", body: JSON.stringify({ name: $("mcpName").value, transport: $("mcpTransport").value, command: $("mcpCmd").value, args: $("mcpArgs").value, url: $("mcpUrl").value, enabled: true }) });
      $("mcpForm").reset();
      $("mcpForm").classList.add("hidden");
      loadMcp();
    });

    $("memAddToggle").addEventListener("click", () => $("memForm").classList.toggle("hidden"));
    $("memCancel").addEventListener("click", () => $("memForm").classList.add("hidden"));
    $("memForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/memory", { method: "POST", body: JSON.stringify({ category: $("memCat").value, text: $("memText").value }) });
      $("memForm").reset();
      $("memForm").classList.add("hidden");
      loadMemory();
    });

    $("auditRefreshBtn").addEventListener("click", loadAudit);
    $("llamaStartBtn").addEventListener("click", async () => { await api("/api/llama/start", { method: "POST" }); loadHardware(); });
    $("llamaStopBtn").addEventListener("click", async () => { await api("/api/llama/stop", { method: "POST" }); loadHardware(); });
    $("cfgForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        mode: $("cfgMode").value,
        local_url: $("cfgLocalUrl").value.trim(),
        local_model: $("cfgLocalModel").value.trim(),
        cloud_base_url: $("cfgCloudUrl").value.trim(),
        cloud_model: $("cfgCloudModel").value.trim(),
      };
      if ($("cfgCloudKey").value.trim()) payload.cloud_api_key = $("cfgCloudKey").value.trim();
      await api("/api/config", { method: "PUT", body: JSON.stringify(payload) });
      updateModeUI(payload.mode);
      $("cfgSavedBadge").classList.remove("hidden");
      setTimeout(() => $("cfgSavedBadge").classList.add("hidden"), 2000);
    });
  }

  async function boot() {
    try {
      const [status, cfg] = await Promise.all([api("/api/status"), api("/api/config")]);
      setRunning(status.state === "running");
      updateModeUI(cfg.mode || "local");
      updateContextUI(status.context);
      if (!IS_OVERLAY) {
        await Promise.all([loadSessions(), loadSkills(), loadMcp()]);
      }
    } catch {
      /* daemon offline */
    }
    connectWS();
  }

  boot();
})();


// --- Aether OS v6 Light & Dark Matte Glass Theme Sync ---
(function initAetherAgentTheme() {
  const btn = document.getElementById("themeToggleBtn");
  function applyTheme(t) {
    const mode = t === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", mode);
    try { localStorage.setItem("aether-theme", mode); } catch (_) {}
    if (btn) btn.textContent = mode === "dark" ? "Dunkel" : "Hell";
  }
  const cached = (() => { try { return localStorage.getItem("aether-theme"); } catch (_) { return null; } })();
  applyTheme(cached || "light");
  fetch("/api/theme").then(r => r.json()).then(d => { if (d && d.theme) applyTheme(d.theme); }).catch(() => {});
  if (btn) {
    btn.addEventListener("click", async () => {
      const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      const next = cur === "dark" ? "light" : "dark";
      applyTheme(next);
      try {
        const res = await fetch("/api/theme", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ theme: next })
        });
        const data = await res.json();
        if (data && data.theme) applyTheme(data.theme);
      } catch (_) {}
    });
  }
})();
