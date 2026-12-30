"""Nemotron 3 Diarization (NVIDIA, llicència OpenMDW-1.1) amb onnxruntime, sense PyTorch ni NeMo.

El model mira l'àudio a finestres de 30,4 s i diu, cada 10 ms, quins dels 8 parlants possibles
parlen (poden ser uns quants alhora). Per reconèixer la mateixa veu d'una finestra a l'altra se
li torna a passar una memòria amb els millors trossos de cada parlant. Aquesta memòria no és dins
de l'ONNX: la porta aquest fitxer.

L'ONNX int8 i la lògica de la memòria surten de sherpa-onnx (Apache-2.0, © 2026 Xiaomi Corporation
i Pingfeng Luo): sherpa-onnx/csrc/nemotron-diarization.cc, perfil de 30,4 s. Quan la versió de
PyPI de sherpa-onnx porti `OnlineSpeakerDiarization`, aquest fitxer es podrà substituir per ella.
"""

from __future__ import annotations

from .i18n import _

import os
from pathlib import Path

import numpy as np

MAX_SPEAKERS = 8
SAMPLE_RATE = 16000

HOP, FFT, WIN = 160, 512, 400  # mostres
FACTOR = 8  # trames de 10 ms per cada trama de l'encoder (80 ms)
CHUNK, LOOKAHEAD, CACHE, FIFO, UPDATE = 340, 40, 264, 40, 300  # trames de 80 ms
HIDDEN = 512
WINDOW_FRAMES = (CHUNK + LOOKAHEAD) * FACTOR
WINDOW_SAMPLES = (WINDOW_FRAMES - 1) * HOP + WIN // 2
PREEMPHASIS = np.float32(0.97)
LOG2 = np.float32(np.log(2.0))


