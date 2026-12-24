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
const STATE_LABEL = { waiting: "A la cua", working: "Transcrivint", done: "Fet", error: "Error", uploading: "Pujant" };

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
  sel.onchange = () => { prefs.model = sel.value; savePrefs(); showCustom(); if (sel.value === "custom") custom.focus(); };
  custom.oninput = () => { prefs.custom = custom.value.trim(); savePrefs(); };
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
    $(id).onchange = () => { prefs[key] = $(id).checked; savePrefs(); };
  }
  document.title = "FABRA Subtítols " + state.version;
}

function paintFormats() {
  for (const b of $("formats").children) b.setAttribute("aria-pressed", prefs.formats.includes(b.dataset.fmt));
}

// --- llista ----------------------------------------------------------------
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
    const meta = el("div", "meta");
    meta.append(el("div", "name", it.name));
    const sub = el("div", "sub");
    if (it.status === "working" || it.status === "uploading") {
      const pct = Math.round((it.progress || 0) * 100);
      const bar = el("span", pct ? "bar" : "bar busy");
      const fill = el("i");
      fill.style.width = pct + "%";
      bar.append(fill);
      sub.append(bar);
      if (pct) sub.append(el("span", null, pct + " %"));
    } else if (it.status === "done") {
      const outs = el("span", "outs");
      for (const name of it.outputs) {
        const a = el("a", "out", name.split(".").pop().toUpperCase());
        a.title = browser ? "Baixa " + name : "Obre la carpeta";
        if (browser) {
          a.href = `/api/download?id=${it.id}&f=${encodeURIComponent(name)}&t=${encodeURIComponent(TOKEN)}`;
          a.download = name;
        } else {
          a.href = "#";
          a.onclick = (e) => { e.preventDefault(); api("open_folder", { id: it.id }); };
        }
        outs.append(a);
      }
      sub.append(outs);
      if (it.duration) sub.append(el("span", null, fmtTime(it.duration)));
      if (it.note) sub.append(el("span", null, it.note));
    } else if (it.status === "error") {
      const e = el("span", "err", it.error || "Error");
      e.title = it.error || "";
      sub.append(e);
    } else {
      sub.append(el("span", null, "A la cua"));
    }
    meta.append(sub);
    li.append(meta);

    const right = el("div", "right");
    if (it.status !== "waiting") right.append(el("span", "state " + it.status, STATE_LABEL[it.status]));
    if (it.status !== "working" && it.status !== "uploading") {
      const x = el("button", "x", "×");
      x.type = "button";
      x.title = "Treu de la llista";
      x.onclick = () => api("remove", { id: it.id }).then(refresh);
      right.append(x);
    }
    li.append(right);
    list.append(li);
  }

  const running = state.running || uploads.length > 0;
  $("start").disabled = running || pending === 0;
  $("start").textContent = state.running ? "Treballant…" : "Fes els subtítols";
  const status = $("status");
  status.classList.remove("err");
  if (flash) { status.textContent = flash; status.classList.add("err"); }
  else status.textContent = state.message || (pending === 0 && done ? "Tot fet." : "");
  $("openOut").hidden = browser || running || !done;

  $("folder").textContent = state.out_dir || (browser ? state.out_default : "Al costat de cada fitxer");
  $("changeFolder").textContent = browser ? "Obre la carpeta" : state.out_dir ? "Torna al costat de cada fitxer" : "Canvia…";
}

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
  $("openOut").onclick = () => api("open_folder", {});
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
