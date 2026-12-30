"""El camí complet d'un fitxer: àudio → paraules → puntuació → xifres → subtítols.

El fan servir tant la línia d'ordres com la finestra (gui.py).
"""

from __future__ import annotations

from .i18n import _

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .audio import SAMPLE_RATE, load_audio, split_on_silence
from .subtitles import FORMATS, Cue, Layout, build_cues

Say = Callable[[str], None]
Progress = Callable[[int, int], None]


@dataclass
class Options:
    engine: str = "onnx"
    model: str | None = None
    precision: str = "fp32"
    device: str = "auto"
    decoding: str = "greedy"
    threads: int | None = None
    punctuation: bool = True
    punct_model: str | None = None
    numbers: str = "digits"
    speakers: int | None = None  # None: sense diarització; -1: automàtic; N: N parlants
    chunk: float = 20.0
    batch_size: int | None = None  # None = 1 amb ONNX (menys RAM i igual de ràpid), 8 amb NeMo
    layout: Layout = field(default_factory=Layout)


@dataclass
class Result:
    cues: list[Cue]
    duration: float
    elapsed: float
    exact_times: bool

    @property
    def speed(self) -> float:
        return self.duration / self.elapsed if self.elapsed > 0 else 0.0


class Pipeline:
    """Carrega els models una sola vegada i processa tants fitxers com calgui."""

    def __init__(self, opts: Options, say: Say = lambda m: None):
        from .asr import load_transcriber

        self.opts = opts
        self.say = say
        from . import hub

        hub.say = say
        say(_("Carregant el model de veu…"))
        self.asr = load_transcriber(opts.engine, opts.model, device=opts.device, decoding=opts.decoding,
                                    precision=opts.precision, threads=opts.threads)
        self.model_label = "FABRA STT v1" if opts.engine == "nemo" and opts.model is None else self.asr.label
        self.diarizer = None
        self.diarizer_n: int | None = None
        self.punctuator = None
        # Els models que ja escriuen signes i majúscules no necessiten els nostres
        self.own_punctuation = getattr(self.asr, "punctuated", False)  # None: es mira a cada fitxer
        if opts.punctuation and self.own_punctuation is not True:
            try:
                from .punctuation import PUNCT_MODEL, Punctuator

                self.punctuator = Punctuator(opts.punct_model or PUNCT_MODEL, threads=opts.threads)
            except Exception as e:  # la puntuació és un extra: si falla, seguim
                say(_("avís: no he pogut carregar la puntuació ({e}); continuo sense", e=e))

    def run(self, src: Path, progress: Progress | None = None) -> Result:
        t0 = time.time()
        audio = load_audio(src)
        duration = len(audio) / SAMPLE_RATE
        chunks = split_on_silence(audio, max_seconds=self.opts.chunk)
        words, exact = self.asr.transcribe(audio, chunks, batch_size=self.opts.batch_size or (8 if self.opts.engine == "nemo" else 1), progress=progress)
        if self.opts.speakers is not None:
            from .diarize import Diarizer, assign_speakers

            if self.diarizer is None or self.diarizer_n != self.opts.speakers:
                self.say(_("Carregant el model de parlants (la primera vegada es baixa)…"))
                self.diarizer = Diarizer(self.opts.speakers, threads=self.opts.threads)
                self.diarizer_n = self.opts.speakers
            words = assign_speakers(words, self.diarizer.segments(audio))
        own = self.own_punctuation
        if own is None:
            own = has_punctuation(words)
        if own and not self.opts.punctuation:
            from .punctuation import strip_punctuation

            words = strip_punctuation(words)
        if self.punctuator is not None and not own:
            # cada torn de paraula es puntua per separat: un canvi de parlant tanca la frase
            words = [w for turn in speaker_turns(words) for w in self.punctuator.apply(turn)]
        if self.opts.numbers == "digits":
            from .itn import numbers_to_digits

            words = numbers_to_digits(words)
        cues = build_cues(words, self.opts.layout)
        return Result(cues, duration, time.time() - t0, exact)

    def render(self, result: Result, fmt: str) -> str:
        return FORMATS[fmt](result.cues, self.opts.layout, self.asr.name)


def has_punctuation(words) -> bool:
    """El text ja porta signes? (Per als models Whisper, que segons com s'han afinat en posen o no.)"""
    return any(w.text[-1:] in ".,?!" for w in words if w.text)


def speaker_turns(words):
    turn = []
    for w in words:
        if turn and w.speaker != turn[-1].speaker:
            yield turn
            turn = []
        turn.append(w)
    if turn:
        yield turn


def hms(seconds: float) -> str:
    """Una durada com la diria una persona: «9 s», «1 min 38 s», «1 h 05 min»."""
    s = int(round(seconds))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if h:
        return f"{h} h {m:02d} min"
    return f"{m} min {s:02d} s" if m else f"{s} s"