def select_frames(probs: np.ndarray) -> np.ndarray:
    """Tria les CACHE trames que es queden a la memòria, agrupades per parlant.

    `probs` és [trames, parlants]. Torna índexs de trama; l'índex `len(probs)` vol dir «silenci».
    """
    count = len(probs)
    budget = CACHE // MAX_SPEAKERS - 1
    # com de clara és cada veu, tenint en compte que les altres callin
    comp = np.log(np.maximum(np.float32(0.25), 1 - probs))
    with np.errstate(divide="ignore"):
        raw = np.log(probs) - comp + comp.sum(1, keepdims=True) + LOG2
    scores = np.full((MAX_SPEAKERS, count + 1), -np.inf, dtype=np.float32)
    scores[:, :count] = np.where(probs > 0.5, raw, -np.inf).T
    recent = np.arange(count) >= CACHE
    weak = min(count, budget * 3 // 2)
    for row in scores:
        s = row[:count]
        enough = (s > 0).sum() >= budget // 2
        drop = (s <= 0) if enough else np.zeros(count, dtype=bool)
        s[recent & ~drop] += np.float32(0.05)  # una mica de preferència per les trames noves
        s[drop] = -np.inf
        # reserva lloc per a cada parlant, encara que un altre parli molt més
        best = np.argsort(-s, kind="stable")[:weak]
        s[best[: budget * 3 // 4]] += 2 * LOG2
        s[best] += LOG2
        row[count] = np.inf  # una trama de silenci per parlant, sempre
    flat = scores.ravel()
    order = np.argsort(-flat, kind="stable")[:CACHE]
    order = order[flat[order] > -np.inf]
    picked = np.sort(order) % (count + 1)
    return np.concatenate([picked, np.full(CACHE - len(picked), count, dtype=picked.dtype)])


class SpeakerCache:
    """Memòria de parlants (`cached` trames) seguida de les últimes trames (FIFO)."""

    def __init__(self):
        self.context = np.zeros((0, HIDDEN), dtype=np.float32)
        self.cached = 0
        self.saved = np.zeros((0, MAX_SPEAKERS), dtype=np.float32)

    def update(self, embeds: np.ndarray, logits: np.ndarray, silence: np.ndarray) -> None:
        """`embeds` [T, HIDDEN] i `logits` [T*FACTOR, parlants] del context i el tros nou."""
        end = len(self.context) + CHUNK
        fifo = end - self.cached
        if fifo <= FIFO:
            self.context = embeds[:end].copy()
            return
        candidates = self.cached + min(fifo, max(UPDATE, fifo - FIFO))
        if candidates <= CACHE:
            self.context = embeds[:end].copy()
            self.cached = candidates
            return
        new = logits[len(self.saved) * FACTOR : candidates * FACTOR]
        new = (1 / (1 + np.exp(-new))).reshape(-1, FACTOR, MAX_SPEAKERS).mean(1)
        probs = np.concatenate([self.saved, new.astype(np.float32)])
        chosen = select_frames(probs)
        self.saved = np.concatenate([probs, np.zeros((1, MAX_SPEAKERS), np.float32)])[chosen]
        kept = np.concatenate([embeds[:candidates], silence[None]])[chosen]
        self.context = np.concatenate([kept, embeds[candidates:end]])
        self.cached = CACHE


def activity_to_segments(active: np.ndarray, duration: float) -> list[tuple[float, float, int]]:
    """De la matriu [trames de 10 ms, parlants] a trams (inici, fi, parlant) per ordre d'inici."""
    out = []
    for spk in range(active.shape[1]):
        edges = np.flatnonzero(np.diff(np.concatenate([[0], active[:, spk].astype(np.int8), [0]])))
        for a, b in edges.reshape(-1, 2):
            out.append((a * HOP / SAMPLE_RATE, min(b * HOP / SAMPLE_RATE, duration), spk))
    return sorted(out)


class Nemotron:
    def __init__(self, model: Path, threads: int | None = None):
        import onnxruntime as ort

        so = ort.SessionOptions()
        so.intra_op_num_threads = threads or max(1, os.cpu_count() or 1)
        # sempre en CPU: l'ONNX és int8 i a la GPU no hi guanya
        self.session = ort.InferenceSession(str(model), so, providers=["CPUExecutionProvider"])
        kind = self.session.get_modelmeta().custom_metadata_map.get("model_type")
        if kind != "nemotron_3_diarization":
            raise ValueError(_("{model} no és un ONNX de Nemotron 3 Diarization", model=model))

    def activity(self, audio: np.ndarray) -> np.ndarray:
        """Matriu booleana [trames de 10 ms, 8]: qui parla a cada moment."""
        audio = np.asarray(audio, dtype=np.float32)
        cache = SpeakerCache()
        out, offset = [], 0
        while len(audio) - offset >= HOP:
            available = min(len(audio) - offset, WINDOW_SAMPLES)
            valid = available // HOP
            frames = min(WINDOW_FRAMES, valid + 1)
            commit = min(CHUNK * FACTOR, valid)
            window = np.zeros((frames - 1) * HOP + FFT, dtype=np.float32)
            start = offset - FFT // 2  # la primera trama va centrada a `offset`
            lead = max(0, -start)
            first = start + lead
            piece = audio[first : min(offset + available, start + len(window))]
            # preèmfasi: a cada mostra se li resta l'anterior (la primera de totes no en té)
            previous = audio[first - 1 : first - 1 + len(piece)] if first else np.append(np.float32(0), piece[:-1])
            window[lead : lead + len(piece)] = piece - PREEMPHASIS * previous
            context = cache.context
            logits, embeds, silence = self.session.run(
                ["logits", "embeds", "silence"],
                {
                    "frontend/preemphasized": window[None],
                    "chunk_mel_length": np.array(valid, dtype=np.int64),
                    "context_embeds": context[None],
                    "context_length": np.array(len(context), dtype=np.int64),
                },
            )
            skip = len(context) * FACTOR
            out.append(logits[0, skip : skip + commit] > 0)  # probabilitat > 0,5
            if valid > commit:
                cache.update(embeds[0], logits[0], silence)
            offset += commit * HOP
        return np.concatenate(out) if out else np.zeros((0, MAX_SPEAKERS), dtype=bool)
