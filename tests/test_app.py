"""La finestra: el servidor local respon només amb el testimoni i porta la llista de fitxers."""

import json
import sys
import urllib.error
import urllib.request

import pytest

from fabra_subs.app.backend import Backend
from fabra_subs.app.server import STATIC, make_server, serve_in_background


@pytest.fixture()
def app(tmp_path):
    backend = Backend(mode="window")
    server, url = make_server(backend)
    serve_in_background(server)
    base = url.split("/#")[0]
    token = url.split("#t=")[1]
    yield backend, base, token
    server.shutdown()


def call(base, path, token=None, body=None):
    req = urllib.request.Request(base + path, method="GET" if body is None else "POST",
                                 data=None if body is None else json.dumps(body).encode())
    if token:
        req.add_header("X-Fabra-Token", token)
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def test_static_files_are_packaged():
    for name in ("index.html", "app.js", "app.css", "icon.png"):
        assert (STATIC / name).is_file(), name


def test_page_is_served(app):
    _, base, _ = app
    with urllib.request.urlopen(base + "/", timeout=5) as r:
        assert b"Subt\xc3\xadtols" in r.read()


def test_api_needs_token(app):
    _, base, _ = app
    with pytest.raises(urllib.error.HTTPError) as e:
        call(base, "/api/state")
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError):
        call(base, "/api/start", "dolent", {"formats": ["srt"]})


def test_add_and_remove_files(app, tmp_path):
    backend, base, token = app
    a = tmp_path / "entrevista.mp4"
    b = tmp_path / "nota.txt"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    assert call(base, "/api/add_paths", token, {"paths": [str(a)]})["added"] == 1
    assert call(base, "/api/add_paths", token, {"paths": [str(a)]})["added"] == 0  # no repeteix
    assert call(base, "/api/add_paths", token, {"paths": [str(tmp_path)]})["added"] == 0  # carpeta: només vídeo/àudio
    st = call(base, "/api/state", token)
    assert [i["name"] for i in st["items"]] == ["entrevista.mp4"]
    assert st["models"][0]["id"] == "fabra"
    import importlib.util

    if importlib.util.find_spec("faster_whisper"):  # sense fabra-subs[whisper], Whisper no surt a la finestra
        assert [m["id"] for m in st["models"]][1] == "whisper"
    else:
        assert len(st["models"]) == 1
    call(base, "/api/remove", token, {"id": st["items"][0]["id"]})
    assert call(base, "/api/state", token)["items"] == []


def test_start_checks_input(app):
    _, base, token = app
    assert "format" in call(base, "/api/start", token, {"formats": []})["error"]
    assert "Afegeix" in call(base, "/api/start", token, {"formats": ["srt"]})["error"]


def test_other_model_needs_a_name(app, tmp_path):
    _, base, token = app
    f = tmp_path / "a.wav"
    f.write_bytes(b"x")
    call(base, "/api/add_paths", token, {"paths": [str(f)]})
    r = call(base, "/api/start", token, {"formats": ["srt"], "model": "custom", "custom_model": " "})
    assert "Hugging Face" in r["error"]


def test_path_traversal_is_refused(app):
    _, base, _ = app
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/../backend.py", timeout=5)
    assert e.value.code == 404


def test_cli_expands_folders_and_globs(tmp_path):
    from fabra_subs.cli import expand_inputs

    (tmp_path / "sub").mkdir()
    for name in ("a.mp4", "b.ogg", "notes.txt", "sub/c.WAV"):
        (tmp_path / name).write_bytes(b"x")
    files, missing = expand_inputs([str(tmp_path)])
    assert sorted(f.name for f in files) == ["a.mp4", "b.ogg", "c.WAV"]
    files, missing = expand_inputs([str(tmp_path / "*.mp4"), str(tmp_path / "a.mp4"), str(tmp_path / "no.mp4")])
    assert [f.name for f in files] == ["a.mp4"]          # sense repetits
    assert missing == [str(tmp_path / "no.mp4")]


def test_launcher_sends_arguments_to_the_cli(monkeypatch):
    from fabra_subs import cli, launcher

    seen = {}
    monkeypatch.setattr(cli, "main", lambda args: seen.setdefault("cli", args) and 0)
    launcher.main(["video.mp4", "-f", "srt"])
    assert seen["cli"] == ["video.mp4", "-f", "srt"]
    assert launcher._own_console() is False or sys.platform.startswith("win")


def test_launcher_finestra_opens_the_window(monkeypatch):
    from fabra_subs import launcher
    from fabra_subs.app import main as app_main

    seen = {}
    monkeypatch.setattr(app_main, "main", lambda args: seen.setdefault("gui", args))
    launcher.main(["--finestra", "--browser"])
    assert seen["gui"] == ["--browser"]


def test_window_never_overwrites_and_says_slow_speeds(tmp_path):
    from fabra_subs.app.backend import free_name, speed_note

    (tmp_path / "v.srt").write_text("a")
    (tmp_path / "v (2).srt").write_text("b")
    assert free_name(tmp_path, "v", "srt").name == "v (3).srt"
    assert free_name(tmp_path, "v", "vtt").name == "v.vtt"
    assert speed_note(12.3) == "12× més ràpid que el temps real"
    assert speed_note(1.0) == "més o menys al temps real"
    assert speed_note(0.4) == "2,5× més lent que el temps real"


