"""Puntuació i majúscules per al text de FABRA (que surt en minúscules i sense signes).

Dos models petits en ONNX, que treballen paraula a paraula (els temps no canvien):

- Signes (. , ? :): Softcatalà, `softcatala/fullstop-catalan-punctuation-prediction`
  (MIT; base BSC RoBERTa-ca, Apache-2.0), entrenat amb text llarg (Europarl).
  Exportat a ONNX int8 dins del repo del model ONNX de FABRA, carpeta `punct/`.
- Majúscules de noms propis: UMUTeam,
  `UMUTeam/catalan_capitalization_punctuation_restoration_int8` (Apache-2.0). Se'n fa servir la còpia de la
  carpeta `caps/` del paquet de FABRA, perquè tot es baixi d'un sol lloc.

Mesurat amb FLEURS dev (text de referència en blocs de 8 frases): punt F1 0,87,
coma F1 0,75; noms propis a mitja frase F1 0,81. Vegeu el README.
"""

from __future__ import annotations

from .i18n import _

import json
import os
import re
from pathlib import Path

import numpy as np

from .subtitles import Word

PUNCT_MODEL = os.environ.get("FABRA_SUBS_PUNCT_MODEL", "palmaunai/fabra-stt-ca-v1-onnx:punct")
CAPS_MODEL = os.environ.get("FABRA_SUBS_CAPS_MODEL", "palmaunai/fabra-stt-ca-v1-onnx:caps")
WINDOW = 150   # paraules per finestra (els models admeten 512 subparaules)
OVERLAP = 30   # context a cada costat que no s'aprofita
ELISIONS = ("l'", "d'", "s'", "n'", "m'", "t'")


def _resolve(model: str, onnx_name: str) -> tuple[Path, Path]:
    """Carpeta local, `repo` o `repo:subcarpeta` de Hugging Face → (carpeta, fitxer .onnx)."""
    local = Path(model).expanduser()
    if not local.is_dir():
        from .hub import snapshot

        repo, _sep, sub = model.partition(":")
        prefix = f"{sub}/" if sub else ""
        root = snapshot(repo, [f"{prefix}{onnx_name}", f"{prefix}tokenizer.json", f"{prefix}config.json"],
                        "el model de puntuació" if "punct" in onnx_name else "el model de majúscules")
        local = root / sub if sub else root
    onnx = local / onnx_name
    if not onnx.is_file():
        raise RuntimeError(_("No trobo {name} a {local}", name=onnx_name, local=local))
    return local, onnx


class TokenClassifier:
    """Classificador de paraules (RoBERTa en ONNX) amb finestres solapades per a text llarg."""

    def __init__(self, model: str, onnx_name: str, threads: int | None = None):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder, onnx = _resolve(model, onnx_name)
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        opts = ort.SessionOptions()
        if threads:
            opts.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(onnx), opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def _predict(self, words: list[str]) -> list[str]:
        enc = self.tokenizer.encode(words, is_pretokenized=True, add_special_tokens=True)
        feed = {"input_ids": np.array([enc.ids], dtype=np.int64)}
        if "attention_mask" in self.inputs:
            feed["attention_mask"] = np.array([enc.attention_mask], dtype=np.int64)
        pred = self.session.run(None, feed)[0][0].argmax(-1)
        out = [self.labels[0]] * len(words)
        seen = set()
        for tok_i, w in enumerate(enc.word_ids):
            if w is None or w in seen:
                continue
            seen.add(w)  # etiqueta de la primera subparaula
            out[w] = self.labels[int(pred[tok_i])]
        return out

    def labels_for(self, words: list[str]) -> list[str]:
        n = len(words)
        labels = [self.labels[0]] * n
        step = WINDOW - 2 * OVERLAP
        start = 0
        while start < n:
            lo, hi = max(0, start - OVERLAP), min(n, start + step + OVERLAP)
            pred = self._predict(words[lo:hi])
            for i in range(start, min(n, start + step)):
                labels[i] = pred[i - lo]
            start += step
        return labels


class Punctuator:
    def __init__(self, punct_model: str = PUNCT_MODEL, caps_model: str | None = CAPS_MODEL,
                 threads: int | None = None):
        self.punct = TokenClassifier(punct_model, "punct.int8.onnx", threads)
        self.caps = TokenClassifier(caps_model, "model.onnx", threads) if caps_model else None

    def apply(self, words: list[Word]) -> list[Word]:
        """Paraules noves amb signes i majúscules; els temps es mantenen."""
        if not words:
            return []
        texts = [w.text for w in words]
        marks = [_mark(lab) for lab in self.punct.labels_for(texts)]
        upper = [lab.endswith("u") for lab in self.caps.labels_for(texts)] if self.caps else [False] * len(texts)
        out = []
        sentence_start = True
        for w, mark, up in zip(words, marks, upper):
            text = w.text
            if sentence_start:
                text = _capitalize(text)  # «L'any», no «L'Any»
            elif up:
                text = _capitalize(text, after_elision=True)  # «a l'Antàrtida»
            text += mark
            sentence_start = mark in (".", "?", "!")
            out.append(Word(text, w.start, w.end, w.speaker))
        last = out[-1]
        if last.text[-1] not in ".?!":
            last.text = last.text.rstrip(",:") + "."
        return out


def _mark(label: str) -> str:
    # «0» = res; el guió de FullStop no té sentit en subtítols
    return label if label in (".", ",", "?", "!", ":") else ""


def _capitalize(text: str, after_elision: bool = False) -> str:
    """Primera lletra en majúscula; amb `after_elision`, la que va darrere de l', d'…"""
    if after_elision and text[:2].lower() in ELISIONS and len(text) > 2:
        return text[:2] + _capitalize(text[2:])
    for i, ch in enumerate(text):
        if ch.isalpha():
            return text[:i] + ch.upper() + text[i + 1 :]
    return text


def strip_punctuation(words: list[Word]) -> list[Word]:
    """Per a `--no-punctuation` amb un model que ja puntua: fora signes i majúscules, com ho dona FABRA.

    Es queden els apòstrofs, els guionets i la ela geminada, que són part de la paraula, i els números.
    """
    out = []
    for w in words:
        text = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", "", w.text)  # «8,5» es queda; «hola,» no
        text = "".join(c for c in text if c.isalnum() or c in "'’-·.,").strip("-").lower()
        if text:
            out.append(Word(text, w.start, w.end, w.speaker))
    return out
