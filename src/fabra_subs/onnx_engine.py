"""Motor ONNX (per defecte): FABRA exportat a ONNX i executat amb sherpa-onnx.

No necessita PyTorch ni NeMo, s'instal·la amb pip a Windows, macOS i Linux i
dona el mateix resultat que el model .nemo original (vegeu el README).
"""

from __future__ import annotations

from .i18n import _

import os
from pathlib import Path

import numpy as np

from .asr import ONNX_MODEL, Progress, batched, finalize_word_ends, tokens_to_words
from .audio import SAMPLE_RATE, Chunk
from .subtitles import Word

PARTS = ("encoder", "decoder", "joiner")


def _files(directory: Path, precision: str) -> dict[str, Path] | None:
    suffix = ".int8.onnx" if precision == "int8" else ".onnx"
    files = {p: directory / f"{p}{suffix}" for p in PARTS}
    files["tokens"] = directory / "tokens.txt"
    return files if all(f.is_file() for f in files.values()) else None


def resolve_onnx_model(model: str, precision: str = "fp32") -> dict[str, Path]:
    """Accepta una carpeta local o un repo de Hugging Face amb encoder/decoder/joiner i tokens.txt."""
    local = Path(model).expanduser()
    if local.is_dir():
        files = _files(local, precision)
        if files is None:
            raise RuntimeError(
                _("A {local} hi falten fitxers: calen {parts} ({precision}) i tokens.txt.", local=local,
                  parts=", ".join(PARTS), precision=precision)
            )
        return files
    from .hub import snapshot

    pattern = "*.int8.onnx" if precision == "int8" else "*[!8].onnx"
    path = snapshot(model, [pattern, "tokens.txt", "*.md", "LICENSE*"], "el model de veu")
    files = _files(path, precision)
    if files is None:
        raise RuntimeError(
            _("{model} no és un model que fabra-subs sàpiga fer servir. Accepta transductors de NeMo exportats a ONNX "
              "(encoder, decoder i joiner{suffix}.onnx i tokens.txt), com FABRA o AINA, o Whisper en format CTranslate2 "
              "(faster-whisper). Escriu «fabra-subs --models» per veure els models provats.",
              model=model, suffix=".int8" if precision == "int8" else "")
        )
    return files


class OnnxTranscriber:
    decoding = "greedy"

    def __init__(
        self,
        model: str = ONNX_MODEL,
        device: str = "auto",
        precision: str = "fp32",
        threads: int | None = None,
    ):
        try:
            import sherpa_onnx
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(_("Falta sherpa-onnx. Instal·la'l amb `pip install sherpa-onnx`.")) from e

        files = resolve_onnx_model(model, precision)
        provider = "cuda" if device == "cuda" else "cpu"
        self.device = f"{provider}, onnx {precision}"
        self.name = model
        self.label = model
        from .models import tokens_have_punctuation

        self.punctuated = tokens_have_punctuation(files["tokens"])
        self.recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(files["encoder"]),
            decoder=str(files["decoder"]),
            joiner=str(files["joiner"]),
            tokens=str(files["tokens"]),
            num_threads=threads or max(1, os.cpu_count() or 1),
            sample_rate=SAMPLE_RATE,
            feature_dim=80,
            decoding_method="greedy_search",
            model_type="nemo_transducer",
            provider=provider,
        )

    def transcribe(
        self,
        audio: np.ndarray,
        chunks: list[Chunk],
        batch_size: int = 1,
        progress: Progress | None = None,
    ) -> tuple[list[Word], bool]:
        words: list[Word] = []
        done = 0
        for group in batched(chunks, batch_size):
            streams = []
            for ch in group:
                s = self.recognizer.create_stream()
                s.accept_waveform(SAMPLE_RATE, np.ascontiguousarray(audio[ch.start : ch.end], dtype=np.float32))
                streams.append(s)
            self.recognizer.decode_streams(streams)
            for ch, s in zip(group, streams):
                start, end = ch.seconds(SAMPLE_RATE)
                r = s.result
                words.extend(tokens_to_words(list(r.tokens), list(r.timestamps), start, end))
            done += len(group)
            if progress:
                progress(done, len(chunks))
        return finalize_word_ends(words), True
