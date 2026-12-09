const store = {
  get host() { return localStorage.getItem("nl_host") || ""; },
  set host(v) { localStorage.setItem("nl_host", v.trim()); },
  get token() { return localStorage.getItem("nl_token") || ""; },
  set token(v) { localStorage.setItem("nl_token", v.trim()); },
};

const state = {
  overview: null,
  sessions: [],
  sessionId: null,
  detail: null,
  poll: null,
};

function toast(msg, err = false) {
  const el = document.getElementById("toast");
  el.hidden = false;
  el.textContent = msg;
  el.classList.toggle("err", !!err);
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, 3500);
}

function apiBase() {
  // Same-origin on VPS by default; override host in settings for direct LAN.
  const h = store.host.trim().replace(/\/$/, "");
  return h || "";
}

async function api(path, opts = {}) {
  const base = apiBase();
  const url = `${base}${path}`;
  const headers = {
    Accept: "application/json",
    Authorization: `Bearer ${store.token}`,
    ...(opts.body ? { "Content-Type": "application/json" } : {}),
    ...(opts.headers || {}),
  };
  const res = await fetch(url, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

function showView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(`view-${name}`).classList.add("active");
  document.querySelectorAll(".tabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === name);
  });
  document.getElementById("tabs").classList.toggle("hidden", name === "settings" || name === "session");
}

function fmtRam(sys) {
  if (sys?.ram_free_gb == null) return "—";
  return `${sys.ram_free_gb.toFixed(1)} / ${sys.ram_total_gb.toFixed(1)} GB`;
}
function fmtVram(sys) {
  if (sys?.vram_used_mib == null) return "—";
  return `${sys.vram_used_mib} / ${sys.vram_total_mib} MiB`;
}
function fmtNum(n) {
  return Number(n || 0).toLocaleString("en-US");
}

function isStrataSession(session, overview) {
  const model = (session?.model || "").toLowerCase();
  const active = (overview?.active_model?.model_name || "").toLowerCase();
  if (!model) return Boolean(overview?.active_model);
  if (!active) return /qwen4|uncensored|strata|qwen3\.6|flash-next/.test(model);
  return model.includes(active) || active.includes(model) || /strata|uncensored-q4|uncensored-iq3/.test(model);
}

function renderDash() {
  const o = state.overview;
  const el = document.getElementById("view-dash");
  if (!o) {
    el.innerHTML = `<div class="card">Загрузка…</div>`;
    return;
  }
  const oc = o.opencode || {};
  const strata = o.active_model;
  el.innerHTML = `
    <div class="card">
      <div class="label">Strata (локальная)</div>
      <div class="kpi">${strata ? strata.title : "не запущена"}</div>
      <div class="muted">${strata ? (strata.model_name || strata.id) : "На других чатах/моделях блок скрывается"}</div>
    </div>
    <div class="card">
      <div class="label">OpenCode</div>
      <div class="kpi">${oc.online ? "online" : "offline"}</div>
      <div class="muted">${oc.url || "—"} ${oc.db ? "· DB ok" : ""} ${oc.error ? "· " + oc.error : ""}</div>
    </div>
    <div class="grid2">
      <div class="card"><div class="label">RAM</div><div class="kpi">${fmtRam(o.system)}</div></div>
      <div class="card"><div class="label">VRAM</div><div class="kpi">${fmtVram(o.system)}</div></div>
    </div>
    <div class="card">
      <div class="label">tok/s (активный чат)</div>
      <div class="kpi">${o.tokens_per_sec != null ? o.tokens_per_sec.toFixed(2) : "—"}</div>
      <div class="muted">оценка по последним output-токенам сессии</div>
    </div>
  `;
}

