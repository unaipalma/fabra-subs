"use strict";
// La pàgina de FABRA Subtítols. Parla amb el servidor local (server.py) i prou.

const TOKEN = new URLSearchParams(location.hash.slice(1)).get("t") || "";
const $ = (id) => document.getElementById(id);
const FORMAT_INFO = {
  srt: "Vídeo, YouTube, Premiere, DaVinci, CapCut",
  vtt: "Web i reproductors HTML5",
  txt: "Text corregut, per llegir o editar",
  ass: "Paraula a paraula, per a xarxes",
  json: "Amb el temps de cada paraula",
};

let state = null;
let uploads = [];          // fitxers que s'estan pujant (només al navegador)
let prefs = loadPrefs();

function loadPrefs() {
  const base = { formats: ["srt"], punctuation: true, digits: true, model: null, custom: "" };
  try { return Object.assign(base, JSON.parse(localStorage.getItem("fabra-subs") || "{}")); } catch { return base; }
}
function savePrefs() { try { localStorage.setItem("fabra-subs", JSON.stringify(prefs)); } catch { /* res */ } }

async function api(path, body) {
  const res = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Fabra-Token": TOKEN, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return res.json();
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function fmtTime(s) {
  if (s == null) return "";
  s = Math.round(s);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h ? `${h} h ${String(m).padStart(2, "0")} min` : m ? `${m} min ${String(r).padStart(2, "0")} s` : `${r} s`;
}

// --- opcions -------------------------------------------------------------
function buildOptions() {
  const sel = $("model");
  sel.replaceChildren();
  for (const m of state.models) {
    const o = el("option", null, m.name);
    o.value = m.id;
    o.title = m.note;
    sel.append(o);
  }
  const other = el("option", null, "Un altre model…");
  other.value = "custom";
  sel.append(other);
  if (prefs.model !== "custom" && !state.models.some((m) => m.id === prefs.model)) prefs.model = state.models[0].id;
  sel.value = prefs.model;
  const custom = $("customModel");
  custom.value = prefs.custom || "";
  const showCustom = () => {
    $("customRow").hidden = sel.value !== "custom";
    const m = state.models.find((x) => x.id === sel.value);
    $("modelNote").textContent = m ? m.note : "Transductor de NeMo en ONNX o Whisper de faster-whisper";
  };
  showCustom();
  sel.onchange = () => { prefs.model = sel.value; savePrefs(); showCustom(); paintSummary(); if (sel.value === "custom") custom.focus(); };
  custom.oninput = () => { prefs.custom = custom.value.trim(); savePrefs(); paintSummary(); };
  $("pickModel").hidden = state.mode === "browser";
  $("pickModel").onclick = async () => {
    const r = await api("pick_model_folder", {});
    if (r.path) { custom.value = r.path; prefs.custom = r.path; savePrefs(); }
  };

  const chips = $("formats");
  chips.replaceChildren();
  for (const f of state.formats) {
    const b = el("button", "fmt", f.toUpperCase());
    b.type = "button";
    b.dataset.fmt = f;
    b.title = FORMAT_INFO[f] || "";
    b.onclick = () => {
      const on = prefs.formats.includes(f);
      prefs.formats = on ? prefs.formats.filter((x) => x !== f) : [...prefs.formats, f];
      savePrefs();
      paintFormats();
    };
    chips.append(b);
  }
  paintFormats();

  for (const [id, key] of [["punct", "punctuation"], ["digits", "digits"]]) {
    $(id).checked = !!prefs[key];
    $(id).onchange = () => { prefs[key] = $(id).checked; savePrefs(); paintSummary(); };
  }
  document.title = "FABRA Subtítols " + state.version;
}

function paintFormats() {
  for (const b of $("formats").children) b.setAttribute("aria-pressed", prefs.formats.includes(b.dataset.fmt));
  paintSummary();
}

// --- llista ----------------------------------------------------------------
const VIDEO_EXT = /\.(mp4|mkv|mov|avi|webm|mpg|mpeg|m4v|3gp|ts|mts)$/i;
const ICONS = {
  video: '<svg viewBox="0 0 24 24"><rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3"/></svg>',
  audio: '<svg viewBox="0 0 24 24"><path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/></svg>',
  folder: '<svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
};
const PILL = { waiting: "En cua", working: "Fent-ho", done: "Fet", error: "Error", uploading: "Pujant" };

function icon(name, cls) {
  const s = el("span", cls);
  s.innerHTML = ICONS[name];  // SVG fixos d'aquí dalt, mai text de l'usuari
  return s;
}

function left(seconds) {
  if (seconds == null) return "";
  if (seconds < 60) return `queden uns ${Math.max(5, Math.round(seconds / 5) * 5)} s`;
  return `queden uns ${Math.round(seconds / 60)} min`;
}

function render() {
  const items = [...state.items, ...uploads];
  const browser = state.mode === "browser";
  $("drop").hidden = items.length > 0;
  $("listWrap").hidden = items.length === 0;
  const pending = items.filter((i) => i.status === "waiting" || i.status === "error").length;
  const done = items.filter((i) => i.status === "done").length;
  $("count").textContent = `${items.length} ${items.length === 1 ? "fitxer" : "fitxers"}` + (done ? `, ${done} ${done === 1 ? "fet" : "fets"}` : "");
  $("clear").hidden = !items.some((i) => i.status === "done" || i.status === "error");

  const list = $("list");
  list.replaceChildren();
  for (const it of items) {
    const li = el("li", "item");
    li.append(icon(VIDEO_EXT.test(it.name) ? "video" : "audio", "kind"));
    const meta = el("div", "meta");
    meta.append(el("div", "name", it.name));
    meta.title = it.name;
    const sub = el("div", "sub");
    if (it.status === "working" || it.status === "uploading") {
      const pct = Math.round((it.progress || 0) * 100);
      const bar = el("span", pct ? "bar" : "bar busy");
      const fill = el("i");
      fill.style.width = pct + "%";
      bar.append(fill);
      sub.append(bar);
      const bits = [];
      if (pct) bits.push(pct + " %");
      if (it.eta != null) bits.push(left(it.eta));
      if (bits.length) sub.append(el("span", null, bits.join(" · ")));
    } else if (it.status === "done") {
      sub.append(el("span", null, [fmtTime(it.duration), it.note].filter(Boolean).join(" · ")));
    } else if (it.status === "error") {
      const e = el("span", "err", it.error || "Error");
      e.title = it.error || "";
      sub.append(e);
    } else {
      sub.append(el("span", null, state.running ? "Esperant el seu torn" : "A punt per fer"));
    }
    meta.append(sub);
    li.append(meta);

    const right = el("div", "right");
    if (it.status === "done") {
      for (const name of it.outputs) {
        const a = el("a", "out", name.split(".").pop().toUpperCase());
        if (browser) {
          a.title = "Baixa " + name;
          a.href = `/api/download?id=${it.id}&f=${encodeURIComponent(name)}&t=${encodeURIComponent(TOKEN)}`;
          a.download = name;
        } else {
          a.title = name + " · obre la carpeta";
          a.href = "#";
          a.onclick = (e) => { e.preventDefault(); api("open_folder", { id: it.id }); };
        }
        right.append(a);
      }
      if (!browser) {
        const f = el("button", "out folder");
        f.type = "button";
        f.title = it.folder || "Obre la carpeta";
        f.append(icon("folder"), document.createTextNode("Carpeta"));
        f.onclick = () => api("open_folder", { id: it.id });
        right.append(f);
      }
    }
    right.append(el("span", "pill " + it.status, PILL[it.status] || it.status));
    if (it.status !== "working" && it.status !== "uploading") {
      const x = el("button", "x", "×");
      x.type = "button";
      x.title = "Treu de la llista";
      x.setAttribute("aria-label", "Treu " + it.name + " de la llista");
      x.onclick = () => api("remove", { id: it.id }).then(refresh);
      right.append(x);
    }
    li.append(right);
    list.append(li);
  }

  const running = state.running || uploads.length > 0;
  $("bottom").hidden = items.length === 0 && !flash && !state.message;
  $("start").disabled = running || pending === 0;
  $("start").textContent = state.running ? "Treballant…" : "Fes els subtítols";
  $("stop").hidden = !state.running;
  $("stop").disabled = !!state.stopping;
  $("stop").textContent = state.stopping ? "Aturant…" : "Atura";
  const status = $("status");
  status.classList.remove("err");
  if (flash) { status.textContent = flash; status.classList.add("err"); }
  else if (state.message && !state.message.startsWith("Transcrivint")) status.textContent = state.message;
  else if (state.running) {
    const n = items.filter((i) => i.status === "done").length;
    const total = items.filter((i) => ["done", "working", "waiting"].includes(i.status)).length;
    status.textContent = `${Math.min(n + 1, total)} de ${total}`;
  } else status.textContent = pending === 0 && done ? "Tot fet." : "";

  const where = state.out_dir || (browser ? state.out_default : null);
  $("folder").textContent = where || "Al costat de cada fitxer";
  $("folder").title = where || "";
  $("changeFolder").textContent = browser ? "Obre la carpeta" : state.out_dir ? "Al costat de cada fitxer" : "Canvia…";
  $("dropNote").textContent = where
    ? `Els subtítols es fan aquí mateix, sense internet, i es desen a ${where}.`
    : "Els subtítols es fan aquí mateix, sense internet, i es desen al costat del fitxer.";
  paintSummary();
}

// El resum de sota la llista: què es farà, d'un cop d'ull. Un clic obre les opcions.
function paintSummary() {
  if (!state) return;
  const chips = $("chips");
  chips.replaceChildren();
  if (!prefs.formats.length) chips.append(el("span", "chip warn", "Cap format"));
  for (const f of state.formats) if (prefs.formats.includes(f)) chips.append(el("span", "chip fmt-chip", f.toUpperCase()));
  if (prefs.punctuation) chips.append(el("span", "chip", "Puntuació"));
  if (prefs.digits) chips.append(el("span", "chip", "Xifres"));
  const m = state.models.find((x) => x.id === prefs.model);
  chips.append(el("span", "chip", m ? m.name : prefs.custom || "Un altre model"));
  if (state.out_dir) chips.append(el("span", "chip", state.out_dir));
}

function openSheet() { $("sheet").hidden = false; $("closeSheet").focus(); }
function closeSheet() { $("sheet").hidden = true; paintSummary(); }

// --- accions -----------------------------------------------------------------
let flash = "";  // l'últim error de «Fes els subtítols»; es queda fins que es torna a provar o es canvia res
document.addEventListener("input", () => { if (flash) { flash = ""; render(); } });
document.addEventListener("change", () => { if (flash) { flash = ""; render(); } });
async function refresh() {
  try {
    state = await api("state");
  } catch {
    $("status").textContent = "S'ha perdut la connexió amb el programa. Torna'l a obrir.";
    $("status").classList.add("err");
    return;
  }
  render();
}

function poll() {
  refresh().finally(() => setTimeout(poll, state && (state.running || uploads.length) ? 500 : 1500));
}

async function start() {
  const opts = {
    model: prefs.model,
    custom_model: prefs.model === "custom" ? prefs.custom : "",
    formats: prefs.formats,
    punctuation: prefs.punctuation,
    digits: prefs.digits,
  };
  const r = await api("start", opts);
  flash = r.error || "";
  render();
  if (r.error) return;
  refresh();
}

function uploadFiles(files) {
  for (const file of files) {
    const u = { id: "u" + Math.random().toString(36).slice(2), name: file.name, status: "uploading", progress: 0, outputs: [] };
    uploads.push(u);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.setRequestHeader("X-Fabra-Token", TOKEN);
    xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) { u.progress = e.loaded / e.total; render(); } };
    xhr.onloadend = () => { uploads = uploads.filter((x) => x !== u); refresh(); };
    xhr.send(file);
  }
  render();
}

