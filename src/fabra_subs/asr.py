"""Motors de reconeixement: ONNX (per defecte, sense PyTorch) i NeMo (opcional).

Tots dos tornen paraules amb temps absoluts a partir dels trossos d'àudio.
"""

from __future__ import annotations

from .i18n import _

import os
import sys
from typing import Callable, Iterable, Protocol

import numpy as np

from .audio import Chunk
from .subtitles import Word

# Es poden canviar amb variables d'entorn (p. ex. per fer servir una carpeta local sense internet)
ONNX_MODEL = os.environ.get("FABRA_SUBS_MODEL", "palmaunai/fabra-stt-ca-v1-onnx")
NEMO_MODEL = "palmaunai/fabra-stt-ca-conformer-transducer-large-v1"
Progress = Callable[[int, int], None]


class Transcriber(Protocol):
    name: str
    label: str  # el nom que es mostra: «FABRA STT v1», «AINA ca-es» o el repo
    device: str
    decoding: str
    punctuated: bool | None  # el model ja dona signes i majúscules (None: es mira el text que surt)

    def transcribe(
        self, audio: np.ndarray, chunks: list[Chunk], batch_size: int = 8, progress: Progress | None = None
    ) -> tuple[list[Word], bool]: ...


def load_transcriber(
    engine: str = "onnx",
    model: str | None = None,
    device: str = "auto",
    decoding: str = "greedy",
    precision: str = "fp32",
    threads: int | None = None,
) -> Transcriber:
    """`model` pot ser un nom curt del catàleg («fabra», «whisper»), un repo de Hugging Face o una carpeta."""
    if engine == "nemo":
        from .nemo_engine import NemoTranscriber

        return NemoTranscriber(model or NEMO_MODEL, device=device, decoding=decoding)
    if engine != "onnx":
        raise ValueError(_("motor desconegut: {engine}", engine=engine))

    from pathlib import Path

    from . import models

    info = models.find(model)
    if model is None and ONNX_MODEL != models.DEFAULT.repo:
        info = None  # FABRA_SUBS_MODEL apunta a un altre lloc (p. ex. una carpeta sense internet)
    target = info.repo if info else (model or ONNX_MODEL)
    if info:
        kind = info.kind
    elif Path(target).expanduser().is_dir():
        kind = models.kind_of_folder(Path(target).expanduser())
    else:
        from .hub import looks_like_path

        if looks_like_path(target):
            raise RuntimeError(_("no trobo la carpeta {folder}", folder=target))
        kind = models.kind_of_repo(target)
    if kind == models.WHISPER:
        from .whisper_engine import WhisperTranscriber

        t = WhisperTranscriber(target, device=device, threads=threads)
    else:
        from .onnx_engine import OnnxTranscriber

        t = OnnxTranscriber(target, device=device, precision=precision, threads=threads)
    if info:
        t.punctuated = info.punctuated
    t.label = info.name if info else t.name
    return t


def batched(items: list, n: int) -> Iterable[list]:
    for i in range(0, len(items), n):
        yield items[i : i + n]


def proportional_words(text: str, start: float, end: float) -> list[Word]:
    """Reparteix les paraules dins del tros segons la llargada (quan no hi ha temps)."""
    tokens = text.split()
    if not tokens:
        return []
    weights = np.array([len(t) + 1 for t in tokens], dtype=float)
    bounds = start + (end - start) * np.concatenate([[0.0], np.cumsum(weights) / weights.sum()])
    return [Word(t, float(a), float(b)) for t, a, b in zip(tokens, bounds[:-1], bounds[1:])]


def tokens_to_words(tokens: list[str], times: list[float], offset: float, chunk_end: float) -> list[Word]:
    """Ajunta subparaules BPE (les que comencen per espai o «▁» obren paraula) amb el temps del primer token."""
    words: list[Word] = []
    pending_space = False
    for tok, t in zip(tokens, times):
        starts_word = pending_space or tok.startswith((" ", "▁"))
        piece = tok.replace("▁", " ").strip()
        if not piece:
            pending_space = True  # un token que és només l'espai: la peça següent obre paraula
            continue
        pending_space = False
        at = min(max(offset + float(t), offset), chunk_end)
        if starts_word or not words:
            words.append(Word(piece, at, at))
        else:
            words[-1].text += piece
            words[-1].end = at
    return words


def finalize_word_ends(words: list[Word], max_word: float = 0.6) -> list[Word]:
    """El transductor sovint emet una paraula en un o dos frames: li donem una durada creïble.

    Una paraula de menys de 0,2 s s'allarga fins a l'inici de la següent, amb un
    màxim de `max_word` segons.
    """
    words = sorted(words, key=lambda w: w.start)
    for i, w in enumerate(words):
        nxt = words[i + 1].start if i + 1 < len(words) else w.start + max_word
        if w.end - w.start < 0.2:
            w.end = max(w.end, min(nxt, w.start + max_word))
    return words


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
