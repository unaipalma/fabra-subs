"""Motor Whisper: models en format CTranslate2 (els de faster-whisper), amb CPU.

Whisper dona el temps de cada paraula. Segons com s'ha afinat, escriu signes i majúscules o no (el 3Cat del BSC
no en posa): si no se sap, es mira el text que surt (`punctuated = None`). Cada tros d'àudio (tallat pels
silencis, de 20 s com a molt) es transcriu per separat, sense fer servir el text del tros anterior: així no
s'arrosseguen errors ni repeticions d'un tros a l'altre.
"""

from __future__ import annotations

from .i18n import _

import os
import sys
import types
from pathlib import Path

import numpy as np

from .asr import Progress
from .audio import SAMPLE_RATE, Chunk
from .subtitles import Word

MIN_LOGPROB = -0.6
FILES = ["model.bin", "config.json", "tokenizer.json", "vocabulary.*", "preprocessor_config.json", "*.md", "LICENSE*"]


def _import_faster_whisper():
    try:
        import av  # noqa: F401  (faster-whisper el fa servir per llegir fitxers; nosaltres li passem l'àudio ja llegit)
    except ImportError:
        sys.modules.setdefault("av", types.ModuleType("av"))
    try:
        import faster_whisper
    except ImportError as e:
        raise RuntimeError(
            _("els models Whisper necessiten faster-whisper. Instal·la'l amb `pip install \"fabra-subs[whisper]\"`.")
        ) from e
    return faster_whisper


def resolve_whisper_model(model: str) -> Path:
    local = Path(model).expanduser()
    if local.is_dir():
        if not (local / "model.bin").is_file():
            raise RuntimeError(_("a {local} hi falta model.bin: cal un Whisper en format CTranslate2 (faster-whisper)",
                                 local=local))
        return local
    from .hub import snapshot

    return snapshot(model, FILES, "el model Whisper")


class WhisperTranscriber:
    decoding = "greedy"
    punctuated: bool | None = None  # None: es decideix amb el text de cada fitxer

    def __init__(self, model: str, device: str = "auto", threads: int | None = None, beam_size: int = 1):
        fw = _import_faster_whisper()
        folder = resolve_whisper_model(model)
        self.name = model
        self.device = "cpu, whisper int8"
        self.beam_size = beam_size
        self.model = fw.WhisperModel(
            str(folder), device="cpu", compute_type="int8", cpu_threads=threads or max(1, os.cpu_count() or 1)
        )

    def transcribe(
        self, audio: np.ndarray, chunks: list[Chunk], batch_size: int = 1, progress: Progress | None = None
    ) -> tuple[list[Word], bool]:
        words: list[Word] = []
        for n, ch in enumerate(chunks, 1):
            start, end = ch.seconds(SAMPLE_RATE)
            piece = np.ascontiguousarray(audio[ch.start : ch.end], dtype=np.float32)
            segments, _info = self.model.transcribe(
                piece, language="ca", task="transcribe", beam_size=self.beam_size, word_timestamps=True,
                condition_on_previous_text=False, vad_filter=False, without_timestamps=False,
            )
            # Whisper s'inventa frases on no hi ha veu («per la universitat de Barcelona», «gràcies»…). Aquestes
            # frases surten amb poca confiança: amb FLEURS i àudio de ràdio, les reals van de -0,02 a -0,2 i les
            # inventades, de -0,8 a -0,9. Es descarten per sota de MIN_LOGPROB.
            segments = [seg for seg in segments if seg.avg_logprob >= MIN_LOGPROB]
            text = " ".join(seg.text.strip() for seg in segments)
            pieces = [(w.word, float(w.start), float(w.end)) for seg in segments for w in seg.words or []]
            aligned = align_words(text, pieces)
            # la primera paraula de cada frase no comença abans que la frase (vegeu «commonwealthels»)
            k = 0
            for seg in segments:
                if k < len(aligned):
                    t, a, b = aligned[k]
                    a = max(a, float(seg.start))
                    aligned[k] = (t, a, max(b, a + 0.1))
                k += len(seg.text.split())
            for t, a, b in aligned:
                a = min(max(start + a, start), end)
                words.append(Word(t, a, min(max(start + b, a), end)))
            if progress:
                progress(n, len(chunks))
        return words, True


def align_words(text: str, pieces: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    """Les paraules del text, cadascuna amb el temps dels trossos de Whisper que la formen.

    Whisper dona els temps per trossos que no sempre són paraules senceres: «d» + «'or», «dos» + «-cents», i
    a vegades enganxa la primera paraula d'una frase a l'última de l'anterior («commonwealthels»). Aquí es
    fa cas de com escriu el text (amb els espais) i dels trossos només per als temps, lletra a lletra.
    """
    # el temps de cada lletra: els trossos es reparteixen el seu interval a parts iguals entre les seves lletres
    starts: list[float] = []
    ends: list[float] = []
    for p, a, b in pieces:
        n = len("".join(p.split()))
        for j in range(n):
            starts.append(a + (b - a) * j / n)
            ends.append(a + (b - a) * (j + 1) / n)
    out = []
    pos = 0
    for word in text.split():
        n = len(word)
        if pos < len(starts):
            out.append((word, starts[pos], ends[min(pos + n, len(ends)) - 1]))
        elif out:  # el text té més lletres que els trossos (no hauria de passar): el temps de l'anterior
            out.append((word, out[-1][2], out[-1][2]))
        pos += n
    return out
