"""Motor NeMo (opcional): el .nemo original, amb PyTorch. Cal `pip install fabra-subs[nemo]`."""

from __future__ import annotations

from .i18n import _

import sys

import os
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np

from .asr import NEMO_MODEL, batched, finalize_word_ends, proportional_words
from .audio import SAMPLE_RATE, Chunk, write_wav
from .subtitles import Word


def resolve_model_path(model: str) -> str:
    """Accepta un fitxer .nemo local, `repo/id` o `repo/id:fitxer.nemo` de Hugging Face."""
    if Path(model).expanduser().is_file():
        return str(Path(model).expanduser())
    from huggingface_hub import hf_hub_download, list_repo_files

    repo, _sep, filename = model.partition(":")
    if not filename:
        nemos = [f for f in list_repo_files(repo) if f.endswith(".nemo")]
        if not nemos:
            raise RuntimeError(_("El repositori {repo} no té cap fitxer .nemo.", repo=repo))
        filename = sorted(nemos)[0]
    return hf_hub_download(repo, filename)


class NemoTranscriber:
    def __init__(self, model: str = NEMO_MODEL, device: str = "auto", decoding: str = "greedy"):
        import logging

        # NeMo és molt xerraire en carregar; deixem només els errors
        logging.getLogger("nemo_logger").setLevel(logging.ERROR)
        try:
            import torch
            import nemo.collections.asr as nemo_asr
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                _("aquesta versió (.exe) només porta el motor ONNX: treu --engine nemo, o instal·la fabra-subs amb pip.")
                if getattr(sys, "frozen", False)
                else _("Falta NeMo. Instal·la'l amb `pip install \"fabra-subs[nemo]\"` o fes servir --engine onnx.")
            ) from e

        _quiet_nemo()

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = device
        self.name = model
        self.label = model
        self.punctuated = False
        path = resolve_model_path(model)
        self.model = nemo_asr.models.ASRModel.restore_from(path, map_location=device)
        self.model.eval()
        _quiet_nemo()
        self.decoding = set_decoding_strategy(self.model, decoding)
        try:
            self.frame_seconds = float(
                self.model.cfg.preprocessor.window_stride * self.model.encoder.subsampling_factor
            )
        except Exception:
            self.frame_seconds = 0.04  # Conformer: 10 ms × 4

    def _run(self, paths: list[str], batch_size: int):
        kwargs = dict(batch_size=batch_size, verbose=False)
        try:
            out = self.model.transcribe(paths, timestamps=True, **kwargs)
            with_ts = True
        except TypeError:
            # NeMo antic sense `timestamps=`: només text
            out = self.model.transcribe(paths, **kwargs)
            with_ts = False
        if isinstance(out, tuple):  # algunes versions tornen (millors, totes)
            out = out[0]
        return out, with_ts

    def transcribe(
        self,
        audio: np.ndarray,
        chunks: list[Chunk],
        batch_size: int = 8,
        progress: Callable[[int, int], None] | None = None,
    ) -> tuple[list[Word], bool]:
        """Torna les paraules amb temps absoluts i si els temps són exactes."""
        words: list[Word] = []
        exact = True
        with tempfile.TemporaryDirectory(prefix="fabra-subs-") as tmp:
            done = 0
            for group in batched(chunks, batch_size * 4):
                paths = []
                for j, ch in enumerate(group):
                    p = os.path.join(tmp, f"{done + j:06d}.wav")
                    write_wav(p, audio[ch.start : ch.end])
                    paths.append(p)
                hyps, with_ts = self._run(paths, batch_size)
                for ch, hyp in zip(group, hyps):
                    start, end = ch.seconds(SAMPLE_RATE)
                    w, ok = hypothesis_words(hyp, start, end, self.frame_seconds if with_ts else None)
                    exact &= ok
                    words.extend(w)
                for p in paths:
                    os.remove(p)
                done += len(group)
                if progress:
                    progress(done, len(chunks))
        return finalize_word_ends(words), exact


class _OnlyErrors:
    """Filtre de logging: deixa passar només errors."""

    def filter(self, record) -> bool:
        import logging

        return record.levelno >= logging.ERROR


def _quiet_nemo() -> None:
    """NeMo és molt xerraire i, a més, transcribe() torna a posar el nivell a WARNING.

    Per això, a més de baixar el nivell, hi posem un filtre, que sobreviu als
    canvis de nivell que fa NeMo pel seu compte.
    """
    import logging

    try:
        from nemo.utils import logging as nemo_logging

        nemo_logging.setLevel(logging.ERROR)
        logger = getattr(nemo_logging, "_logger", None)
        if logger is not None and not any(isinstance(f, _OnlyErrors) for f in logger.filters):
            logger.addFilter(_OnlyErrors())
    except Exception:
        pass


def set_decoding_strategy(model, strategy: str) -> str:
    """Força l'estratègia de descodificació del RNNT.

    Per defecte fem servir «greedy» (frase a frase): a NeMo 3.1 la «greedy_batch»
    té un error que amb FABRA dona molt més WER o peta. És una mica més lenta,
    però el resultat és el bo. Torna l'estratègia que ha quedat activa.
    """
    import copy

    from omegaconf import open_dict

    cfg = getattr(model.cfg, "decoding", None)
    if cfg is None or not hasattr(model, "change_decoding_strategy"):
        return "desconeguda"
    if cfg.get("strategy") == strategy:
        return strategy
    cfg = copy.deepcopy(cfg)
    with open_dict(cfg):
        cfg.strategy = strategy
    try:
        model.change_decoding_strategy(cfg, verbose=False)
    except TypeError:  # versions sense `verbose`
        model.change_decoding_strategy(cfg)
    return strategy




def _text(hyp) -> str:
    return hyp if isinstance(hyp, str) else str(getattr(hyp, "text", hyp) or "")


def hypothesis_words(
    hyp, chunk_start: float, chunk_end: float, frame_seconds: float | None
) -> tuple[list[Word], bool]:
    """Extreu paraules d'una hipòtesi de NeMo i les passa a temps absolut.

    Si NeMo no dona temps per paraula, es reparteixen proporcionalment a la
    llargada de cada paraula dins del tros (aproximat).
    """
    ts = getattr(hyp, "timestamp", None) if frame_seconds is not None else None
    items = ts.get("word") if isinstance(ts, dict) else None
    if items:
        words = []
        for it in items:
            text = str(it.get("word", "")).strip()
            if not text:
                continue
            if "start" in it and "end" in it:
                s, e = float(it["start"]), float(it["end"])
            else:
                s = float(it["start_offset"]) * frame_seconds
                e = float(it["end_offset"]) * frame_seconds
            s = min(max(chunk_start + s, chunk_start), chunk_end)
            e = min(max(chunk_start + e, s), chunk_end)
            words.append(Word(text, s, e))
        return words, True
    return proportional_words(_text(hyp), chunk_start, chunk_end), False





