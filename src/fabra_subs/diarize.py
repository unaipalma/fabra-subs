"""Qui parla quan (diarització), opcional i experimental.

Fa servir sherpa-onnx amb dos models petits en ONNX (sense PyTorch):

- segmentació: pyannote segmentation-3.0 (MIT), exportat per sherpa-onnx;
- veu de cada parlant: NVIDIA TitaNet small (CC BY 4.0), exportat per sherpa-onnx.

Es baixen la primera vegada (uns 47 MB) de les releases de sherpa-onnx a GitHub.
Separa bé veus clarament diferents; amb veus semblants pot ajuntar parlants. Si
saps quants parlants hi ha, digues-ho (`--speakers 2`): va força millor.
"""

from __future__ import annotations

import os
import tarfile
import urllib.request
from pathlib import Path

import numpy as np

from .subtitles import Word

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEGMENTATION = f"{BASE}/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
EMBEDDING = f"{BASE}/speaker-recongition-models/nemo_en_titanet_small.onnx"


def cache_dir() -> Path:
    d = Path(os.environ.get("FABRA_SUBS_CACHE", Path.home() / ".cache" / "fabra-subs")) / "diarization"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _download(url: str, dest: Path) -> Path:
    if not dest.exists():
        tmp = dest.with_suffix(dest.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dest)
    return dest


def ensure_models() -> tuple[Path, Path]:
    d = cache_dir()
    seg = d / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
    if not seg.exists():
        archive = _download(SEGMENTATION, d / "segmentation.tar.bz2")
        with tarfile.open(archive) as tar:
            tar.extractall(d, filter="data")
        archive.unlink()
    emb = _download(EMBEDDING, d / "nemo_en_titanet_small.onnx")
    return seg, emb


class Diarizer:
    def __init__(self, num_speakers: int = -1, threshold: float = 0.5, threads: int | None = None):
        import sherpa_onnx

        seg, emb = ensure_models()
        threads = threads or max(1, os.cpu_count() or 1)
        cfg = sherpa_onnx.OfflineSpeakerDiarizationConfig(
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(seg)),
                num_threads=threads,
            ),
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(emb), num_threads=threads),
            clustering=sherpa_onnx.FastClusteringConfig(num_clusters=num_speakers, threshold=threshold),
            min_duration_on=0.3,
            min_duration_off=0.5,
        )
        self.sd = sherpa_onnx.OfflineSpeakerDiarization(cfg)

    def segments(self, audio: np.ndarray) -> list[tuple[float, float, int]]:
        out = self.sd.process(np.ascontiguousarray(audio, dtype=np.float32)).sort_by_start_time()
        return [(s.start, s.end, s.speaker) for s in out]


def assign_speakers(words: list[Word], segments: list[tuple[float, float, int]]) -> list[Word]:
    """Posa a cada paraula el parlant del segment que més se li solapa (o el més proper).

    Els parlants es renumeren 1, 2, 3… per ordre d'aparició.
    """
    if not segments:
        return words
    order: dict[int, int] = {}
    for w in words:
        best, best_ov, best_dist = None, 0.0, float("inf")
        mid = (w.start + w.end) / 2
        for a, b, spk in segments:
            ov = min(b, w.end) - max(a, w.start)
            dist = 0.0 if a <= mid <= b else min(abs(mid - a), abs(mid - b))
            if ov > best_ov or (best_ov == 0 and ov <= 0 and dist < best_dist):
                best, best_ov, best_dist = spk, max(ov, 0.0), dist
        if best is not None:
            order.setdefault(best, len(order) + 1)
            w.speaker = order[best]
    return words

