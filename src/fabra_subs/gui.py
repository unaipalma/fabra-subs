"""Finestra senzilla: arrossega vídeos o àudios i en surten els subtítols.

Pensada per a qui no vol obrir cap terminal. Fa servir tkinter (ve amb Python) i,
si hi és, tkinterdnd2 per poder arrossegar fitxers a la finestra.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__

MEDIA = ("*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.ogg *.opus *.flac *.aac *.wma *.mpg *.mpeg")
FORMAT_LABELS = [("srt", "SRT (vídeo, YouTube, Premiere, DaVinci)"), ("vtt", "VTT (web)"),
                 ("txt", "TXT (text corregut)"), ("ass", "ASS (paraula a paraula, xarxes)"),
                 ("json", "JSON (amb temps per paraula)")]


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.files: list[Path] = []
        self.events: queue.Queue = queue.Queue()
        self.pipe = None
        self.pipe_key = None
        self.worker: threading.Thread | None = None
        self.last_dir: Path | None = None

        root.title(f"FABRA · Subtítols en català  {__version__}")
        root.minsize(620, 520)
        pad = {"padx": 10, "pady": 6}

        top = ttk.Frame(root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Subtítols en català", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        ttk.Label(top, text="Arrossega aquí vídeos o àudios, o afegeix-los amb el botó. "
                            "Tot es fa al teu ordinador.").pack(anchor="w")

        box = ttk.Frame(root)
        box.pack(fill="both", expand=True, **pad)
        self.listbox = tk.Listbox(box, height=7, selectmode="extended")
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.listbox.yview)
        sb.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=sb.set)
        self.listbox.insert("end", "  ⤓  Deixa anar els fitxers aquí")

        btns = ttk.Frame(root)
        btns.pack(fill="x", **pad)
        ttk.Button(btns, text="Afegeix fitxers…", command=self.add_dialog).pack(side="left")
        ttk.Button(btns, text="Treu", command=self.remove_selected).pack(side="left", padx=6)

        opts = ttk.LabelFrame(root, text="Què vols")
        opts.pack(fill="x", **pad)
        self.formats = {}
        for i, (key, label) in enumerate(FORMAT_LABELS):
            var = tk.BooleanVar(value=key == "srt")
            self.formats[key] = var
            ttk.Checkbutton(opts, text=label, variable=var).grid(row=i // 2, column=i % 2, sticky="w", padx=6)
        self.punct = tk.BooleanVar(value=True)
        self.digits = tk.BooleanVar(value=True)
        self.speakers = tk.BooleanVar(value=False)
        r = (len(FORMAT_LABELS) + 1) // 2
        ttk.Checkbutton(opts, text="Puntuació i majúscules", variable=self.punct).grid(row=r, column=0, sticky="w", padx=6)
        ttk.Checkbutton(opts, text="Números en xifres (de l'11 amunt)", variable=self.digits).grid(
            row=r, column=1, sticky="w", padx=6)
        ttk.Checkbutton(opts, text="Qui parla (experimental)", variable=self.speakers).grid(
            row=r + 1, column=0, sticky="w", padx=6)

        out = ttk.Frame(root)
        out.pack(fill="x", **pad)
        ttk.Label(out, text="Desa a:").pack(side="left")
        self.out_dir = tk.StringVar(value="")
        self.out_label = ttk.Label(out, text="la mateixa carpeta que cada fitxer")
        self.out_label.pack(side="left", padx=6)
        ttk.Button(out, text="Canvia…", command=self.choose_out).pack(side="right")

        run = ttk.Frame(root)
        run.pack(fill="x", **pad)
        self.go = ttk.Button(run, text="Fes els subtítols", command=self.start)
        self.go.pack(side="left")
        self.open_btn = ttk.Button(run, text="Obre la carpeta", command=self.open_folder, state="disabled")
        self.open_btn.pack(side="left", padx=6)
        self.bar = ttk.Progressbar(run, mode="determinate")
        self.bar.pack(side="left", fill="x", expand=True, padx=(10, 0))

        self.log = tk.Text(root, height=7, state="disabled", wrap="word")
        self.log.pack(fill="both", **pad)

        ttk.Label(root, text="Model FABRA STT v1 (CC BY 4.0) · Unai Palma · basat en AINA (BSC)",
                  foreground="#666").pack(anchor="w", padx=10, pady=(0, 8))

        self._enable_drop()
        root.after(100, self.poll)

    # --- fitxers ---------------------------------------------------------
    def _enable_drop(self) -> None:
        try:
            from tkinterdnd2 import DND_FILES

            self.listbox.drop_target_register(DND_FILES)
            self.listbox.dnd_bind("<<Drop>>", lambda e: self.add(self.root.tk.splitlist(e.data)))
        except Exception:
            self.listbox.delete(0, "end")
            self.listbox.insert("end", "  Fes servir «Afegeix fitxers…» per triar els fitxers")

    def add(self, paths) -> None:
        if not self.files:
            self.listbox.delete(0, "end")
        for p in map(Path, paths):
            if p.is_dir():
                continue
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", str(p))

    def add_dialog(self) -> None:
        paths = filedialog.askopenfilenames(title="Tria vídeos o àudios",
                                            filetypes=[("Vídeo i àudio", MEDIA), ("Tots", "*.*")])
        self.add(paths)

    def remove_selected(self) -> None:
        for i in reversed(self.listbox.curselection()):
            if i < len(self.files):
                self.files.pop(i)
                self.listbox.delete(i)

    def choose_out(self) -> None:
        d = filedialog.askdirectory(title="Carpeta on desar els subtítols")
        if d:
            self.out_dir.set(d)
            self.out_label.config(text=d)

    def open_folder(self) -> None:
        if not self.last_dir:
            return
        if sys.platform.startswith("win"):
            os.startfile(self.last_dir)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(self.last_dir)])
        else:
            subprocess.Popen(["xdg-open", str(self.last_dir)])

    # --- feina ------------------------------------------------------------
    def say(self, msg: str) -> None:
        self.events.put(("log", msg))

    def start(self) -> None:
        fmts = [k for k, v in self.formats.items() if v.get()]
        if not self.files:
            messagebox.showinfo("FABRA", "Afegeix primer algun vídeo o àudio.")
            return
        if not fmts:
            messagebox.showinfo("FABRA", "Tria almenys un format.")
            return
        self.go.config(state="disabled")
        self.open_btn.config(state="disabled")
        job = (list(self.files), fmts, self.punct.get(), self.digits.get(), self.speakers.get(), self.out_dir.get())
        self.worker = threading.Thread(target=self.work, args=job, daemon=True)
        self.worker.start()

    def work(self, files, fmts, punct, digits, speakers, out_dir) -> None:
        from .pipeline import Options, Pipeline, hms

        try:
            key = (punct,)
            if self.pipe is None or self.pipe_key != key:
                self.pipe = Pipeline(Options(punctuation=punct), say=self.say)
                self.pipe_key = key
            self.pipe.opts.numbers = "digits" if digits else "words"
            self.pipe.opts.speakers = -1 if speakers else None
            for n, src in enumerate(files, 1):
                self.events.put(("file", (n, len(files))))
                res = self.pipe.run(src, progress=lambda d, t: self.events.put(("progress", (n, len(files), d, t))))
                folder = Path(out_dir) if out_dir else src.parent
                folder.mkdir(parents=True, exist_ok=True)
                for fmt in fmts:
                    target = folder / f"{src.stem}.{fmt}"
                    target.write_text(self.pipe.render(res, fmt), encoding="utf-8")
                    self.say(f"  ✓ {target.name}")
                self.say(f"  fet en {hms(res.elapsed)} ({res.speed:.1f}× temps real)")
                self.last_dir = folder
            self.events.put(("done", None))
        except Exception as e:
            self.events.put(("error", f"{e}\n\n{traceback.format_exc(limit=3)}"))

    def poll(self) -> None:
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "log":
                    self.log.config(state="normal")
                    self.log.insert("end", data + "\n")
                    self.log.see("end")
                    self.log.config(state="disabled")
                elif kind == "progress":
                    n, nf, d, t = data
                    self.bar["value"] = 100 * ((n - 1) + d / max(t, 1)) / nf
                elif kind == "done":
                    self.bar["value"] = 100
                    self.go.config(state="normal")
                    self.open_btn.config(state="normal")
                    self.say("Tot fet.")
                elif kind == "error":
                    self.go.config(state="normal")
                    messagebox.showerror("FABRA", f"Hi ha hagut un error:\n{data}")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


def main() -> None:
    # Amb l'executable de finestra (PyInstaller --windowed) no hi ha consola: sys.stdout i
    # sys.stderr són None i qualsevol print o barra de progrés (huggingface_hub) petaria.
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    if os.environ.get("FABRA_SUBS_SELFTEST"):  # per a la CI: comprova l'executable sense obrir la finestra
        from .selftest import run

        run()
        import tkinter  # noqa: F401
        import tkinterdnd2  # noqa: F401
        sys.exit(0)
    try:
        from tkinterdnd2 import TkinterDnD

        root = TkinterDnD.Tk()
    except Exception:
        root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
