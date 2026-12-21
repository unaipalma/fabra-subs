"""Construeix els executables amb PyInstaller: FABRA-Subtitols (finestra) i fabra-subs (consola).

    pip install . pyinstaller
    python packaging/build.py

Els models no van dins de l'executable: es baixen de Hugging Face la primera vegada.
"""
import sys
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).parent
COMMON = [
    "--noconfirm", "--clean", "--onefile",
    "--collect-all", "sherpa_onnx",
    "--collect-all", "onnxruntime",
    "--collect-all", "tokenizers",
    "--collect-all", "imageio_ffmpeg",
    "--collect-submodules", "fabra_subs",
    "--exclude-module", "torch",
    "--exclude-module", "nemo",
]

PyInstaller.__main__.run([str(HERE / "fabra_subs_cli.py"), "--name", "fabra-subs", "--console", *COMMON])
PyInstaller.__main__.run([
    str(HERE / "fabra_subs_gui.py"), "--name", "FABRA-Subtitols", "--windowed",
    "--collect-all", "tkinterdnd2", *COMMON,
])
print("Fet: mira la carpeta dist/", file=sys.stderr)
