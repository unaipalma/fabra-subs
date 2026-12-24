"""Comprovació ràpida que l'entorn (o l'executable) porta tot el que cal, sense baixar models."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


def run() -> list[str]:
    """Torna la llista de comprovacions fetes; llança una excepció a la primera que falla."""
    done = []
    import numpy  # noqa: F401
    import onnxruntime
    import sherpa_onnx
    import tokenizers

    done.append(f"sherpa-onnx {getattr(sherpa_onnx, '__version__', '?')}, onnxruntime {onnxruntime.__version__}, "
                f"tokenizers {tokenizers.__version__}")
    from .audio import SAMPLE_RATE, ffmpeg_exe, load_audio, split_on_silence

    exe = ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "to.wav"
        subprocess.run([exe, "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=3",
                        "-ar", "44100", str(wav)], check=True)
        audio = load_audio(wav)
    if abs(len(audio) / SAMPLE_RATE - 3.0) > 0.1:
        raise RuntimeError(f"ffmpeg ha tornat {len(audio) / SAMPLE_RATE:.2f} s en lloc de 3 s")
    if len(split_on_silence(audio)) != 1:
        raise RuntimeError("el tall per silencis no funciona")
    done.append(f"ffmpeg: {exe}")
    from .itn import numbers_to_digits
    from .subtitles import Word, build_cues, to_srt

    words = numbers_to_digits([Word("vint-i-cinc", 0.0, 0.5), Word("anys.", 0.5, 1.0)])
    if "25 anys." not in to_srt(build_cues(words)):
        raise RuntimeError("els subtítols no surten bé")
    done.append("subtítols i xifres")
    import importlib.util

    if importlib.util.find_spec("faster_whisper") is not None:  # als executables hi ha de ser
        from .whisper_engine import _import_faster_whisper

        fw = _import_faster_whisper()
        import ctranslate2

        done.append(f"whisper: faster-whisper {fw.__version__}, ctranslate2 {ctranslate2.__version__}")
    return done
