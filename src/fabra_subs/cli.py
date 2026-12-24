"""fabra-subs: subtítols en català per a qualsevol àudio o vídeo, amb el model FABRA."""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import sys
import time
from pathlib import Path

from . import __version__
from .subtitles import FORMATS, Layout

MEDIA_EXT = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac",
             ".wma", ".mpg", ".mpeg", ".m4v", ".3gp", ".ts", ".mts"}

EXAMPLES = """\
exemples:
  fabra-subs video.mp4                      video.srt al costat del vídeo
  fabra-subs video.mp4 -f srt,vtt,txt       diversos formats d'una vegada
  fabra-subs reel.mp4 -f ass                paraula a paraula, per a xarxes
  fabra-subs classes/ -o subtitols/         tots els vídeos i àudios d'una carpeta
  fabra-subs reunio.m4a -f txt --speakers auto
  fabra-subs nota.ogg -f txt --stdout       el text per pantalla
  fabra-subs entrevista.mp4 -m aina         amb un altre model (fabra-subs --models)

La primera vegada es baixen els models (uns 700 MB amb FABRA). Després tot funciona sense internet.
Més informació: https://github.com/unaipalma/fabra-subs"""


# argparse escriu els seus missatges en anglès: aquí els posem en català.
_CA = {
    "usage: ": "ús: ",
    "positional arguments": "entrada",
    "options": "opcions",
    "optional arguments": "opcions",
    "show this help message and exit": "mostra aquesta ajuda",
    "show program's version number and exit": "mostra la versió",
    "unrecognized arguments: %s": "no entenc aquests arguments: %s",
    "expected one argument": "hi falta el valor",
    "expected at most one argument": "com a molt un valor",
    "expected at least one argument": "com a mínim un valor",
    "expected %s argument": "calen %s valors",
    "expected %s arguments": "calen %s valors",
    "invalid choice: %(value)r (choose from %(choices)s)": "«%(value)s» no és vàlid (tria entre %(choices)s)",
    "invalid %(type)s value: %(value)r": "«%(value)s» no és un valor vàlid",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s: %(message)s",
    "the following arguments are required: %s": "falten aquests arguments: %s",
    "ambiguous option: %(option)s could match %(matches)s": "%(option)s és ambigu: pot ser %(matches)s",
    "not allowed with argument %s": "no es pot fer servir amb %s",
    "ignored explicit argument %r": "s'ignora el valor %r",
    "%(prog)s: error: %(message)s\n": "%(prog)s: error: %(message)s\nEscriu «fabra-subs -h» per veure'n l'ajuda.\n",
}
argparse._ = lambda text: _CA.get(text, text)  # type: ignore[attr-defined]
argparse.ngettext = lambda one, many, n: _CA.get(one if n == 1 else many, one if n == 1 else many)  # type: ignore[attr-defined]


class _Help(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog):
        super().__init__(prog, max_help_position=30, width=min(100, shutil.get_terminal_size().columns))

    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, "ús: ")



