"""Baixades de Hugging Face amb missatges en català.

Les barres de progrés de huggingface_hub són en anglès i n'hi ha una per fitxer. Aquí s'amaguen i, si cal baixar
alguna cosa, es diu un sol cop què es baixa i quant en porta, mirant com creix la carpeta de la memòria cau.
"""

from __future__ import annotations

from .i18n import _

import os
import sys
import threading
import time
from pathlib import Path
from typing import Callable

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("HF_HUB_VERBOSITY", "error")  # sense «Xet Storage is enabled…» ni «unauthenticated requests…»

Say = Callable[[str], None]


def _default_say(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# Qui escolta els avisos de baixada. La CLI i la finestra el canvien pel seu.
say: Say = _default_say


def _repo_dir(repo: str) -> Path:
    from huggingface_hub.constants import HF_HUB_CACHE

    return Path(HF_HUB_CACHE) / ("models--" + repo.replace("/", "--"))


def _size(folder: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(folder / "blobs"):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def looks_like_path(name: str) -> bool:
    """«C:\\models\\x», «./x», «~/x» o «/x» són carpetes; «usuari/model» és un repo de Hugging Face."""
    return (
        "\\" in name or name.startswith((".", "~", "/")) or (len(name) > 1 and name[1] == ":")
        or name.count("/") > 1
    )


def _has_all(folder: Path, patterns: list[str]) -> bool:
    """Hi ha almenys un fitxer per a cada patró obligatori? (Els *.md i LICENSE* són opcionals.)"""
    from fnmatch import fnmatch

    names = [p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()]
    needed = [p for p in patterns if not p.endswith(".md") and not p.startswith("LICENSE")]
    return all(any(fnmatch(n, pat) for n in names) for pat in needed)


def snapshot(repo: str, allow_patterns: list[str], what: str) -> Path:
    """Com `snapshot_download`, però sense soroll en anglès i amb un avís en català si s'ha de baixar res."""
    from huggingface_hub import snapshot_download
    from huggingface_hub.utils import disable_progress_bars
    from huggingface_hub.utils import logging as hf_logging

    disable_progress_bars()
    hf_logging.set_verbosity_error()  # en importar-se torna a WARNING: cal fer-ho després
    if looks_like_path(repo):
        raise RuntimeError(_("no trobo la carpeta {folder}", folder=repo))
    try:
        local = Path(snapshot_download(repo, allow_patterns=allow_patterns, local_files_only=True))
        if _has_all(local, allow_patterns):
            return local
    except Exception:
        pass  # no hi és (o hi falta alguna cosa): cal baixar-ho

    folder = _repo_dir(repo)
    start = _size(folder) if folder.exists() else 0
    say(_("Baixant {what} de Hugging Face (només la primera vegada)…", what=_(what)))
    done = threading.Event()

    def watch() -> None:
        last = -1
        while not done.wait(2.0):
            mb = (_size(folder) - start) // 1_000_000 if folder.exists() else 0
            if mb != last and mb > 0:
                say(f"  … {mb} MB")
                last = mb

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    try:
        path = Path(snapshot_download(repo, allow_patterns=allow_patterns))
    except Exception as e:
        from huggingface_hub.errors import HFValidationError, RepositoryNotFoundError

        if isinstance(e, (RepositoryNotFoundError, HFValidationError)):
            raise RuntimeError(_("no trobo «{repo}»: no és cap carpeta ni cap repositori públic de Hugging Face",
                                 repo=repo)) from e
        raise RuntimeError(
            _("no s'ha pogut baixar {what} de {repo}. Tens connexió a internet? ({e})", what=_(what), repo=repo,
              e=e.__class__.__name__)
        ) from e
    finally:
        done.set()
        t.join(timeout=3)
    return path
