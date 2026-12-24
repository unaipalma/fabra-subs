# -*- mode: python -*-
# Versió per instal·lar a Windows: FABRA-Subtitols.exe (finestra) i fabra-subs.exe (consola)
# a la mateixa carpeta, compartint Python, ffmpeg, onnxruntime i la resta (no hi van repetits).
#     pyinstaller --noconfirm --clean packaging/windows-installat.spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

HERE = Path(SPECPATH)
ICON = str(HERE / "icon" / "fabra-subs.ico")

datas, binaries, hidden = [], [], collect_submodules("fabra_subs")
for pkg in ("sherpa_onnx", "onnxruntime", "tokenizers", "imageio_ffmpeg", "ctranslate2", "faster_whisper", "webview", "clr_loader", "pythonnet"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h
datas += collect_data_files("fabra_subs")
excludes = ["torch", "nemo", "av"]  # av: faster-whisper el fa servir per llegir fitxers, nosaltres li passem l'àudio


def analysis(script):
    return Analysis([str(HERE / script)], datas=datas, binaries=binaries, hiddenimports=hidden, excludes=excludes)


a_gui = analysis("fabra_subs_gui.py")
a_cli = analysis("fabra_subs_cli.py")
exe_gui = EXE(PYZ(a_gui.pure), a_gui.scripts, [], exclude_binaries=True, name="FABRA-Subtitols",
              console=False, icon=ICON)
exe_cli = EXE(PYZ(a_cli.pure), a_cli.scripts, [], exclude_binaries=True, name="fabra-subs",
              console=True, icon=ICON)
COLLECT(exe_gui, exe_cli, a_gui.binaries, a_gui.datas, a_cli.binaries, a_cli.datas, name="fabra-subs")
