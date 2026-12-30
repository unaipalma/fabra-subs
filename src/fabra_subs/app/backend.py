"""Estat i feina de la finestra: la llista de fitxers, les opcions i el fil que fa els subtítols.

No sap res de la interfície: la pàgina (`static/`) li parla per HTTP a través de `server.py`, tant si
s'obre dins d'una finestra pròpia (pywebview) com al navegador.
"""

from __future__ import annotations

import itertools
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from .. import __version__, i18n
from ..audio import AudioError
from ..i18n import _
from ..subtitles import FORMATS

MEDIA_EXT = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac",
             ".wma", ".mpg", ".mpeg", ".m4v", ".3gp", ".ts", ".mts"}


@dataclass(frozen=True)
class ModelChoice:
    id: str
    name: str
    note: str
    engine: str = "onnx"
    model: str | None = None   # None: el per defecte del motor
    size: str | None = None    # la baixada, per als que no són el per defecte

    def label(self) -> str:
        """La nota de sota el selector, en la llengua de l'eina."""
        note = _(self.note)
        return _("{note} · {size} la primera vegada", note=note, size=self.size) if self.size else note


def _choices() -> list[ModelChoice]:
    """La llista curta de models provats (models.CATALOG). El primer és el per defecte."""
    import importlib.util

    from ..models import CATALOG, WHISPER

    out = []
    for m in CATALOG:
        if m.kind == WHISPER and importlib.util.find_spec("faster_whisper") is None:
            continue  # instal·lat sense fabra-subs[whisper]
        first = m is CATALOG[0]
        out.append(ModelChoice(m.id, m.name, m.note, model=None if first else m.id, size=None if first else m.size))
    return out


MODELS = _choices()


@dataclass
class Item:
    id: int
    path: Path
    name: str
    uploaded: bool = False
    status: str = "waiting"      # waiting · working · done · error
    progress: float = 0.0
    duration: float | None = None
    outputs: list[str] = field(default_factory=list)
    folder: str | None = None
    error: str | None = None
    note: str | None = None
    started: float | None = None   # quan ha començat (per calcular el temps que queda)
    speed: float | None = None     # quantes vegades més ràpid que el temps real (la nota es fa en llegir-la)

    def eta(self, now: float | None = None) -> float | None:
        """Els segons que falten per acabar aquest fitxer, quan ja n'hi ha prou per calcular-ho."""
        if self.status != "working" or self.started is None or self.progress < 0.05:
            return None
        spent = (now or time.monotonic()) - self.started
        if spent < 2:
            return None
        return spent * (1 - self.progress) / self.progress

    def public(self) -> dict:
        return {"id": self.id, "name": self.name, "status": self.status, "progress": round(self.progress, 3),
                "duration": self.duration, "outputs": [Path(p).name for p in self.outputs],
                "folder": self.folder, "error": self.error,
                "note": speed_note(self.speed) if self.speed is not None else self.note,
                "eta": None if (e := self.eta()) is None else round(e)}


def default_out_dir() -> Path:
    """On van els subtítols dels fitxers pujats des del navegador (no en sabem la carpeta original)."""
    home = Path.home()
    base = home / "Downloads" if (home / "Downloads").is_dir() else home
    return base / "FABRA Subtitols"


def _pretty(path: Path) -> str:
    """El camí per mostrar-lo: amb ~ en lloc de la carpeta de l'usuari."""
    try:
        return "~" + os.sep + str(Path(path).relative_to(Path.home()))
    except ValueError:
        return str(path)


def open_in_file_manager(folder: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(folder)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])


class Stopped(Exception):
    """L'usuari ha premut «Atura»."""


