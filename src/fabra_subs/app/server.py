"""Servidor local de la finestra: serveix la pàgina i respon les crides de `app.js`.

Només escolta a 127.0.0.1 i cada crida ha de portar la capçalera `X-Fabra-Token` amb el testimoni aleatori
d'aquesta execució. Com que és una capçalera pròpia, el navegador no deixa que cap altra web la posi
(caldria una petició CORS prèvia que aquest servidor no accepta), i així cap pàgina de fora pot donar-li ordres.
"""

from __future__ import annotations

import json
import mimetypes
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, unquote, urlparse

from .backend import Backend

STATIC = resources.files("fabra_subs.app") / "static"
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/svg+xml", ".svg")


def make_server(backend: Backend, port: int = 0) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        server_version = "fabra-subs"

        def log_message(self, *args):  # sense soroll a la consola
            pass

        # --- utilitats ------------------------------------------------------
        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _authorized(self) -> bool:
            if secrets.compare_digest(self.headers.get("X-Fabra-Token", ""), token):
                return True
            self._json({"error": "no autoritzat"}, 403)
            return False

        # --- GET: pàgina, fitxers estàtics, estat i descàrregues --------------
        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/api/state":
                if self._authorized():
                    self._json(backend.state())
                return
            if url.path == "/api/download":
                q = parse_qs(url.query)
                if not secrets.compare_digest(q.get("t", [""])[0], token):  # un enllaç no pot dur capçaleres
                    self._json({"error": "no autoritzat"}, 403)
                    return
                path = backend.output_path(int(q.get("id", ["0"])[0]), q.get("f", [""])[0])
                if path is None or not path.is_file():
                    self._json({"error": "no trobat"}, 404)
                    return
                self._send(200, path.read_bytes(), "application/octet-stream",
                           {"Content-Disposition": f"attachment; filename*=UTF-8''{_quote(path.name)}"})
                return
            name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
            target = STATIC.joinpath(*[p for p in name.split("/") if p not in ("", ".", "..")])
            if not target.is_file():
                self._send(404, b"no trobat", "text/plain; charset=utf-8")
                return
            body = target.read_bytes()
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            self._send(200, body, ctype, {"Content-Security-Policy": "default-src 'self'; img-src 'self' data:; "
                                                                      "style-src 'self'; script-src 'self'"})

        # --- POST: accions --------------------------------------------------
        def do_POST(self):
            if not self._authorized():
                return
            url = urlparse(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            if url.path == "/api/upload":
                name = unquote(self.headers.get("X-File-Name", "audio"))
                backend.add_upload(name, self.rfile, length)
                self._json({"ok": True})
                return
            try:
                args = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except json.JSONDecodeError:
                self._json({"error": "JSON incorrecte"}, 400)
                return
            action = url.path.removeprefix("/api/")
            if action == "start":
                err = backend.start(args)
                self._json({"error": err} if err else {"ok": True})
            elif action == "set_lang":
                self._json({"lang": backend.set_lang(str(args.get("lang", "")))})
            elif action == "stop":
                backend.stop()
                self._json({"ok": True})
            elif action == "add_paths":
                self._json({"added": backend.add_paths(args.get("paths", []))})
            elif action == "pick_files":
                self._json({"added": backend.pick_files()})
            elif action == "pick_model_folder":
                self._json({"path": backend.pick_model_folder()})
            elif action == "pick_folder":
                self._json({"out_dir": backend.pick_folder()})
            elif action == "reset_folder":
                backend.reset_folder()
                self._json({"ok": True})
            elif action == "remove":
                backend.remove(int(args.get("id", 0)))
                self._json({"ok": True})
            elif action == "clear_done":
                backend.clear_done()
                self._json({"ok": True})
            elif action == "open_folder":
                backend.open_folder(args.get("id"))
                self._json({"ok": True})
            else:
                self._json({"error": "acció desconeguda"}, 404)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_address[1]}/#t={token}"
    return server, url


def _quote(name: str) -> str:
    from urllib.parse import quote

    return quote(name)


def serve_in_background(server: ThreadingHTTPServer) -> threading.Thread:
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return t

