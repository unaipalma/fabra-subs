"""fabra-subs: subtítols en català per a qualsevol àudio o vídeo, amb el model FABRA."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .subtitles import FORMATS, Layout


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="fabra-subs",
        description="Genera subtítols en català (SRT, VTT, TXT o JSON) a partir d'àudio o vídeo amb el model FABRA.",
        epilog="Exemple: fabra-subs entrevista.mp4 -f srt,vtt -o subtitols/",
    )
    p.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("inputs", nargs="*", type=Path, help="fitxers d'àudio o vídeo (qualsevol format que llegeixi ffmpeg)")
    p.add_argument("-f", "--format", default="srt",
                   help="formats de sortida separats per comes: srt, vtt, txt, json (per defecte: srt)")
    p.add_argument("-o", "--output-dir", type=Path, default=None,
                   help="carpeta de sortida (per defecte, la mateixa que el fitxer d'entrada)")
    p.add_argument("--stdout", action="store_true", help="escriu el resultat per pantalla en lloc de fitxers")
    p.add_argument("--overwrite", action="store_true", help="sobreescriu fitxers que ja existeixin")
    p.add_argument("--engine", default="onnx", choices=["onnx", "nemo"],
                   help="motor: onnx (per defecte, sense PyTorch) o nemo (el .nemo original, cal fabra-subs[nemo])")
    p.add_argument("-m", "--model", default=None,
                   help="onnx: carpeta local o repo de HF amb encoder/decoder/joiner i tokens.txt; "
                        "nemo: fitxer .nemo o repo de HF (`usuari/repo[:fitxer.nemo]`). Per defecte: FABRA STT v1")
    p.add_argument("--precision", default="fp32", choices=["fp32", "int8"],
                   help="només onnx: fp32 (per defecte, 480 MB, igual que el .nemo) o int8 (140 MB, una mica pitjor)")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"],
                   help="dispositiu (per defecte: auto). Amb onnx, cuda necessita la versió GPU de sherpa-onnx")
    p.add_argument("--threads", type=int, default=None, help="només onnx: fils de CPU (per defecte: tots)")
    p.add_argument("--decoding", default="greedy", choices=["greedy", "greedy_batch"],
                   help="descodificació del RNNT (per defecte: greedy). greedy_batch és més ràpida, "
                        "però a NeMo 3.1 té un error que espatlla la transcripció de FABRA")
    p.add_argument("--no-punctuation", action="store_true",
                   help="no afegeixis puntuació ni majúscules (el text queda com el dona el model)")
    p.add_argument("--numbers", default="digits", choices=["digits", "words"],
                   help="digits (per defecte): de l'11 amunt, percentatges i decimals en xifres; "
                        "words: tal com els diu el model, en lletres")
    p.add_argument("--speakers", default=None, metavar="N|auto",
                   help="experimental: identifica qui parla. «auto» detecta quants n'hi ha (fins a 8), "
                        "o digues-ho tu (p. ex. 2). Afegeix [P1], [P2]… al SRT i «Parlant 1:» al TXT")
    p.add_argument("--punct-model", default=None, help=argparse.SUPPRESS)
    p.add_argument("--batch-size", type=int, default=8, help="trossos per lot (per defecte: 8)")
    p.add_argument("--chunk", type=float, default=20.0,
                   help="durada màxima en segons de cada tros que es passa al model (per defecte: 20)")
    p.add_argument("--max-chars", type=int, default=42, help="caràcters per línia (per defecte: 42)")
    p.add_argument("--max-lines", type=int, default=2, help="línies per subtítol (per defecte: 2)")
    p.add_argument("--max-duration", type=float, default=6.0, help="segons màxims per subtítol (per defecte: 6)")
    p.add_argument("-q", "--quiet", action="store_true", help="no mostris el progrés")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)
    if args.selftest:
        return args
    if not args.inputs:
        p.error("cal almenys un fitxer d'àudio o vídeo")

    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad or not formats:
        p.error(f"format desconegut: {', '.join(bad) or '(buit)'}. Tria entre: {', '.join(FORMATS)}")
    if args.stdout and (len(formats) != 1 or len(args.inputs) != 1):
        p.error("--stdout només funciona amb un fitxer i un format")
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
    return args


def _safe_console() -> str:
    """La consola de Windows sovint és cp1252: res de petar per un caràcter que no hi càpiga.

    Torna el símbol de «fet» que es pot escriure en aquesta consola.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        "✓".encode(sys.stderr.encoding or "utf-8")
        return "✓"
    except (UnicodeEncodeError, LookupError):
        return "OK"


def main(argv: list[str] | None = None) -> int:
    ok = _safe_console()
    args = parse_args(argv)
    if args.selftest:
        from .selftest import run

        for line in run():
            print(f"{ok} {line}")
        return 0
    from .asr import log
    from .audio import AudioError

    say = (lambda m: None) if args.quiet else log
    missing = [str(p) for p in args.inputs if not p.is_file()]
    if missing:
        log(f"error: no existeix: {', '.join(missing)}")
        return 2

    jobs = []
    for src in args.inputs:
        out_dir = args.output_dir or src.parent
        targets = {fmt: out_dir / f"{src.stem}.{fmt}" for fmt in args.formats}
        if not args.stdout and not args.overwrite:
            existing = [str(t) for t in targets.values() if t.exists()]
            if existing:
                say(f"· me'l salto, ja existeix: {', '.join(existing)} (fes servir --overwrite)")
                continue
        jobs.append((src, targets))
    if not jobs:
        return 0

    from .pipeline import Options, Pipeline, hms

    opts = Options(
        engine=args.engine, model=args.model, precision=args.precision, device=args.device,
        decoding=args.decoding, threads=args.threads, punctuation=not args.no_punctuation,
        punct_model=args.punct_model, numbers=args.numbers, speakers=args.speakers, chunk=args.chunk, batch_size=args.batch_size,
        layout=Layout(max_chars=args.max_chars, max_lines=args.max_lines, max_duration=args.max_duration),
    )
    try:
        pipe = Pipeline(opts, say=say)
    except Exception as e:
        log(f"error: no he pogut carregar el model: {e}")
        return 1

    def progress(done: int, total: int) -> None:
        if not args.quiet:
            end = "\n" if done == total else ""
            print(f"\r  transcrivint {done}/{total}", end=end, file=sys.stderr, flush=True)

    failures = 0
    for src, targets in jobs:
        try:
            result = pipe.run(src, progress=progress)
        except AudioError as e:
            log(f"error: {e}")
            failures += 1
            continue
        if not result.exact_times:
            say("  avís: aquesta versió de NeMo no dona temps per paraula; els temps són aproximats")
        for fmt, target in targets.items():
            text = pipe.render(result, fmt)
            if args.stdout:
                sys.stdout.write(text)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                say(f"  {ok} {target}")
        say(f"  fet en {hms(result.elapsed)} ({result.speed:.1f}× temps real)")
    return 1 if failures else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