def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="fabra-subs", formatter_class=_Help, add_help=False, epilog=EXAMPLES,
        description="Subtítols en català (SRT, VTT, ASS, TXT o JSON) per a qualsevol vídeo o àudio, amb el model "
                    "FABRA.\nTot es fa al teu ordinador.",
    )
    p._positionals.title = "entrada"
    p.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("inputs", nargs="*", metavar="FITXER", help="vídeos, àudios o carpetes (qualsevol format que llegeixi ffmpeg)")

    out = p.add_argument_group("sortida")
    out.add_argument("-f", "--format", default="srt", metavar="FORMATS",
                     help=f"separats per comes: {', '.join(FORMATS)} (per defecte: srt)")
    out.add_argument("-o", "--output-dir", type=Path, default=None, metavar="CARPETA",
                     help="on es desen (per defecte, al costat de cada fitxer)")
    out.add_argument("--stdout", action="store_true", help="escriu el resultat per pantalla en lloc d'un fitxer")
    out.add_argument("--overwrite", action="store_true", help="sobreescriu els fitxers que ja existeixin")

    text = p.add_argument_group("text")
    text.add_argument("--no-punctuation", action="store_true",
                      help="sense puntuació ni majúscules (tal com el dona el model)")
    text.add_argument("--numbers", default="digits", choices=["digits", "words"],
                      help="digits (per defecte): de l'11 amunt, percentatges i decimals en xifres; "
                           "words: en lletres, tal com es diuen")
    text.add_argument("--speakers", default=None, metavar="N|auto",
                      help="experimental: qui parla. «auto» ho detecta (fins a 8 veus) o digues quantes n'hi ha. "
                           "Afegeix [P1], [P2]… al SRT i «Parlant 1:» al TXT")

    subs = p.add_argument_group("subtítols")
    subs.add_argument("--max-chars", type=int, default=42, metavar="N", help="caràcters per línia (per defecte: 42)")
    subs.add_argument("--max-lines", type=int, default=2, metavar="N", help="línies per subtítol (per defecte: 2)")
    subs.add_argument("--max-duration", type=float, default=6.0, metavar="S",
                      help="segons com a màxim per subtítol (per defecte: 6)")

    eng = p.add_argument_group("model i rendiment")
    eng.add_argument("-m", "--model", default=None,
                     help="fabra (per defecte), aina o whisper; o una carpeta o un repo de Hugging Face")
    eng.add_argument("--models", action="store_true", help="llista els models provats, amb la llicència i la mida")
    eng.add_argument("--precision", default="fp32", choices=["fp32", "int8"],
                     help="int8: 140 MB en lloc de 480 MB, una mica pitjor (per defecte: fp32; Whisper sempre és int8)")
    eng.add_argument("--threads", type=int, default=None, metavar="N", help="fils de CPU (per defecte: tots)")
    eng.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"],
                     help="cuda necessita la versió GPU de sherpa-onnx (per defecte: auto)")
    eng.add_argument("--engine", default="onnx", choices=["onnx", "nemo"],
                     help="nemo: el .nemo original amb PyTorch, cal fabra-subs[nemo] (per defecte: onnx)")
    eng.add_argument("--decoding", default="greedy", choices=["greedy", "greedy_batch"], help=argparse.SUPPRESS)
    eng.add_argument("--batch-size", type=int, default=None, help=argparse.SUPPRESS)
    eng.add_argument("--chunk", type=float, default=20.0, help=argparse.SUPPRESS)
    eng.add_argument("--punct-model", default=None, help=argparse.SUPPRESS)

    misc = p.add_argument_group("altres")
    misc.add_argument("-q", "--quiet", action="store_true", help="no mostris res llevat dels errors")
    misc.add_argument("--version", action="version", version=f"%(prog)s {__version__}", help="mostra la versió")
    misc.add_argument("-h", "--help", action="help", help="mostra aquesta ajuda")

    args = p.parse_args(argv)
    if args.selftest or args.models:
        return args
    if not args.inputs:
        p.print_help(sys.stderr)
        sys.exit(2)

    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad or not formats:
        p.error(f"format desconegut: {', '.join(bad) or '(buit)'}. Tria entre: {', '.join(FORMATS)}")
    if not 5 <= args.chunk <= 30:
        p.error("--chunk ha d'estar entre 5 i 30 segons (el model s'ha afinat amb clips de fins a 30 s)")
    if args.speakers is not None:
        if args.speakers == "auto":
            args.speakers = -1
        elif args.speakers.isdigit() and int(args.speakers) >= 1:
            args.speakers = int(args.speakers)
        else:
            p.error("--speakers ha de ser un número (1, 2, 3…) o «auto»")
    args.formats = formats
    args.files, args.missing = expand_inputs(args.inputs)
    if args.stdout and (len(formats) != 1 or len(args.files) != 1):
        p.error("--stdout només funciona amb un fitxer i un format")
    return args


def expand_inputs(inputs: list[str]) -> tuple[list[Path], list[str]]:
    """Fitxers, carpetes (els vídeos i àudios de dins) i comodins (a Windows la consola no els expandeix)."""
    files: list[Path] = []
    missing: list[str] = []
    for raw in inputs:
        matches = sorted(glob.glob(raw)) if glob.has_magic(raw) else [raw]
        if not matches:
            missing.append(raw)
        for m in matches:
            path = Path(m)
            if path.is_dir():
                files += sorted(q for q in path.rglob("*") if q.is_file() and q.suffix.lower() in MEDIA_EXT)
            elif path.is_file():
                files.append(path)
            else:
                missing.append(raw)
    seen: set[Path] = set()
    unique = [f for f in files if not (f.resolve() in seen or seen.add(f.resolve()))]
    return unique, missing


