const grid = document.getElementById("grid");
const toastEl = document.getElementById("toast");
const ramEl = document.getElementById("ram");
const vramEl = document.getElementById("vram");
const activeEl = document.getElementById("active");
const clockEl = document.getElementById("clock");
const hintEl = document.getElementById("hint");

let busy = false;
let built = false;
let lastSig = "";

function toast(msg, err = false) {
  toastEl.hidden = false;
  toastEl.textContent = msg;
  toastEl.classList.toggle("err", !!err);
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { toastEl.hidden = true; }, 4200);
}

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

function copy(text) {
  navigator.clipboard.writeText(text).then(
    () => toast("скопировано: " + text),
    () => toast("не удалось скопировать", true),
  );
}

function fmtRam(sys) {
  if (sys.ram_free_gb == null) return "—";
  return `${sys.ram_free_gb.toFixed(1)} / ${sys.ram_total_gb.toFixed(1)} GB`;
}
function fmtVram(sys) {
  if (sys.vram_total_mib == null) return "—";
  return `${sys.vram_used_mib} / ${sys.vram_total_mib} MiB`;
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function cardHtml(m, i) {
  const running = !!m.running;
  const urls = m.urls || {};
  return `
    <article class="card ${running ? "running" : ""}" data-id="${escapeHtml(m.id)}" style="animation-delay:${0.08 + i * 0.06}s">
      <div class="badge"><span class="pulse"></span><span class="badge-text">${running ? "RUNNING" : (m.badge || "READY")}</span></div>
      <h2>${escapeHtml(m.title)}</h2>
      <p class="sub">${escapeHtml(m.subtitle || "")}</p>
      <div class="meta">
        <span class="chip">ctx ${escapeHtml(String(m.context || "?"))}</span>
        <span class="chip">:${m.port}</span>
        <span class="chip">${escapeHtml(m.engine || "")}</span>
        ${m.uncensored ? '<span class="chip unc">uncensored</span>' : ""}
      </div>
      <p class="note">${escapeHtml(m.note || "")}</p>
      <div class="addrs">
        <div class="addr">
          <a class="url-api" href="${urls.openai}" target="_blank" rel="noreferrer">${urls.openai}</a>
          <button type="button" data-copy="${urls.openai}">copy</button>
        </div>
        <div class="addr">
          <a class="url-chat" href="${urls.chat}" target="_blank" rel="noreferrer">${urls.chat}</a>
          <button type="button" data-copy="${urls.chat}">copy</button>
        </div>
      </div>
      <div class="actions">
        <button type="button" class="btn primary btn-start" data-start="${m.id}">запустить</button>
        <button type="button" class="btn danger btn-stop" data-stop="${m.id}">стоп</button>
        <button type="button" class="btn ghost btn-open" data-open="${urls.chat}">открыть чат</button>
      </div>
    </article>
  `;
}

function applyCardState(card, m) {
  const running = !!m.running;
  card.classList.toggle("running", running);
  const badge = card.querySelector(".badge-text");
  if (badge) badge.textContent = running ? "RUNNING" : (m.badge || "READY");
  const start = card.querySelector(".btn-start");
  const stop = card.querySelector(".btn-stop");
  const open = card.querySelector(".btn-open");
  if (start) start.disabled = busy || running;
  if (stop) stop.disabled = busy || !running;
  if (open) open.disabled = !running;
}

function signature(models) {
  return models.map((m) => `${m.id}:${m.running ? 1 : 0}:${m.urls?.openai || ""}`).join("|") + `|b${busy ? 1 : 0}`;
}

async function refresh() {
  try {
    const data = await api("/api/status");
    ramEl.textContent = fmtRam(data.system || {});
    vramEl.textContent = fmtVram(data.system || {});
    activeEl.textContent = data.active_id || "none";
    const models = data.models || [];
    const starting = data.state && data.state.model_id && !data.active_id;
    hintEl.textContent = starting
      ? `стартует ${data.state.model_id}… подожди 1–3 мин (арена экспертов)`
      : "Один порт 8080 — одновременно одна модель.";

    const sig = signature(models);
    if (!built) {
      grid.innerHTML = models.map(cardHtml).join("");
      models.forEach((m) => {
        const card = grid.querySelector(`[data-id="${m.id}"]`);
        if (card) applyCardState(card, m);
      });
      // allow entrance animation once, then keep cards stable
      setTimeout(() => grid.classList.add("ready"), 700);
      built = true;
      lastSig = sig;
      return;
    }

    if (sig === lastSig) return;
    lastSig = sig;
    for (const m of models) {
      const card = grid.querySelector(`[data-id="${CSS.escape(m.id)}"]`);
      if (card) applyCardState(card, m);
    }
  } catch (e) {
    toast(String(e.message || e), true);
  }
}

grid.addEventListener("click", async (ev) => {
  const t = ev.target;
  if (!(t instanceof HTMLElement)) return;
  if (t.dataset.copy) {
    copy(t.dataset.copy);
    return;
  }
  if (t.dataset.open) {
    window.open(t.dataset.open, "_blank", "noopener");
    return;
  }
  if (t.dataset.start) {
    if (busy) return;
    busy = true;
    lastSig = "";
    refresh();
    try {
      toast("запуск… сервер может не отвечать 1–3 минуты");
      await api("/api/start", { method: "POST", body: JSON.stringify({ id: t.dataset.start }) });
      toast("старт отправлен");
    } catch (e) {
      toast(String(e.message || e), true);
    } finally {
      busy = false;
      lastSig = "";
      refresh();
    }
    return;
  }
  if (t.dataset.stop) {
    if (busy) return;
    busy = true;
    lastSig = "";
    try {
      await api("/api/stop", { method: "POST", body: JSON.stringify({ id: t.dataset.stop }) });
      toast("остановлено");
    } catch (e) {
      toast(String(e.message || e), true);
    } finally {
      busy = false;
      lastSig = "";
      refresh();
    }
  }
});

document.getElementById("refreshBtn").addEventListener("click", () => {
  lastSig = "";
  refresh();
});
document.getElementById("stopAllBtn").addEventListener("click", async () => {
  if (busy) return;
  busy = true;
  lastSig = "";
  try {
    await api("/api/stop-all", { method: "POST", body: "{}" });
    toast("всё остановлено");
  } catch (e) {
    toast(String(e.message || e), true);
  } finally {
    busy = false;
    lastSig = "";
    refresh();
  }
});

function tick() {
  clockEl.textContent = new Date().toLocaleTimeString();
}
tick();
setInterval(tick, 1000);
refresh();
setInterval(refresh, 8000);