function pick() {
  if (state.mode === "browser") $("fileInput").click();
  else api("pick_files", {}).then(refresh);
}

function setupDrop() {
  const card = $("card");
  let depth = 0;
  const has = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  document.addEventListener("dragenter", (e) => { if (has(e)) { depth++; card.classList.add("dragging"); } });
  document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; card.classList.remove("dragging"); } });
  document.addEventListener("dragover", (e) => { if (has(e)) e.preventDefault(); });
  document.addEventListener("drop", (e) => {
    depth = 0;
    card.classList.remove("dragging");
    if (!has(e)) return;
    e.preventDefault();
    // A la finestra pròpia, els camins complets els rep Python (pywebview); aquí només refresquem.
    if (state && state.mode === "browser") uploadFiles(e.dataTransfer.files);
    else setTimeout(refresh, 300);
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  setupDrop();
  $("pick").onclick = pick;
  $("add").onclick = pick;
  $("clear").onclick = () => api("clear_done", {}).then(refresh);
  $("start").onclick = start;
  $("stop").onclick = () => api("stop", {}).then(refresh);
  $("openSheet").onclick = openSheet;
  $("summary").onclick = openSheet;
  $("closeSheet").onclick = closeSheet;
  $("sheet").onclick = (e) => { if (e.target === $("sheet")) closeSheet(); };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("sheet").hidden) closeSheet(); });
  $("fileInput").onchange = (e) => { uploadFiles(e.target.files); e.target.value = ""; };
  $("changeFolder").onclick = async () => {
    if (state.mode === "browser") await api("open_folder", {});
    else if (state.out_dir) await api("reset_folder", {});
    else await api("pick_folder", {});
    refresh();
  };
  await refresh();
  if (state) {
    buildOptions();
    render();
  }
  poll();
});
