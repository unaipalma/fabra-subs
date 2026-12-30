"""Càrrega d'àudio i vídeo amb ffmpeg i tall en trossos per silencis."""

from __future__ import annotations

from .i18n import _

import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000
FRAME = 160  # 10 ms a 16 kHz


class AudioError(RuntimeError):
    pass


def ffmpeg_exe() -> str:
    """ffmpeg del sistema si n'hi ha; si no, el que porta el paquet imageio-ffmpeg (Windows inclòs)."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        raise AudioError(
            _("No trobo ffmpeg. Instal·la `imageio-ffmpeg` (pip) o ffmpeg al sistema.")
        ) from e


def load_audio(path: str | Path, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Decodifica qualsevol fitxer que entengui ffmpeg a float32 mono."""
    cmd = [
        ffmpeg_exe(), "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(sample_rate), "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        msg = proc.stderr.decode(errors="replace")
        if "No such file" in msg:
            why = _("no existeix")
        elif "Invalid data" in msg or "moov atom" in msg:
            why = _("no és un vídeo o àudio vàlid (o està malmès)")
        elif "Permission denied" in msg:
            why = _("no tinc permís per llegir-lo")
        else:
            why = _("ffmpeg no l'ha pogut descodificar")
        raise AudioError(_("no el puc llegir: {why}.", why=why))
    audio = np.frombuffer(proc.stdout, dtype=np.float32)
    if audio.size == 0:
        raise AudioError(_("{path} no té cap pista d'àudio.", path=path))
    return audio


def write_wav(path: str | Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())


@dataclass(frozen=True)
class Chunk:
    start: int  # mostra inicial
    end: int    # mostra final (exclosa)

    def seconds(self, sample_rate: int = SAMPLE_RATE) -> tuple[float, float]:
        return self.start / sample_rate, self.end / sample_rate


def frame_energy_db(audio: np.ndarray) -> np.ndarray:
    """Energia RMS en dBFS per finestres de 10 ms."""
    n = len(audio) // FRAME
    if n == 0:
        return np.full(1, -120.0, dtype=np.float32)
    frames = audio[: n * FRAME].reshape(n, FRAME).astype(np.float64)
    rms = np.sqrt(np.mean(frames**2, axis=1) + 1e-12)
    return (20 * np.log10(rms)).astype(np.float32)


def split_on_silence(
    audio: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    max_seconds: float = 20.0,
    min_seconds: float = 4.0,
    silence_db: float = -50.0,
) -> list[Chunk]:
    """Talla l'àudio en trossos de com a molt `max_seconds`.

    Cada tall es fa al punt més silenciós (energia suavitzada) entre `min_seconds`
    i `max_seconds` des de l'inici del tros, perquè el model no rep frases tallades
    per la meitat. Els trossos que són silenci gairebé del tot es descarten.
    """
    total = len(audio)
    if total == 0:
        return []
    frames_per_sec = sample_rate / FRAME
    energy = frame_energy_db(audio)
    # suavitzem 200 ms perquè un tall no caigui enmig d'una oclusiva
    k = max(1, int(0.2 * frames_per_sec))
    smooth = np.convolve(energy, np.ones(k) / k, mode="same")

    max_f = int(max_seconds * frames_per_sec)
    min_f = int(min_seconds * frames_per_sec)
    n_frames = len(energy)

    cuts = [0]
    pos = 0
    while n_frames - pos > max_f:
        lo, hi = pos + min_f, pos + max_f
        window = smooth[lo:hi]
        # el mínim més tardà dins d'1 dB del mínim absolut: trossos llargs, menys talls
        best = float(window.min())
        candidates = np.flatnonzero(window <= best + 1.0)
        cut = lo + int(candidates[-1])
        cuts.append(cut)
        pos = cut
    cuts.append(n_frames)

    chunks: list[Chunk] = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b <= a:
            continue
        if float(energy[a:b].max()) < silence_db:
            continue  # silenci pur: no cal passar-ho pel model
        start = a * FRAME
        end = total if b == n_frames else b * FRAME
        if end - start < sample_rate // 4:
            continue
        chunks.append(Chunk(start, end))
    return chunks