def test_adding_a_done_file_again_redoes_it(tmp_path):
    f = tmp_path / "a.mp3"
    f.write_bytes(b"x")
    b = Backend(mode="window")
    assert b.add_paths([str(f)]) == 1
    b.items[0].status = "done"
    assert b.add_paths([str(f)]) == 1 and len(b.items) == 1 and b.items[0].status == "waiting"
    assert b.add_paths([str(f)]) == 0  # si ja espera, no es duplica


def test_stop_puts_the_rest_back_in_the_queue(tmp_path, monkeypatch):
    import threading

    files = []
    for n in ("a.mp3", "b.mp3"):
        f = tmp_path / n
        f.write_bytes(b"x")
        files.append(f)
    b = Backend(mode="window")
    b.add_paths(files)
    gate = threading.Event()

    class SlowPipe:
        opts = type("O", (), {})()

        def run(self, path, progress=None):
            for i in range(200):
                progress(i, 200)
                gate.set()
                threading.Event().wait(0.01)
            raise AssertionError("no s'ha aturat")

    monkeypatch.setattr(b, "_pipeline", lambda opts: SlowPipe())
    monkeypatch.setattr(b, "_release_later", lambda: None)
    assert b.start({"formats": ["srt"]}) is None
    assert gate.wait(5)
    b.stop()
    assert b.state()["stopping"] is True
    b.worker.join(5)
    assert not b.running
    assert [it.status for it in b.items] == ["waiting", "waiting"]
    assert b.state()["message"].startswith("Aturat")


def test_eta_waits_for_enough_progress():
    from fabra_subs.app.backend import Item

    it = Item(1, None, "a.mp3", status="working", started=100.0)
    it.progress = 0.01
    assert it.eta(now=110.0) is None
    it.progress = 0.25
    assert it.eta(now=110.0) == 30.0
    it.status = "done"
    assert it.eta(now=110.0) is None


def test_the_window_speaks_three_languages(app):
    from fabra_subs import i18n

    backend, base, token = app
    st = call(base, "/api/state", token)
    assert st["lang"] == "ca" and [x["id"] for x in st["langs"]] == ["ca", "es", "en"]
    assert call(base, "/api/set_lang", token, {"lang": "en"})["lang"] == "en"
    st = call(base, "/api/state", token)
    assert st["lang"] == "en" and st["models"][0]["note"] == "Catalan · the default model"
    assert "en" in i18n.config_file().read_text()      # es recorda per a la propera vegada
    assert call(base, "/api/start", token, {"formats": []})["error"] == "Choose at least one format."
    assert call(base, "/api/set_lang", token, {"lang": "fr"})["lang"] == "en"  # una que no hi és no canvia res


def test_every_window_text_has_spanish_and_english():
    import re

    js = (STATIC / "app.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    table = set(re.findall(r'^  "((?:[^"\\]|\\.)*)": \[', js, re.M))
    used = set(re.findall(r'\bt\("((?:[^"\\]|\\.)*)"', js))
    used |= set(re.findall(r"data-t>([^<]+)<", html))
    used |= set(re.findall(r'data-t-(?:title|placeholder)="([^"]+)"', html))
    for cond in re.findall(r"t\(([^()]*\?[^()]*)\)", js):  # t(cond ? "a" : "b")
        used |= set(re.findall(r'"((?:[^"\\]|\\.)*)"', cond))
    used |= set(re.findall(r'(?:waiting|working|done|error|uploading): "([^"]+)"', js))
    used |= set(re.findall(r'^  \w+: "([^"]+)",$', js, re.M))  # FORMAT_INFO
    missing = sorted(u for u in used if u not in table)
    assert not missing, missing


def test_cli_speaks_three_languages(capsys):
    from fabra_subs import i18n
    from fabra_subs.cli import parse_args

    for lang, word in (("ca", "sortida"), ("es", "salida"), ("en", "output")):
        with pytest.raises(SystemExit):
            parse_args(["--lang", lang, "-h"])
        assert word + ":" in capsys.readouterr().out
    i18n.set_lang("ca")


def test_language_comes_from_the_system(monkeypatch):
    from fabra_subs import i18n

    assert i18n.normalize("ca_ES.UTF-8") == "ca" and i18n.normalize("ca-ES-valencia") == "ca"
    assert i18n.normalize("es_ES") == "es" and i18n.normalize("gl_ES") == "es" and i18n.normalize("eu") == "es"
    assert i18n.normalize("en_GB") == "en" and i18n.normalize("fr_FR") == "en"
    assert i18n.normalize("C") is None and i18n.normalize("") is None
    monkeypatch.delenv("FABRA_SUBS_LANG")
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "es_ES.UTF-8")
    assert i18n.detect() == "es"
    i18n.set_lang("en", remember=True)          # el que es tria a la finestra mana sobre el sistema
    assert i18n.detect() == "en"


def test_every_python_text_has_spanish_and_english():
    import ast
    from pathlib import Path

    from fabra_subs.i18n import T

    root = Path(__file__).resolve().parent.parent / "src" / "fabra_subs"
    missing, seen = [], 0
    for py in root.rglob("*.py"):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "_" and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    seen += 1
                    if arg.value not in T:
                        missing.append(f"{py.name}: {arg.value}")
    assert seen > 80 and not missing, missing
