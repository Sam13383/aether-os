(() => {
  const BASE = window.location.port === "11437" ? window.location.origin : "http://127.0.0.1:11437";
  const $ = (id) => document.getElementById(id);

  const ICON_DIR = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M1.6 4.1c0-.75.6-1.35 1.35-1.35h3.15l1.35 1.45h5.6c.75 0 1.35.6 1.35 1.35v6.5c0 .75-.6 1.35-1.35 1.35H2.95c-.75 0-1.35-.6-1.35-1.35z" fill="#38A8FF" stroke="#007AFF" stroke-width="0.9"/><path d="M1.6 6.1h12.8v5.95c0 .75-.6 1.35-1.35 1.35H2.95c-.75 0-1.35-.6-1.35-1.35z" fill="#0A84FF" fill-opacity="0.22"/></svg>';
  const ICON_FILE = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M3.5 2h5.8l3.2 3.2V14h-9z" fill="#F8FAFC" stroke="#64748B" stroke-width="1.15" stroke-linejoin="round"/><polyline points="9.3,2 9.3,5.2 12.5,5.2" stroke="#64748B" stroke-width="1.15" stroke-linejoin="round"/></svg>';

  const state = {
    home: "",
    tabs: [],
    activeTab: 0,
    entries: [],
    selected: null,
    sort: "name",
    desc: false,
    grid: false,
    showHidden: false,
    previewOpen: true,
    searchMode: false,
  };

  function curTab() { return state.tabs[state.activeTab]; }

  function fmtBytes(b) {
    if (!b || b <= 0) return "—";
    const u = ["B", "KB", "MB", "GB", "TB"];
    let i = 0, v = b;
    while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
    return (v >= 10 || i === 0 ? v.toFixed(0) : v.toFixed(1).replace(".", ",")) + " " + u[i];
  }

  function fmtDate(sec) {
    if (!sec) return "—";
    const d = new Date(sec * 1000);
    return d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "2-digit" }) + " " +
      d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  }

  async function api(path, opts = {}) {
    const r = await fetch(BASE + path, { headers: { "Content-Type": "application/json" }, ...opts });
    return r.json();
  }

  function renderTabs() {
    const row = $("tabsRow");
    row.innerHTML = "";
    state.tabs.forEach((t, idx) => {
      const btn = document.createElement("button");
      btn.className = "tab-chip" + (idx === state.activeTab ? " active" : "");
      btn.type = "button";
      const label = t.path.split("/").filter(Boolean).pop() || "/";
      btn.innerHTML = "<span>" + label + "</span>" + (state.tabs.length > 1 ? '<span class="tab-close">×</span>' : "");
      btn.addEventListener("click", (ev) => {
        if (ev.target.classList.contains("tab-close")) {
          state.tabs.splice(idx, 1);
          state.activeTab = Math.max(0, state.activeTab - 1);
          openDir(curTab().path, false);
          return;
        }
        state.activeTab = idx;
        openDir(curTab().path, false);
      });
      row.appendChild(btn);
    });
  }

  function renderBreadcrumbs(path) {
    const nav = $("breadcrumbs");
    nav.innerHTML = "";
    const parts = path.split("/").filter(Boolean);
    const rootBtn = document.createElement("button");
    rootBtn.className = "crumb" + (parts.length === 0 ? " current" : "");
    rootBtn.textContent = "/";
    rootBtn.addEventListener("click", () => openDir("/", true));
    nav.appendChild(rootBtn);

    let acc = "";
    parts.forEach((p, idx) => {
      acc += "/" + p;
      const target = acc;
      const sep = document.createElement("span");
      sep.textContent = "/";
      nav.appendChild(sep);
      const b = document.createElement("button");
      b.className = "crumb" + (idx === parts.length - 1 ? " current" : "");
      b.textContent = p;
      b.addEventListener("click", () => openDir(target, true));
      nav.appendChild(b);
    });
  }

  function renderEntries() {
    const box = $("fileList");
    box.innerHTML = "";
    box.classList.toggle("grid-mode", state.grid);
    $("listHeader").classList.toggle("hidden", state.grid);

    for (const e of state.entries) {
      const isSel = state.selected && state.selected.path === e.path;
      const el = document.createElement("div");
      if (state.grid) {
        el.className = "grid-card" + (isSel ? " selected" : "");
        el.innerHTML = (e.is_dir ? ICON_DIR : ICON_FILE) + "<span></span>";
        el.lastChild.textContent = e.name;
      } else {
        el.className = "file-row" + (isSel ? " selected" : "");
        const typ = e.is_dir ? "Ordner" : (e.extension ? e.extension.toUpperCase() : "Datei");
        el.innerHTML =
          '<span class="file-name-cell">' + (e.is_dir ? ICON_DIR : ICON_FILE) + '<span class="file-name-text"></span></span>' +
          '<span class="file-dim">' + (e.is_dir ? "—" : fmtBytes(e.size)) + "</span>" +
          '<span class="file-dim">' + fmtDate(e.modified) + "</span>" +
          '<span class="file-dim">' + typ + "</span>";
        el.querySelector(".file-name-text").textContent = e.name;
      }
      el.addEventListener("click", () => selectEntry(e));
      el.addEventListener("dblclick", () => { if (e.is_dir) openDir(e.path, true); });
      box.appendChild(el);
    }
  }

  async function selectEntry(entry) {
    state.selected = entry;
    renderEntries();
    if (!state.previewOpen) return;
    $("previewEmpty").classList.add("hidden");
    $("previewContent").classList.remove("hidden");
    $("pvName").textContent = entry.name;
    $("pvMeta").textContent = (entry.is_dir ? "Ordner" : fmtBytes(entry.size)) + " · " + entry.permissions + " · " + fmtDate(entry.modified);
    const body = $("pvBody");
    body.innerHTML = '<div class="preview-empty">Lade Vorschau…</div>';

    const pv = await api("/api/preview?path=" + encodeURIComponent(entry.path));
    body.innerHTML = "";
    if (!pv.ok) {
      body.innerHTML = '<div class="preview-empty">' + (pv.error || "Keine Vorschau") + "</div>";
      return;
    }
    if (pv.kind === "text") {
      const pre = document.createElement("pre");
      pre.className = "pv-code";
      pre.textContent = pv.content || "";
      body.appendChild(pre);
    } else if (pv.kind === "image") {
      const img = document.createElement("img");
      img.className = "pv-img";
      img.src = BASE + "/api/raw?path=" + encodeURIComponent(entry.path);
      img.alt = entry.name;
      body.appendChild(img);
    } else if (pv.kind === "dir") {
      body.innerHTML = '<div class="preview-empty">Ordner mit ' + pv.items + " Einträgen.</div>";
    } else {
      body.innerHTML = '<div class="preview-empty">Binärdatei (' + fmtBytes(pv.size) + ").</div>";
    }
  }

  async function openDir(path, pushHistory) {
    state.searchMode = false;
    $("searchInput").value = "";
    const data = await api(
      "/api/list?path=" + encodeURIComponent(path) +
      "&sort=" + encodeURIComponent(state.sort) +
      "&desc=" + String(state.desc) +
      "&hidden=" + String(state.showHidden)
    );
    if (!data.ok) return;
    const tab = curTab();
    if (pushHistory && tab.path !== data.path) {
      tab.history = tab.history.slice(0, tab.idx + 1);
      tab.history.push(data.path);
      tab.idx = tab.history.length - 1;
    }
    tab.path = data.path;
    tab.parent = data.parent;
    state.entries = data.entries || [];
    state.selected = null;
    $("previewEmpty").classList.remove("hidden");
    $("previewContent").classList.add("hidden");

    renderTabs();
    renderBreadcrumbs(data.path);
    renderEntries();
    $("statusCount").textContent = data.count + " Objekte";
    $("statusSize").textContent = fmtBytes(data.total_size);
    $("statusSpeed").textContent = (data.elapsed_us / 1000).toFixed(2).replace(".", ",") + " ms Rust-Scan";

    document.querySelectorAll(".sb-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.path === data.path);
    });
  }

  let searchTimer = null;
  $("searchInput").addEventListener("input", () => {
    clearTimeout(searchTimer);
    const q = $("searchInput").value.trim();
    if (!q) { openDir(curTab().path, false); return; }
    searchTimer = setTimeout(async () => {
      const data = await api("/api/search?root=" + encodeURIComponent(curTab().path) + "&q=" + encodeURIComponent(q));
      if (!data.ok) return;
      state.searchMode = true;
      state.entries = data.entries || [];
      renderEntries();
      $("statusCount").textContent = data.count + " Treffer";
      $("statusSpeed").textContent = (data.elapsed_us / 1000).toFixed(2).replace(".", ",") + " ms Fuzzy-Suche";
    }, 120);
  });

  function showModal(title, initialVal, onSubmit) {
    $("modalTitle").textContent = title;
    $("modalInput").value = initialVal || "";
    $("modalBackdrop").classList.remove("hidden");
    $("modalInput").focus();
    const form = $("modalForm");
    form.onsubmit = async (e) => {
      e.preventDefault();
      $("modalBackdrop").classList.add("hidden");
      await onSubmit($("modalInput").value);
    };
  }
  $("modalCancel").addEventListener("click", () => $("modalBackdrop").classList.add("hidden"));

  $("backBtn").addEventListener("click", () => {
    const t = curTab();
    if (t.idx > 0) { t.idx--; openDir(t.history[t.idx], false); }
  });
  $("fwdBtn").addEventListener("click", () => {
    const t = curTab();
    if (t.idx < t.history.length - 1) { t.idx++; openDir(t.history[t.idx], false); }
  });
  $("upBtn").addEventListener("click", () => {
    if (curTab().parent) openDir(curTab().parent, true);
  });
  $("newTabBtn").addEventListener("click", () => {
    const p = curTab().path;
    state.tabs.push({ path: p, parent: "", history: [p], idx: 0 });
    state.activeTab = state.tabs.length - 1;
    openDir(p, false);
  });
  $("sortSelect").addEventListener("change", () => {
    state.sort = $("sortSelect").value;
    openDir(curTab().path, false);
  });
  $("viewToggleBtn").addEventListener("click", () => {
    state.grid = !state.grid;
    renderEntries();
  });
  $("hiddenChk").addEventListener("change", () => {
    state.showHidden = $("hiddenChk").checked;
    openDir(curTab().path, false);
  });
  $("previewToggleBtn").addEventListener("click", () => {
    state.previewOpen = !state.previewOpen;
    $("previewPane").classList.toggle("hidden", !state.previewOpen);
    $("previewToggleBtn").classList.toggle("active", state.previewOpen);
  });
  $("mkdirBtn").addEventListener("click", () => {
    showModal("Neuer Ordner", "", async (name) => {
      if (!name.trim()) return;
      await api("/api/mkdir", { method: "POST", body: JSON.stringify({ path: curTab().path, name: name.trim() }) });
      openDir(curTab().path, false);
    });
  });

  $("pvCopyPath").addEventListener("click", () => {
    if (state.selected && navigator.clipboard) navigator.clipboard.writeText(state.selected.path).catch(() => {});
  });
  $("pvRename").addEventListener("click", () => {
    if (!state.selected) return;
    const target = state.selected;
    showModal("Umbenennen", target.name, async (name) => {
      if (!name.trim() || name === target.name) return;
      await api("/api/rename", { method: "POST", body: JSON.stringify({ path: target.path, name: name.trim() }) });
      openDir(curTab().path, false);
    });
  });
  $("pvTrash").addEventListener("click", async () => {
    if (!state.selected) return;
    await api("/api/trash", { method: "POST", body: JSON.stringify({ path: state.selected.path }) });
    openDir(curTab().path, false);
  });
  $("pvAgent").addEventListener("click", () => {
    if (!state.selected) return;
    window.open("http://127.0.0.1:11436/?mode=app", "_blank");
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      $("searchInput").focus();
    }
  });

  async function boot() {
    const info = await api("/api/home");
    state.home = info.home || "/";
    const favUl = $("favList");
    favUl.innerHTML = "";
    for (const f of info.favorites || []) {
      const li = document.createElement("li");
      li.className = "sb-item";
      li.dataset.path = f.path;
      li.innerHTML = ICON_DIR + "<span>" + f.label + "</span>";
      li.addEventListener("click", () => openDir(f.path, true));
      favUl.appendChild(li);
    }

    const dBox = $("driveList");
    dBox.innerHTML = "";
    for (const d of info.drives || []) {
      const card = document.createElement("div");
      card.className = "drive-card";
      card.innerHTML =
        '<div class="drive-top"><span>' + d.label + "</span><span>" + d.percent + "%</span></div>" +
        '<div class="drive-bar"><div class="drive-fill" style="width:' + Math.min(100, d.percent) + '%"></div></div>' +
        '<div class="drive-sub">' + fmtBytes(d.avail_bytes) + " frei · " + d.mount + "</div>";
      card.addEventListener("click", () => openDir(d.mount, true));
      dBox.appendChild(card);
    }

    state.tabs = [{ path: state.home, parent: "", history: [state.home], idx: 0 }];
    state.activeTab = 0;
    await openDir(state.home, false);
  }

  boot();
})();


// --- Aether OS v6 Light & Dark Matte Glass Theme Sync ---
(function initAetherFilesTheme() {
  const btn = document.getElementById("filesThemeBtn");
  function applyTheme(t) {
    const mode = t === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", mode);
    try { localStorage.setItem("aether-theme", mode); } catch (_) {}
    if (btn) btn.textContent = mode === "dark" ? "Dunkel" : "Hell";
  }
  const cached = (() => { try { return localStorage.getItem("aether-theme"); } catch (_) { return null; } })();
  applyTheme(cached || (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  fetch("http://127.0.0.1:11436/api/theme").then(r => r.json()).then(d => { if (d && d.theme) applyTheme(d.theme); }).catch(() => {});
  if (btn) {
    btn.addEventListener("click", async () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try {
        await fetch("http://127.0.0.1:11436/api/theme", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ theme: next })
        });
      } catch (_) {}
    });
  }
})();
