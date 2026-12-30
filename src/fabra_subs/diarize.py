"""Qui parla quan (diarització), opcional i experimental. Tot en ONNX, sense PyTorch.

- Fins a 8 parlants: NVIDIA Nemotron 3 Diarization (OpenMDW-1.1), vegeu nemotron.py. Detecta sol
  quants n'hi ha i també els sent quan parlen alhora. Es baixa la primera vegada (68 MB).
- Si es demanen més de 8 parlants: segmentació pyannote segmentation-3.0 (MIT) i veus amb NVIDIA
  TitaNet small (CC BY 4.0), agrupades per sherpa-onnx (47 MB). Va força pitjor.

Els models es baixen de les releases de sherpa-onnx a GitHub.
"""

from __future__ import annotations

from .i18n import _

import hashlib
import os
import tarfile
import urllib.request
from pathlib import Path

import numpy as np

from .nemotron import MAX_SPEAKERS, SAMPLE_RATE, Nemotron, activity_to_segments
from .subtitles import Word

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEGMENTATION = f"{BASE}/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
NEMOTRON_NAME = "sherpa-onnx-nemotron-3-diarization-int8-2026-12-21"
NEMOTRON = f"{BASE}/speaker-segmentation-models/{NEMOTRON_NAME}.tar.bz2"
NEMOTRON_SHA256 = "cbc655c4bead88b20d4b229b84db6084631a1699170d3c8c5ea38bfa3e5ccf53"
EMBEDDING = f"{BASE}/speaker-recongition-models/nemo_en_titanet_small.onnx"


def cache_dir() -> Path:
    d = Path(os.environ.get("FABRA_SUBS_CACHE", Path.home() / ".cache" / "fabra-subs")) / "diarization"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _download(url: str, dest: Path, sha256: str | None = None) -> Path:
    if not dest.exists():
        tmp = dest.with_suffix(dest.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        if sha256:
            with open(tmp, "rb") as f:
                digest = hashlib.sha256()
                while block := f.read(1 << 20):
                    digest.update(block)
            if digest.hexdigest() != sha256:
                tmp.unlink()
                raise RuntimeError(_("la baixada de {url} no és la que esperava (SHA-256 diferent)", url=url))
        tmp.replace(dest)
    return dest


def _from_archive(url: str, model: Path, sha256: str | None = None) -> Path:
    """Baixa i descomprimeix un .tar.bz2 de sherpa-onnx si encara no hi ha el model."""
    if not model.exists():
        root = model.parent.parent
        archive = _download(url, root / Path(url).name, sha256)
        with tarfile.open(archive) as tar:
            tar.extractall(root, filter="data")
        archive.unlink()
    return model


def ensure_nemotron() -> Path:
    """L'ONNX de Nemotron: FABRA_SUBS_NEMOTRON (fitxer propi, sense internet) o el de la memòria cau."""
    own = os.environ.get("FABRA_SUBS_NEMOTRON")
    if own:
        return Path(own)
    return _from_archive(NEMOTRON, cache_dir() / NEMOTRON_NAME / "nemotron-3-diarization.int8.onnx",
                         NEMOTRON_SHA256)


def ensure_clustering_models() -> tuple[Path, Path]:
    d = cache_dir()
    seg = _from_archive(SEGMENTATION, d / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx")
    emb = _download(EMBEDDING, d / "nemo_en_titanet_small.onnx")
    return seg, emb


def keep_main_speakers(segments: list[tuple[float, float, int]], n: int) -> list[tuple[float, float, int]]:
    """Es queda amb els `n` parlants que més parlen; els altres són veus de més."""
    total: dict[int, float] = {}
    for a, b, spk in segments:
        total[spk] = total.get(spk, 0.0) + b - a
    main = set(sorted(total, key=lambda k: -total[k])[:n])
    return [s for s in segments if s[2] in main]


class Diarizer:
    """Tria el diaritzador segons els parlants demanats: -1 (automàtic) o un nombre."""

    def __init__(self, num_speakers: int = -1, threads: int | None = None):
        self.num_speakers = num_speakers
        self.nemotron = self.clustering = None
        if num_speakers > MAX_SPEAKERS:
            self.clustering = ClusteringDiarizer(num_speakers, threads=threads)
        else:
            self.nemotron = Nemotron(ensure_nemotron(), threads=threads)

    def segments(self, audio: np.ndarray) -> list[tuple[float, float, int]]:
        if self.nemotron is None:
            return self.clustering.segments(audio)
        out = activity_to_segments(self.nemotron.activity(audio), len(audio) / SAMPLE_RATE)
        # si diuen quants n'hi ha, no en pot sortir cap de més (de menys sí, si no els distingeix)
        return keep_main_speakers(out, self.num_speakers) if self.num_speakers > 0 else out


class ClusteringDiarizer:
    """Segmenta, treu una empremta de cada tros de veu i les agrupa per semblança."""

    def __init__(self, num_speakers: int = -1, threshold: float = 0.8, threads: int | None = None):
        import sherpa_onnx

        seg, emb = ensure_clustering_models()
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

