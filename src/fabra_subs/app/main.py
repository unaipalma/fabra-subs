"""Obre la finestra de FABRA Subtítols.

La interfície és una pàgina web local (`static/`). Si hi ha pywebview i el sistema té un visor web
(WebView2 a Windows, WebKit a macOS), s'obre en una finestra pròpia, i s'hi poden arrossegar fitxers. Si no,
s'obre al navegador de sempre i els fitxers s'hi pugen (sense sortir de l'ordinador: el servidor és local).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
import webbrowser

from .. import __version__
from ..i18n import _
from .backend import Backend
from .server import make_server, serve_in_background

TITLE = "FABRA · Subtítols en català"  # es tradueix en obrir-la
IDLE_EXIT = 45  # segons sense la pestanya oberta abans de plegar (mode navegador)


def _quiet_streams() -> None:
    # Amb l'executable de finestra (PyInstaller --windowed) no hi ha consola: sys.stdout i sys.stderr són
    # None i qualsevol print o barra de progrés (huggingface_hub) petaria.
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


def _window(backend: Backend, url: str) -> bool:
    """Obre la finestra pròpia. Torna False si aquest sistema no en pot obrir cap."""
    try:
        import webview
        from webview.dom import DOMEventHandler
    except Exception:
        return False
    if sys.platform.startswith("linux"):  # sense GTK ni Qt no hi ha finestra: no cal omplir la consola d'avisos
        logging.getLogger("pywebview").setLevel(logging.CRITICAL)

    def on_drop(event):
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        if paths:
            backend.add_paths(paths)

    def bind(window):
        def noop(_):
            pass

        doc = window.dom.document
        doc.events.dragover += DOMEventHandler(noop, True, True, debounce=200)
        doc.events.drop += DOMEventHandler(on_drop, True, True)

    try:
        window = webview.create_window(_(TITLE), url, width=640, height=580, min_size=(520, 480),
                                       background_color="#F4F4F5", text_select=False)
        backend.window = window
        icon = None
        if not sys.platform.startswith("win"):  # a Windows la treu del mateix .exe
            from .server import STATIC

            icon = str(STATIC / "icon.png")
        webview.start(bind, window, icon=icon)
        return True
    except Exception:
        backend.window = None
        return False


def main(argv: list[str] | None = None) -> None:
    _quiet_streams()
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
    if os.environ.get("FABRA_SUBS_SELFTEST"):  # per a la CI: comprova l'executable sense obrir res
        from ..selftest import run

        run()
        from . import server  # noqa: F401  (la pàgina i el servidor hi són)
        from .server import STATIC

        assert (STATIC / "index.html").is_file()
        if sys.platform in ("win32", "darwin"):  # aquí la finestra pròpia ha d'anar dins de l'executable
            import webview  # noqa: F401
            from webview.dom import DOMEventHandler  # noqa: F401
        print("finestra: OK")
        sys.exit(0)

    ap = argparse.ArgumentParser(prog="fabra-subs-gui", description=_(TITLE))
    ap.add_argument("--browser", action="store_true", help=_("obre-la al navegador en lloc d'una finestra pròpia"))
    ap.add_argument("--port", type=int, default=0, help=_("port local (per defecte, un de lliure)"))
    ap.add_argument("--lang", choices=["ca", "es", "en"], default=None, help=argparse.SUPPRESS)
    ap.add_argument("--version", action="version", version=f"fabra-subs {__version__}")
    args = ap.parse_args(argv)
    if args.lang:
        from .. import i18n

        i18n.set_lang(args.lang)

    backend = Backend(mode="browser" if args.browser else "window")
    server, url = make_server(backend, args.port)
    serve_in_background(server)

    if not args.browser and _window(backend, url):
        return
    backend.mode = "browser"
    print(_("FABRA Subtítols: {url}\n(tanca aquesta finestra o prem Ctrl+C per sortir)", url=url), file=sys.stderr)
    webbrowser.open(url)
    try:  # sense finestra no hi ha botó de tancar: quan la pestanya fa estona que no pregunta, plega
        while backend.running or time.monotonic() - backend.last_seen < IDLE_EXIT:
            time.sleep(2)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":  # pragma: no cover
    main()