function renderSessions() {
  const el = document.getElementById("view-sessions");
  if (!state.sessions.length) {
    el.innerHTML = `<div class="card">Нет сессий / нет связи с ПК</div>`;
    return;
  }
  el.innerHTML = state.sessions.map((s) => {
    const strata = isStrataSession(s, state.overview);
    return `
      <div class="card list-item" data-id="${s.id}">
        <h3>${escapeHtml(s.title || s.id)}</h3>
        <div class="muted">in ${fmtNum(s.tokens?.input)} · out ${fmtNum(s.tokens?.output)} · total ${fmtNum(s.tokens?.total)}</div>
        <div class="row" style="margin-top:8px">
          ${s.model ? `<span class="badge">${escapeHtml(s.model)}</span>` : ""}
          <span class="badge ${strata ? "ok" : "warn"}">${strata ? "Strata локально" : "другая модель"}</span>
        </div>
      </div>`;
  }).join("");
  el.querySelectorAll(".list-item").forEach((node) => {
    node.addEventListener("click", () => openSession(node.dataset.id));
  });
}

function renderModels() {
  const el = document.getElementById("view-models");
  const models = state.overview?.models || [];
  if (!models.length) {
    el.innerHTML = `<div class="card">Модели недоступны (туннель/Strata offline)</div>`;
    return;
  }
  el.innerHTML = models.map((m) => `
    <div class="card">
      <h3>${escapeHtml(m.title || m.id)}</h3>
      <div class="muted">${escapeHtml([m.subtitle, m.badge, m.context].filter(Boolean).join(" · "))}</div>
      <div style="margin:8px 0"><span class="badge ${m.running ? "ok" : ""}">${m.running ? "RUNNING" : "stopped"}</span></div>
      <div class="row">
        <button class="primary" data-start="${m.id}" ${m.running ? "disabled" : ""}>Start</button>
        <button class="secondary" data-stop="${m.id}" ${m.running ? "" : "disabled"}>Stop</button>
      </div>
    </div>
  `).join("");
  el.querySelectorAll("[data-start]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await api("/api/companion/models/start", { method: "POST", body: JSON.stringify({ id: b.dataset.start }) });
      toast("starting…");
      await refresh();
    } catch (e) { toast(e.message, true); }
  }));
  el.querySelectorAll("[data-stop]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await api("/api/companion/models/stop", { method: "POST", body: JSON.stringify({ id: b.dataset.stop }) });
      toast("stopped");
      await refresh();
    } catch (e) { toast(e.message, true); }
  }));
}

