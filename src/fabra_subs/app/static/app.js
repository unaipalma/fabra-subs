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

// --- llengües ---------------------------------------------------------------------
// La finestra pot anar en català, castellà o anglès (els subtítols sempre són de català).
// El text català fa de clau; la llengua la diu el programa (state.lang) i es canvia a «Opcions».
const T = {
  "FABRA Subtítols": ["FABRA Subtítulos", "FABRA Subtitles"],
  "Subtítols en català, fets al teu ordinador": ["Subtítulos en catalán, hechos en tu ordenador", "Catalan subtitles, made on your computer"],
  "Opcions": ["Opciones", "Options"],
  "Arrossega aquí un vídeo o un àudio": ["Arrastra aquí un vídeo o un audio", "Drop a video or audio file here"],
  "Tria fitxers…": ["Elegir archivos…", "Choose files…"],
  "Afegeix fitxers…": ["Añadir archivos…", "Add files…"],
  "Treu els acabats": ["Quitar los terminados", "Clear finished"],
  "Canvia les opcions": ["Cambiar las opciones", "Change the options"],
  "Canvia…": ["Cambiar…", "Change…"],
  "Deixa'ls anar": ["Suéltalos", "Drop them"],
  "Fet": ["Hecho", "Done"],
  "Formats": ["Formatos", "Formats"],
  "Quins fitxers vols. En pots triar més d'un.": ["Qué archivos quieres. Puedes elegir más de uno.", "Which files you want. You can pick more than one."],
  "Puntuació i majúscules": ["Puntuación y mayúsculas", "Punctuation and capitals"],
  "Posa punts, comes i majúscules al text.": ["Pone puntos, comas y mayúsculas en el texto.", "Adds full stops, commas and capital letters."],
  "Números en xifres": ["Números en cifras", "Numbers as figures"],
  "«vint-i-tres» s'escriu 23.": ["«vint-i-tres» se escribe 23.", "«vint-i-tres» is written 23."],
  "On es desen": ["Dónde se guardan", "Where they are saved"],
  "Model": ["Modelo", "Model"],
  "usuari/model de Hugging Face o carpeta": ["usuario/modelo de Hugging Face o carpeta", "Hugging Face user/model or folder"],
  "Un altre model": ["Otro modelo", "Another model"],
  "Un altre model…": ["Otro modelo…", "Another model…"],
  "Carpeta…": ["Carpeta…", "Folder…"],
  "Els subtítols sempre són de català.": ["Los subtítulos siempre son en catalán: el audio tiene que estar en catalán.", "Subtitles are always in Catalan: the audio must be in Catalan."],
  "Vídeo, YouTube, Premiere, DaVinci, CapCut": ["Vídeo, YouTube, Premiere, DaVinci, CapCut", "Video, YouTube, Premiere, DaVinci, CapCut"],
  "Web i reproductors HTML5": ["Web y reproductores HTML5", "Web and HTML5 players"],
  "Text corregut, per llegir o editar": ["Texto seguido, para leer o editar", "Plain text, to read or edit"],
  "Paraula a paraula, per a xarxes": ["Palabra a palabra, para redes", "Word by word, for social media"],
  "Amb el temps de cada paraula": ["Con el tiempo de cada palabra", "With the timing of every word"],
  "Transductor de NeMo en ONNX o Whisper de faster-whisper": ["Transductor de NeMo en ONNX o Whisper de faster-whisper", "NeMo transducer in ONNX, or Whisper in faster-whisper format"],
  "En cua": ["En cola", "Queued"],
  "Fent-ho": ["Haciéndolo", "Working"],
  "Error": ["Error", "Error"],
  "Pujant": ["Subiendo", "Uploading"],
  "{n} fitxer": ["{n} archivo", "{n} file"],
  "{n} fitxers": ["{n} archivos", "{n} files"],
  ", {n} fet": [", {n} hecho", ", {n} done"],
  ", {n} fets": [", {n} hechos", ", {n} done"],
  "Esperant el seu torn": ["Esperando su turno", "Waiting its turn"],
  "A punt per fer": ["Listo para hacer", "Ready"],
  "Baixa {name}": ["Descarga {name}", "Download {name}"],
  "{name} · obre la carpeta": ["{name} · abre la carpeta", "{name} · open the folder"],
  "Obre la carpeta": ["Abrir la carpeta", "Open the folder"],
  "Carpeta": ["Carpeta", "Folder"],
  "Treu de la llista": ["Quitar de la lista", "Remove from the list"],
  "Treu {name} de la llista": ["Quitar {name} de la lista", "Remove {name} from the list"],
  "Treballant…": ["Trabajando…", "Working…"],
  "Fes els subtítols": ["Hacer los subtítulos", "Make subtitles"],
  "Aturant…": ["Deteniendo…", "Stopping…"],
  "Atura": ["Detener", "Stop"],
  "{n} de {total}": ["{n} de {total}", "{n} of {total}"],
  "Tot fet.": ["Todo hecho.", "All done."],
  "Al costat de cada fitxer": ["Junto a cada archivo", "Next to each file"],
  "Els subtítols es fan aquí mateix, sense internet, i es desen a {where}.": ["Los subtítulos se hacen aquí mismo, sin internet, y se guardan en {where}. El audio tiene que estar en catalán.", "Subtitles are made right here, offline, and saved in {where}. The audio must be in Catalan."],
  "Els subtítols es fan aquí mateix, sense internet, i es desen al costat del fitxer.": ["Los subtítulos se hacen aquí mismo, sin internet, y se guardan junto al archivo. El audio tiene que estar en catalán.", "Subtitles are made right here, offline, and saved next to the file. The audio must be in Catalan."],
  "Cap format": ["Ningún formato", "No format"],
  "Puntuació": ["Puntuación", "Punctuation"],
  "Xifres": ["Cifras", "Figures"],
  "queden uns {n} s": ["quedan unos {n} s", "about {n} s left"],
  "queden uns {n} min": ["quedan unos {n} min", "about {n} min left"],
  "S'ha perdut la connexió amb el programa. Torna'l a obrir.": ["Se ha perdido la conexión con el programa. Vuelve a abrirlo.", "Lost the connection to the program. Please open it again."],
};
let LANG = "ca";
function t(text, vars) {
  const pair = LANG === "ca" ? null : T[text];
  let out = pair ? pair[LANG === "es" ? 0 : 1] : text;
  if (vars) for (const [k, v] of Object.entries(vars)) out = out.replaceAll(`{${k}}`, v);
  return out;
}
// Els textos fixos de la pàgina porten data-t (el text) o data-t-title / data-t-placeholder.
function applyLang() {
  document.documentElement.lang = LANG;
  for (const e of document.querySelectorAll("[data-t]")) {
    if (!e.dataset.ca) e.dataset.ca = e.textContent;
    e.textContent = t(e.dataset.ca);
  }
  for (const e of document.querySelectorAll("[data-t-title]")) {
    e.title = t(e.dataset.tTitle);
    if (e.hasAttribute("aria-label")) e.setAttribute("aria-label", e.title);
  }
  for (const e of document.querySelectorAll("[data-t-placeholder]")) {
    e.placeholder = t(e.dataset.tPlaceholder);
    e.setAttribute("aria-label", t("Un altre model"));
  }
}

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
  const other = el("option", null, t("Un altre model…"));
  other.value = "custom";
  sel.append(other);
  if (prefs.model !== "custom" && !state.models.some((m) => m.id === prefs.model)) prefs.model = state.models[0].id;
  sel.value = prefs.model;
  const custom = $("customModel");
  custom.value = prefs.custom || "";
  const showCustom = () => {
    $("customRow").hidden = sel.value !== "custom";
    const m = state.models.find((x) => x.id === sel.value);
    $("modelNote").textContent = m ? m.note : t("Transductor de NeMo en ONNX o Whisper de faster-whisper");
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
    b.title = t(FORMAT_INFO[f] || "");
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
  document.title = t("FABRA Subtítols") + " " + state.version;

  const langSel = $("lang");
  langSel.replaceChildren();
  for (const l of state.langs) {
    const o = el("option", null, l.name);
    o.value = l.id;
    langSel.append(o);
  }
  langSel.value = LANG;
  langSel.onchange = async () => {
    const r = await api("set_lang", { lang: langSel.value });
    LANG = r.lang || langSel.value;
    await refresh();
    applyLang();
    buildOptions();
    render();
  };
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
const PILL = { waiting: "En cua", working: "Fent-ho", done: "Fet", error: "Error", uploading: "Pujant" };  // es tradueixen amb t()

function icon(name, cls) {
  const s = el("span", cls);
  s.innerHTML = ICONS[name];  // SVG fixos d'aquí dalt, mai text de l'usuari
  return s;
}

function left(seconds) {
  if (seconds == null) return "";
  if (seconds < 60) return t("queden uns {n} s", { n: Math.max(5, Math.round(seconds / 5) * 5) });
  return t("queden uns {n} min", { n: Math.round(seconds / 60) });
}

function render() {
  const items = [...state.items, ...uploads];
  const browser = state.mode === "browser";
  $("drop").hidden = items.length > 0;
  $("listWrap").hidden = items.length === 0;
  const pending = items.filter((i) => i.status === "waiting" || i.status === "error").length;
  const done = items.filter((i) => i.status === "done").length;
  $("count").textContent = t(items.length === 1 ? "{n} fitxer" : "{n} fitxers", { n: items.length })
    + (done ? t(done === 1 ? ", {n} fet" : ", {n} fets", { n: done }) : "");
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
      const e = el("span", "err", it.error || t("Error"));
      e.title = it.error || "";
      sub.append(e);
    } else {
      sub.append(el("span", null, t(state.running ? "Esperant el seu torn" : "A punt per fer")));
    }
    meta.append(sub);
    li.append(meta);

    const right = el("div", "right");
    if (it.status === "done") {
      for (const name of it.outputs) {
        const a = el("a", "out", name.split(".").pop().toUpperCase());
        if (browser) {
          a.title = t("Baixa {name}", { name });
          a.href = `/api/download?id=${it.id}&f=${encodeURIComponent(name)}&t=${encodeURIComponent(TOKEN)}`;
          a.download = name;
        } else {
          a.title = t("{name} · obre la carpeta", { name });
          a.href = "#";
          a.onclick = (e) => { e.preventDefault(); api("open_folder", { id: it.id }); };
        }
        right.append(a);
      }
      if (!browser) {
        const f = el("button", "out folder");
        f.type = "button";
        f.title = it.folder || t("Obre la carpeta");
        f.append(icon("folder"), document.createTextNode(t("Carpeta")));
        f.onclick = () => api("open_folder", { id: it.id });
        right.append(f);
      }
    }
    right.append(el("span", "pill " + it.status, PILL[it.status] ? t(PILL[it.status]) : it.status));
    if (it.status !== "working" && it.status !== "uploading") {
      const x = el("button", "x", "×");
      x.type = "button";
      x.title = t("Treu de la llista");
      x.setAttribute("aria-label", t("Treu {name} de la llista", { name: it.name }));
      x.onclick = () => api("remove", { id: it.id }).then(refresh);
      right.append(x);
    }
    li.append(right);
    list.append(li);
  }

  const running = state.running || uploads.length > 0;
  $("bottom").hidden = items.length === 0 && !flash && !state.message;
  $("start").disabled = running || pending === 0;
  $("start").textContent = t(state.running ? "Treballant…" : "Fes els subtítols");
  $("stop").hidden = !state.running;
  $("stop").disabled = !!state.stopping;
  $("stop").textContent = t(state.stopping ? "Aturant…" : "Atura");
  const status = $("status");
  status.classList.remove("err");
  if (flash) { status.textContent = flash; status.classList.add("err"); }
  else if (state.message) status.textContent = state.message;
  else if (state.running) {
    const n = items.filter((i) => i.status === "done").length;
    const total = items.filter((i) => ["done", "working", "waiting"].includes(i.status)).length;
    status.textContent = t("{n} de {total}", { n: Math.min(n + 1, total), total });
  } else status.textContent = pending === 0 && done ? t("Tot fet.") : "";

  const where = state.out_dir || (browser ? state.out_default : null);
  $("folder").textContent = where || t("Al costat de cada fitxer");
  $("folder").title = where || "";
  $("changeFolder").textContent = t(browser ? "Obre la carpeta" : state.out_dir ? "Al costat de cada fitxer" : "Canvia…");
  $("dropNote").textContent = where
    ? t("Els subtítols es fan aquí mateix, sense internet, i es desen a {where}.", { where })
    : t("Els subtítols es fan aquí mateix, sense internet, i es desen al costat del fitxer.");
  paintSummary();
}

// El resum de sota la llista: què es farà, d'un cop d'ull. Un clic obre les opcions.
function paintSummary() {
  if (!state) return;
  const chips = $("chips");
  chips.replaceChildren();
  if (!prefs.formats.length) chips.append(el("span", "chip warn", t("Cap format")));
  for (const f of state.formats) if (prefs.formats.includes(f)) chips.append(el("span", "chip fmt-chip", f.toUpperCase()));
  if (prefs.punctuation) chips.append(el("span", "chip", t("Puntuació")));
  if (prefs.digits) chips.append(el("span", "chip", t("Xifres")));
  const m = state.models.find((x) => x.id === prefs.model);
  chips.append(el("span", "chip", m ? m.name : prefs.custom || t("Un altre model")));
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
    $("status").textContent = t("S'ha perdut la connexió amb el programa. Torna'l a obrir.");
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
    LANG = state.lang || "ca";
    applyLang();
    buildOptions();
    render();
  }
  poll();
});