class Backend:
    def __init__(self, mode: str = "browser"):
        self.mode = mode                      # "window" (pywebview) o "browser"
        self.items: list[Item] = []
        self.ids = itertools.count(1)
        self.lock = threading.Lock()
        self.worker: threading.Thread | None = None
        self.out_dir: Path | None = None      # None: al costat de cada fitxer
        self.message = ""                     # què fa ara mateix (es mostra sota el botó)
        self.pipe = None
        self.pipe_key = None
        self.loading = False
        self.upload_dir = Path(tempfile.mkdtemp(prefix="fabra-subs-"))
        self.window = None                    # pywebview, per als diàlegs natius
        self.last_seen = time.monotonic()     # l'última vegada que la pàgina ha preguntat l'estat
        self.stopping = threading.Event()     # «Atura»: para quan acabi el tros d'àudio que està fent

    # --- estat ------------------------------------------------------------
    def state(self) -> dict:
        self.last_seen = time.monotonic()
        with self.lock:
            return {
                "version": __version__,
                "mode": self.mode,
                "lang": i18n.lang(),
                "langs": [{"id": c, "name": i18n.NAMES[c]} for c in i18n.LANGS],
                "running": self.running,
                "stopping": self.stopping.is_set() and self.running,
                "message": self.message,
                "out_dir": _pretty(self.out_dir) if self.out_dir else None,
                "out_default": None if self.mode == "window" else _pretty(default_out_dir()),
                "items": [it.public() for it in self.items],
                "models": [{"id": m.id, "name": m.name, "note": m.label()} for m in MODELS],
                "formats": list(FORMATS),
            }

    @property
    def running(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    # --- fitxers ----------------------------------------------------------
    def add_paths(self, paths) -> int:
        added = 0
        with self.lock:
            known = {it.path for it in self.items}
            for p in paths:
                path = Path(p)
                if path.is_dir():
                    candidates = sorted(q for q in path.iterdir() if q.suffix.lower() in MEDIA_EXT)
                else:
                    candidates = [path]
                for q in candidates:
                    if not q.is_file():
                        continue
                    if q in known:  # ja hi és: si estava fet, es torna a fer (p. ex. amb un altre model)
                        for it in self.items:
                            if it.path == q and it.status == "done" and not self.running:
                                it.status, it.progress, it.note, it.outputs, it.speed = "waiting", 0.0, None, [], None
                                added += 1
                        continue
                    self.items.append(Item(next(self.ids), q, q.name))
                    known.add(q)
                    added += 1
        return added

    def add_upload(self, name: str, stream, length: int) -> None:
        safe = Path(name).name or "audio"
        folder = self.upload_dir / str(next(self.ids))
        folder.mkdir(parents=True)
        target = folder / safe
        left = length
        with open(target, "wb") as f:
            while left > 0:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        with self.lock:
            self.items.append(Item(next(self.ids), target, safe, uploaded=True))

    def remove(self, item_id: int) -> None:
        with self.lock:
            self.items = [it for it in self.items if it.id != item_id or it.status == "working"]

    def clear_done(self) -> None:
        with self.lock:
            self.items = [it for it in self.items if it.status not in ("done", "error")]

    # --- diàlegs natius (només a la finestra) ------------------------------
    def pick_files(self) -> int:
        if self.window is None:
            return 0
        import webview

        exts = ";".join(f"*{e}" for e in sorted(MEDIA_EXT))
        paths = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True,
                                               file_types=(_("Vídeo i àudio ({exts})", exts=exts), _("Tots els fitxers (*.*)")))
        return self.add_paths(paths or [])

    def pick_folder(self) -> str | None:
        if self.window is None:
            return None
        import webview

        res = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        if res:
            self.out_dir = Path(res[0] if isinstance(res, (list, tuple)) else res)
        return str(self.out_dir) if self.out_dir else None

    def reset_folder(self) -> None:
        self.out_dir = None

    def open_folder(self, item_id: int | None = None) -> None:
        folder = None
        with self.lock:
            for it in reversed(self.items):
                if (item_id is None or it.id == item_id) and it.folder:
                    folder = Path(it.folder)
                    break
        if folder is None:
            folder = self.out_dir or (default_out_dir() if self.mode == "browser" else None)
        if folder is not None and folder.is_dir():
            open_in_file_manager(folder)

    def output_path(self, item_id: int, name: str) -> Path | None:
        with self.lock:
            for it in self.items:
                if it.id == item_id:
                    for p in it.outputs:
                        if Path(p).name == name:
                            return Path(p)
        return None

    # --- feina ------------------------------------------------------------
    def start(self, opts: dict) -> str | None:
        """Comença els fitxers pendents. Torna un missatge d'error per a la pàgina, o None."""
        if self.running:
            return _("Ja s'està fent.")
        formats = [f for f in opts.get("formats", []) if f in FORMATS]
        if not formats:
            return _("Tria almenys un format.")
        with self.lock:
            todo = [it for it in self.items if it.status in ("waiting", "error")]
            for it in todo:
                it.status, it.progress, it.error, it.note = "waiting", 0.0, None, None
        if not todo:
            return _("Afegeix primer algun vídeo o àudio.")
        if opts.get("model") == "custom" and not str(opts.get("custom_model") or "").strip():
            return _("Escriu el repositori de Hugging Face o tria la carpeta del model.")
        self.stopping.clear()
        self.message = ""
        self.worker = threading.Thread(target=self._work, args=(todo, formats, opts), daemon=True)
        self.worker.start()
        return None

    def set_lang(self, code: str) -> str:
        """La llengua triada a la finestra: es desa i també la fa servir la consola."""
        return i18n.set_lang(code, remember=True)

    def stop(self) -> None:
        """Para la feina: el fitxer que s'estava fent i els que esperaven tornen a la cua."""
        if self.running:
            self.stopping.set()
            self.message = _("Aturant…")

    def pick_model_folder(self) -> str | None:
        if self.window is None:
            return None
        import webview

        res = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        return str(res[0] if isinstance(res, (list, tuple)) else res) if res else None

    def _say(self, msg: str) -> None:
        # Només es mostren els missatges de quan es preparen els models (baixades); la resta ja surt a la llista.
        msg = msg.strip().lstrip("·").strip()
        if msg and self.loading:
            self.message = msg

    def _pipeline(self, opts: dict):
        from ..pipeline import Options, Pipeline

        custom = str(opts.get("custom_model") or "").strip()
        if opts.get("model") == "custom" and custom:
            model = ModelChoice("custom:" + custom, custom, "", model=custom)
        else:
            model = next((m for m in MODELS if m.id == opts.get("model")), MODELS[0])
        punct = bool(opts.get("punctuation", True))
        key = (model.id, punct)
        if self.pipe is None or self.pipe_key != key:
            self.message = _("Preparant els models (la primera vegada es baixen, pot trigar una estona)…")
            kwargs = {"engine": model.engine, "punctuation": punct}
            if model.model:
                kwargs["model"] = model.model
            self.loading = True
            try:
                self.pipe = Pipeline(Options(**kwargs), say=self._say)
            finally:
                self.loading = False
            self.pipe_key = key
        self.pipe.opts.numbers = "digits" if opts.get("digits", True) else "words"
        self.pipe.opts.speakers = None  # qui parla només és a la CLI (--speakers)
        return self.pipe

    def _work(self, todo: list[Item], formats: list[str], opts: dict) -> None:
        try:
            pipe = self._pipeline(opts)
        except Exception as e:  # sense models no es pot fer res
            with self.lock:
                for it in todo:
                    it.status, it.error = "error", _("No s'ha pogut carregar el model: {e}", e=e)
            self.message = ""
            self.pipe, self.pipe_key = None, None
            traceback.print_exc()
            return
        for it in todo:
            if self.stopping.is_set():
                break
            with self.lock:
                if it not in self.items:   # l'han tret mentre esperava
                    continue
                it.status, it.started = "working", time.monotonic()
            self.message = ""  # la llista ja diu quin s'està fent
            try:
                def progress(done, total, it=it):
                    if self.stopping.is_set():
                        raise Stopped
                    it.progress = done / max(total, 1)

                res = pipe.run(it.path, progress=progress)
                if it.uploaded:
                    folder = self.out_dir or default_out_dir()
                else:
                    folder = self.out_dir or it.path.parent
                folder.mkdir(parents=True, exist_ok=True)
                outs = []
                for fmt in formats:
                    target = free_name(folder, it.path.stem, fmt)
                    target.write_text(pipe.render(res, fmt), encoding="utf-8")
                    outs.append(str(target))
                with self.lock:
                    it.outputs, it.folder, it.duration = outs, str(folder), res.duration
                    it.status, it.progress = "done", 1.0
                    it.speed = res.speed
            except Stopped:
                with self.lock:
                    it.status, it.progress, it.started = "waiting", 0.0, None
                break
            except Exception as e:
                traceback.print_exc()
                with self.lock:
                    it.status, it.error = "error", (
                        str(e) if isinstance(e, AudioError) else _("Error inesperat: {e}", e=f"{e.__class__.__name__}: {e}")
                    )
        self.message = _("Aturat. Els que falten són a la cua.") if self.stopping.is_set() else ""
        self.stopping.clear()
        self._release_later()

    def _release_later(self, after: float = 120.0) -> None:
        """Allibera la memòria dels models si en dos minuts no s'ha tornat a començar res."""
        self.finished_at = stamp = time.monotonic()

        def release():
            time.sleep(after)
            if not self.running and self.finished_at == stamp:
                import gc

                self.pipe, self.pipe_key = None, None
                gc.collect()

        threading.Thread(target=release, daemon=True).start()


def free_name(folder: Path, stem: str, fmt: str) -> Path:
    """«video.srt» o, si ja n'hi ha un, «video (2).srt», «video (3).srt»…: la finestra no esborra mai res."""
    target = folder / f"{stem}.{fmt}"
    n = 2
    while target.exists():
        target = folder / f"{stem} ({n}).{fmt}"
        n += 1
    return target


def speed_note(speed: float) -> str:
    if speed >= 1.5:
        return _("{speed}× més ràpid que el temps real", speed=f"{speed:.0f}")
    if speed >= 0.95:
        return _("més o menys al temps real")
    if speed <= 0:
        return ""
    slow = f"{1 / speed:.1f}"
    return _("{speed}× més lent que el temps real", speed=slow if i18n.lang() == "en" else slow.replace(".", ","))