function renderSession() {
  const el = document.getElementById("view-session");
  const d = state.detail;
  const s = d?.session;
  const strata = isStrataSession(s, state.overview);
  el.innerHTML = `
    <div class="row" style="margin-bottom:10px">
      <button class="ghost" id="backSessions" type="button">← Чаты</button>
    </div>
    <div class="card">
      <h3>${escapeHtml(s?.title || state.sessionId)}</h3>
      <div class="muted">in ${fmtNum(s?.tokens?.input)} · out ${fmtNum(s?.tokens?.output)} · reason ${fmtNum(s?.tokens?.reasoning)}</div>
      <div class="muted">tok/s ≈ ${d?.tokens_per_sec != null ? d.tokens_per_sec.toFixed(2) : "—"}</div>
      <div style="margin-top:8px">
        <span class="badge ${strata ? "ok" : "warn"}">${strata ? "Strata metrics on" : "без Strata (другая модель)"}</span>
      </div>
    </div>
    ${strata ? `
    <div class="card">
      <div class="label">Локальная Strata</div>
      <div>${escapeHtml(state.overview?.active_model?.title || "offline")}</div>
      <div class="muted">${fmtRam(state.overview?.system)} RAM · ${fmtVram(state.overview?.system)} VRAM</div>
    </div>` : ""}
    <div class="card">
      <div class="label">Steer</div>
      <textarea id="steerText" rows="3">продолжи</textarea>
      <div class="row" style="margin-top:8px">
        <button class="primary" id="btnSteer" type="button">Send</button>
        <button class="secondary" id="btnInterrupt" type="button">Interrupt</button>
        <button class="ghost" id="btnReloadSession" type="button">Reload</button>
      </div>
    </div>
    <div class="card">
      <div class="label">Сообщения</div>
      ${(d?.messages || []).slice().reverse().map((m) => `
        <div class="msg"><strong>${escapeHtml((m.role || "?").toUpperCase())}</strong>\n${escapeHtml(m.text || "—")}</div>
      `).join("") || "<div class='muted'>пусто</div>"}
    </div>
  `;
  document.getElementById("backSessions").onclick = () => { showView("sessions"); };
  document.getElementById("btnReloadSession").onclick = () => openSession(state.sessionId);
  document.getElementById("btnSteer").onclick = async () => {
    const text = document.getElementById("steerText").value.trim();
    try {
      await api("/api/companion/steer", { method: "POST", body: JSON.stringify({ session_id: state.sessionId, text }) });
      toast("steered");
      await openSession(state.sessionId);
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById("btnInterrupt").onclick = async () => {
    try {
      await api("/api/companion/interrupt", { method: "POST", body: JSON.stringify({ session_id: state.sessionId }) });
      toast("interrupted");
    } catch (e) { toast(e.message, true); }
  };
}

function renderSettings() {
  const el = document.getElementById("view-settings");
  el.innerHTML = `
    <div class="card">
      <h3>Подключение</h3>
      <div class="muted" style="margin-bottom:8px">На VPS оставь Host пустым (same-origin). Для прямого LAN/Tailscale укажи URL bridge.</div>
      <label class="label">Host</label>
      <input id="setHost" value="${escapeAttr(store.host)}" placeholder="https://150.241.70.83 или пусто" />
      <div style="height:8px"></div>
      <label class="label">Bearer token</label>
      <input id="setToken" type="password" value="${escapeAttr(store.token)}" placeholder="из companion_token.txt" />
      <div class="row" style="margin-top:12px">
        <button class="primary" id="saveSettings" type="button">Сохранить</button>
        <button class="ghost" id="backFromSettings" type="button">Назад</button>
      </div>
    </div>
    <div class="card">
      <h3>Управление моделями</h3>
      <div class="muted">Start/Stop локальной Strata — вкладка «Модели». На чужих провайдерах (AlfaGen и т.п.) Strata-карточки не показываются в чате.</div>
      <button class="secondary" id="gotoModels" type="button">Открыть модели</button>
    </div>
  `;
  document.getElementById("saveSettings").onclick = async () => {
    store.host = document.getElementById("setHost").value;
    store.token = document.getElementById("setToken").value;
    try {
      await api("/api/companion/ping");
      toast("ok");
      showView("dash");
      await refresh();
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById("backFromSettings").onclick = () => showView("dash");
  document.getElementById("gotoModels").onclick = () => showView("models");
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c]));
}
function escapeAttr(s) { return escapeHtml(s).replace(/`/g, ""); }

async function openSession(id) {
  state.sessionId = id;
  try {
    state.detail = await api(`/api/companion/sessions/${encodeURIComponent(id)}`);
    showView("session");
    renderSession();
  } catch (e) { toast(e.message, true); }
}

async function refresh() {
  if (!store.token) {
    showView("settings");
    renderSettings();
    document.getElementById("subtitle").textContent = "нужен token";
    return;
  }
  try {
    state.overview = await api("/api/companion/overview");
    const ses = await api("/api/companion/sessions?limit=50");
    state.sessions = ses.sessions || [];
    document.getElementById("subtitle").textContent = state.overview.active_model?.title || "companion";
    renderDash();
    renderSessions();
    renderModels();
  } catch (e) {
    toast(e.message, true);
    showView("settings");
    renderSettings();
  }
}

document.getElementById("btnSettings").onclick = () => { showView("settings"); renderSettings(); };
document.querySelectorAll(".tabs button").forEach((b) => {
  b.addEventListener("click", () => {
    showView(b.dataset.tab);
    if (b.dataset.tab === "dash") renderDash();
    if (b.dataset.tab === "sessions") renderSessions();
    if (b.dataset.tab === "models") renderModels();
  });
});

(async function boot() {
  if (!store.token) {
    showView("settings");
    renderSettings();
  } else {
    showView("dash");
    await refresh();
    state.poll = setInterval(refresh, 5000);
  }
})();
