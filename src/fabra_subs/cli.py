"""fabra-subs: subtítols en català per a qualsevol àudio o vídeo, amb el model FABRA."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__
from .subtitles import FORMATS, Layout, build_cues


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="fabra-subs",
        description="Genera subtítols en català (SRT, VTT, TXT o JSON) a partir d'àudio o vídeo amb el model FABRA.",
        epilog="Exemple: fabra-subs entrevista.mp4 -f srt,vtt -o subtitols/",
    )
    p.add_argument("inputs", nargs="+", type=Path, help="fitxers d'àudio o vídeo (qualsevol format que llegeixi ffmpeg)")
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

    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad or not formats:
        p.error(f"format desconegut: {', '.join(bad) or '(buit)'}. Tria entre: {', '.join(FORMATS)}")
    if args.stdout and (len(formats) != 1 or len(args.inputs) != 1):
        p.error("--stdout només funciona amb un fitxer i un format")
    if not 5 <= args.chunk <= 30:
        p.error("--chunk ha d'estar entre 5 i 30 segons (el model s'ha afinat amb clips de fins a 30 s)")
    args.formats = formats
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    from .asr import load_transcriber, log
    from .audio import SAMPLE_RATE, AudioError, load_audio, split_on_silence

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

    say("· carregant el model…")
    try:
        asr = load_transcriber(args.engine, args.model, device=args.device, decoding=args.decoding,
                               precision=args.precision, threads=args.threads)
    except Exception as e:
        log(f"error: no he pogut carregar el model: {e}")
        return 1
    say(f"· {asr.name} a punt ({asr.device}, descodificació {asr.decoding})")

    punctuator = None
    if not args.no_punctuation:
        try:
            from .punctuation import PUNCT_MODEL, Punctuator

            punctuator = Punctuator(args.punct_model or PUNCT_MODEL, threads=args.threads)
        except Exception as e:
            log(f"avís: no he pogut carregar la puntuació ({e}); continuo sense")

    layout = Layout(max_chars=args.max_chars, max_lines=args.max_lines, max_duration=args.max_duration)
    failures = 0
    for src, targets in jobs:
        t0 = time.time()
        try:
            audio = load_audio(src)
        except AudioError as e:
            log(f"error: {e}")
            failures += 1
            continue
        duration = len(audio) / SAMPLE_RATE
        chunks = split_on_silence(audio, max_seconds=args.chunk)
        say(f"· {src.name}: {_hms(duration)} d'àudio, {len(chunks)} trossos")

        def progress(done: int, total: int) -> None:
            if not args.quiet:
                print(f"\r  transcrivint {done}/{total}", end="", file=sys.stderr, flush=True)

        words, exact = asr.transcribe(audio, chunks, batch_size=args.batch_size, progress=progress)
        if not args.quiet and chunks:
            print(file=sys.stderr)
        if not exact:
            say("  avís: aquesta versió de NeMo no dona temps per paraula; els temps són aproximats")
        if punctuator is not None:
            words = punctuator.apply(words)
        if args.numbers == "digits":
            from .itn import numbers_to_digits

            words = numbers_to_digits(words)
        cues = build_cues(words, layout)

        for fmt, target in targets.items():
            text = FORMATS[fmt](cues, layout, asr.name)
            if args.stdout:
                sys.stdout.write(text)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                say(f"  ✓ {target}")
        elapsed = time.time() - t0
        speed = duration / elapsed if elapsed > 0 else 0
        say(f"  fet en {_hms(elapsed)} ({speed:.1f}× temps real)")
    return 1 if failures else 0


def _hms(seconds: float) -> str:
    s = int(round(seconds))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}h {m:02d}m {s:02d}s" if h else f"{m}m {s:02d}s"


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
