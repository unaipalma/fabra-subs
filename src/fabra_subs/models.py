"""Els models de veu que fabra-subs sap fer servir, amb el nom curt que s'escriu a `-m`.

FABRA és el per defecte. La resta són models oberts de català d'altres autors, provats amb fabra-subs i
amb CPU. Cadascun conserva la seva llicència (vegeu la columna «llicència» de `fabra-subs --models`).

A més d'aquests, `-m` accepta qualsevol carpeta o repositori de Hugging Face que sigui:
- un transductor de NeMo exportat a ONNX per a sherpa-onnx (encoder, decoder, joiner i tokens.txt), o
- un Whisper en format CTranslate2, el de faster-whisper (model.bin, config.json i tokenizer.json).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

TRANSDUCER = "transductor"
WHISPER = "whisper"


@dataclass(frozen=True)
class ModelInfo:
    id: str            # el nom curt: `fabra-subs -m aina`
    name: str          # com surt a la pantalla i als fitxers
    repo: str          # d'on es baixa
    kind: str          # TRANSDUCER o WHISPER
    punctuated: bool   # ja dona signes i majúscules: no cal passar-hi els nostres models
    languages: str
    license: str
    size: str          # el que es baixa la primera vegada
    note: str          # una línia per a la finestra
    source: str        # el model original


CATALOG: list[ModelInfo] = [
    ModelInfo(
        "fabra", "FABRA STT v1", "palmaunai/fabra-stt-ca-v1-onnx", TRANSDUCER, False,
        "català", "CC BY 4.0", "720 MB", "Català · el model per defecte",
        "https://huggingface.co/palmaunai/fabra-stt-ca-conformer-transducer-large-v1",
    ),
    ModelInfo(
        "aina", "AINA ca-es", "palmaunai/aina-stt-ca-es-conformer-onnx", TRANSDUCER, False,
        "català i castellà", "CC BY 4.0", "500 MB", "Català i castellà, també barrejats",
        "https://huggingface.co/projecte-aina/stt_ca-es_conformer_transducer_large",
    ),
    ModelInfo(
        "whisper", "Whisper 3Cat balear (BSC)", "BSC-LT/faster-whisper-3cat-balearic", WHISPER, False,
        "català, sobretot balear", "Apache-2.0", "3 GB", "Fort amb l'accent balear · unes 10 vegades més lent",
        "https://huggingface.co/BSC-LT/whisper-3cat-balearic",
    ),
]

DEFAULT = CATALOG[0]


def find(name: str | None) -> ModelInfo | None:
    """El model del catàleg pel nom curt o pel repositori («aina», «AINA», «palmaunai/…»)."""
    if name is None:
        return DEFAULT
    key = name.strip().lower()
    for m in CATALOG:
        if key in (m.id, m.repo.lower()):
            return m
    return None


def kind_of_folder(folder: Path) -> str | None:
    """Mira quins fitxers té una carpeta per saber quin motor li toca."""
    if (folder / "model.bin").is_file() and (folder / "config.json").is_file():
        return WHISPER
    if (folder / "tokens.txt").is_file() and any(folder.glob("encoder*.onnx")):
        return TRANSDUCER
    return None


def kind_of_repo(repo: str) -> str | None:
    """Com `kind_of_folder`, però per a un repo de Hugging Face (mira la llista de fitxers, sense baixar-los)."""
    from huggingface_hub import HfApi

    try:
        names = set(HfApi().list_repo_files(repo))
    except Exception:
        return None
    if {"model.bin", "config.json"} <= names:
        return WHISPER
    if "tokens.txt" in names and any(n.startswith("encoder") and n.endswith(".onnx") for n in names):
        return TRANSDUCER
    return None


def tokens_have_punctuation(tokens: Path) -> bool:
    """Un transductor que ja escriu signes i majúscules té tokens com «.», «,» o lletres majúscules."""
    try:
        pieces = [line.rsplit(" ", 1)[0] for line in tokens.read_text(encoding="utf-8").splitlines()]
    except OSError:
        return False
    pieces = [p for p in pieces if p and not p.startswith("<")]
    return any(any(c in ".,?!" for c in p) for p in pieces) and any(any(c.isupper() for c in p) for p in pieces)


def table() -> str:
    """El text de `fabra-subs --models`."""
    rows = [("nom", "model", "llengües", "llicència", "baixada")]
    rows += [(m.id, m.name, m.languages, m.license, m.size) for m in CATALOG]
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows]
    lines.insert(1, "  ".join("-" * w for w in widths))
    lines += [
        "",
        "Fes-lo servir amb -m, per exemple: fabra-subs video.mp4 -m aina",
        "També accepta una carpeta o un repo de Hugging Face: transductors de NeMo en ONNX o Whisper de",
        "faster-whisper. Els models que no són FABRA són d'altres autors i conserven la seva llicència.",
    ]
    return "\n".join(lines)