def _safe_console() -> str:
    """La consola de Windows sovint és cp1252: res de petar per un caràcter que no hi càpiga.

    Torna el símbol de «fet» que es pot escriure en aquesta consola.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream.isatty():
                stream.reconfigure(errors="replace")
            else:  # cap a un fitxer o un altre programa: sempre UTF-8, com els subtítols
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    import logging
    import warnings

    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore", module="huggingface_hub")
    try:
        "✓━─".encode(sys.stderr.encoding or "utf-8")
        return "✓"
    except (UnicodeEncodeError, LookupError):
        return "OK"


class Console:
    """El que es veu mentre treballa. Amb una terminal de veritat, una barra que es va omplint;
    si la sortida va a un fitxer o a un altre programa, només línies senceres."""

    def __init__(self, quiet: bool, ok: str):
        self.quiet = quiet
        self.ok = ok
        self.tty = sys.stderr.isatty() and not quiet
        self.color = self.tty and os.environ.get("NO_COLOR") is None and (os.name != "nt" or _enable_vt())
        self.fill, self.empty = ("━", "─") if ok == "✓" else ("#", "-")
        self.width = max(10, min(28, shutil.get_terminal_size().columns - 60))
        self.line = ""

    def _c(self, code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if self.color else s

    def dim(self, s: str) -> str:
        return self._c("2", s)

    def bold(self, s: str) -> str:
        return self._c("1", s)

    def say(self, msg: str) -> None:
        if not self.quiet:
            self._clear()
            print(msg, file=sys.stderr, flush=True)

    def error(self, msg: str) -> None:
        self._clear()
        print(self._c("31", "error: ") + msg, file=sys.stderr, flush=True)

    def bar(self, label: str, frac: float, extra: str = "") -> None:
        if not self.tty:
            return
        n = round(frac * self.width)
        bar = self.fill * n + self.dim(self.empty * (self.width - n))
        self.line = f"  {label}  {bar} {round(frac * 100):3d} %  {extra}"
        print("\r" + self.line + "\033[K", end="", file=sys.stderr, flush=True)

    def _clear(self) -> None:
        if self.line:
            print("\r\033[K", end="", file=sys.stderr, flush=True)
            self.line = ""


def _enable_vt() -> bool:
    """Colors a la consola de Windows 10/11."""
    try:
        import ctypes

        kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel.GetStdHandle(-12)
        mode = ctypes.c_uint32()
        return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode))
                    and kernel.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def _fit(name: str, width: int = 28) -> str:
    return name if len(name) <= width else name[: width - 1] + "…"


def main(argv: list[str] | None = None) -> int:
    ok = _safe_console()
    args = parse_args(argv)
    if args.selftest:
        from .selftest import run

        for line in run():
            print(f"{ok} {line}")
        return 0
    if args.models:
        from .models import table

        print(table())
        return 0
    from .audio import AudioError

    con = Console(args.quiet, ok)
    for m in args.missing:
        con.error(f"no trobo «{m}»")
    if not args.files:
        if not args.missing:
            con.error("no hi ha cap vídeo ni àudio")
        return 2

    jobs = []
    for src in args.files:
        out_dir = args.output_dir or src.parent
        targets = {fmt: out_dir / f"{src.stem}.{fmt}" for fmt in args.formats}
        if not args.stdout and not args.overwrite:
            existing = [t.name for t in targets.values() if t.exists()]
            if existing:
                con.say(con.dim(f"  {src.name}: ja hi ha {', '.join(existing)}, me'l salto (--overwrite per refer-lo)"))
                continue
        jobs.append((src, targets))
    if not jobs:
        return 0

    from .pipeline import Options, Pipeline, hms

    opts = Options(
        engine=args.engine, model=args.model, precision=args.precision, device=args.device,
        decoding=args.decoding, threads=args.threads, punctuation=not args.no_punctuation,
        punct_model=args.punct_model, numbers=args.numbers, speakers=args.speakers, chunk=args.chunk,
        batch_size=args.batch_size,
        layout=Layout(max_chars=args.max_chars, max_lines=args.max_lines, max_duration=args.max_duration),
    )
    try:
        pipe = Pipeline(opts, say=lambda m: con.say(con.dim(m)))
    except Exception as e:
        con.error(f"no he pogut carregar el model: {e}")
        return 1
    extras = [x for x, on in (("puntuació", pipe.punctuator is not None),
                              ("puntuació del model", pipe.own_punctuation is True and opts.punctuation),
                              ("números en xifres", args.numbers == "digits"),
                              ("qui parla", args.speakers is not None)) if on]
    con.say(f"{con.bold('fabra-subs')} {__version__} · {pipe.model_label} · {pipe.asr.device.upper()}"
            + (con.dim(" · " + ", ".join(extras)) if extras else ""))

    failures = 0
    total_audio = total_time = 0.0
    width = min(28, max(len(s.name) for s, _ in jobs))
    for n, (src, targets) in enumerate(jobs, 1):
        label = _fit(src.name, width).ljust(width)
        t0 = time.time()

        def progress(done: int, total: int) -> None:
            el = time.time() - t0
            con.bar(label, done / max(total, 1), con.dim(hms(el)))

        con.bar(label, 0.0)
        try:
            result = pipe.run(src, progress=progress)
        except AudioError as e:
            con.error(f"{src.name}: {e}")
            failures += 1
            continue
        except Exception as e:  # un fitxer dolent no atura els altres
            con.error(f"{src.name}: error inesperat ({e.__class__.__name__}: {e}). Si es repeteix, obre una incidència a GitHub.")
            failures += 1
            continue
        written = []
        for fmt, target in targets.items():
            text = pipe.render(result, fmt)
            if args.stdout:
                sys.stdout.write(text)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                written.append(target)
        total_audio += result.duration
        total_time += result.elapsed
        if written:
            where = written[0].parent
            names = ", ".join(t.name for t in written)
            shown = names if where == src.parent else f"{names} {con.dim('a ' + str(where))}"
            con.say(f"  {con._c('32', ok)} {label}  {con.dim(hms(result.duration).rjust(10))}  → {shown}")
        if not result.exact_times:
            con.say(con.dim("    avís: aquesta versió de NeMo no dona temps per paraula; els temps són aproximats"))

    done = len(jobs) - failures
    if done and not args.stdout:
        speed = total_audio / total_time if total_time else 0
        con.say(con.dim(f"Fet: {done} {'fitxer' if done == 1 else 'fitxers'}, {hms(total_audio)} d'àudio en "
                        f"{hms(total_time)} ({speed:.0f}× més ràpid que el temps real)."))
    return 1 if failures else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
