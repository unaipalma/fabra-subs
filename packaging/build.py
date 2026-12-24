"""Construeix els executables amb PyInstaller.

    pip install . pyinstaller
    python packaging/build.py

- Windows: dist/portable/fabra-subs.exe (un sol fitxer: doble clic = finestra, terminal = consola) i
  dist/fabra-subs/ (finestra i consola compartint peces, per a l'instal·lador windows-setup.iss).
- macOS i Linux: FABRA-Subtitols (finestra) i fabra-subs (consola).

Els models no van dins de l'executable: es baixen de Hugging Face la primera vegada.
"""
import sys
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).parent
ICON = HERE / "icon" / ("fabra-subs.icns" if sys.platform == "darwin" else "fabra-subs.ico")
COMMON = [
    "--noconfirm", "--clean", "--onefile",
    "--collect-all", "sherpa_onnx",
    "--collect-all", "onnxruntime",
    "--collect-all", "tokenizers",
    "--collect-all", "imageio_ffmpeg",
    "--collect-all", "ctranslate2",      # -m whisper
    "--collect-all", "faster_whisper",
    "--collect-submodules", "fabra_subs",
    "--collect-data", "fabra_subs",   # la pàgina de la finestra (app/static)
    "--exclude-module", "torch",
    "--exclude-module", "nemo",
    "--exclude-module", "av",          # faster-whisper el fa servir per llegir fitxers; nosaltres li passem l'àudio
    "--icon", str(ICON),
]

if sys.platform.startswith("win"):
    PyInstaller.__main__.run([
        str(HERE / "fabra_subs_portable.py"), "--name", "fabra-subs", "--console", "--distpath", "dist/portable",
        "--collect-all", "webview", "--collect-all", "clr_loader", "--collect-all", "pythonnet", *COMMON,
    ])
    PyInstaller.__main__.run(["--noconfirm", "--clean", str(HERE / "windows-installat.spec")])
    print("Fet: dist/portable/fabra-subs.exe i dist/fabra-subs/", file=sys.stderr)
    sys.exit(0)

PyInstaller.__main__.run([str(HERE / "fabra_subs_cli.py"), "--name", "fabra-subs", "--console", *COMMON])
gui = [str(HERE / "fabra_subs_gui.py"), "--name", "FABRA-Subtitols", "--windowed",
       "--collect-all", "webview", *COMMON]
if sys.platform == "darwin":  # a macOS una .app no pot ser d'un sol fitxer
    gui = [a for a in gui if a != "--onefile"] + ["--onedir"]
PyInstaller.__main__.run(gui)
print("Fet: mira la carpeta dist/", file=sys.stderr)
