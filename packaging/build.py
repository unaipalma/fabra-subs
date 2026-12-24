"""Construeix els executables amb PyInstaller: FABRA-Subtitols (finestra) i fabra-subs (consola).

    pip install . pyinstaller
    python packaging/build.py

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
    "--collect-submodules", "fabra_subs",
    "--collect-data", "fabra_subs",   # la pàgina de la finestra (app/static)
    "--exclude-module", "torch",
    "--exclude-module", "nemo",
    "--icon", str(ICON),
]

PyInstaller.__main__.run([str(HERE / "fabra_subs_cli.py"), "--name", "fabra-subs", "--console", *COMMON])
gui = [str(HERE / "fabra_subs_gui.py"), "--name", "FABRA-Subtitols", "--windowed",
       "--collect-all", "webview", *COMMON]
if sys.platform.startswith("win"):  # pywebview a Windows va amb WebView2 a través de pythonnet
    gui += ["--collect-all", "clr_loader", "--collect-all", "pythonnet"]
if sys.platform == "darwin":  # a macOS una .app no pot ser d'un sol fitxer
    gui = [a for a in gui if a != "--onefile"] + ["--onedir"]
PyInstaller.__main__.run(gui)
print("Fet: mira la carpeta dist/", file=sys.stderr)
