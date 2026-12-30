"""Els textos que veu l'usuari, en català, castellà o anglès.

Els subtítols sempre són de català (és el que entenen els models); aquí només canvia la llengua de l'eina:
l'ajuda, els missatges, els errors i la finestra. El text original és el català i fa de clau: `_("Fet")`.

Quina llengua: `--lang` (o la que es tria a la finestra) > `FABRA_SUBS_LANG` > la que es va triar l'última
vegada > la del sistema. Si el sistema no en diu res, català.
"""

from __future__ import annotations

import json
import locale
import os
import subprocess
import sys
from pathlib import Path

LANGS = ("ca", "es", "en")
NAMES = {"ca": "Català", "es": "Castellano", "en": "English"}

_current: str | None = None


def config_file() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "fabra-subs" / "config.json"


def normalize(code: str | None) -> str | None:
    """«ca_ES.UTF-8», «es-419», «en_GB»… → ca, es o en. Gallec, basc i asturià → castellà. None si no se sap."""
    if not code:
        return None
    c = code.strip().lower().replace("-", "_").split(".")[0].split("@")[0]
    if not c or c in ("c", "posix"):
        return None
    base = c.split("_")[0]
    if base in ("ca", "va"):
        return "ca"
    if base in ("es", "gl", "eu", "ast", "an"):
        return "es"
    return "en"


def _system() -> str | None:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var)
        if value:
            found = normalize(value.split(":")[0])
            if found:
                return found
    if sys.platform.startswith("win"):
        try:
            import ctypes

            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
            found = normalize(locale.windows_locale.get(lcid))
            if found:
                return found
        except Exception:
            pass
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True,
                                 timeout=2).stdout
            first = out.replace("(", "").replace('"', "").split(",")[0].strip()
            found = normalize(first)
            if found:
                return found
        except Exception:
            pass
    try:
        return normalize(locale.getlocale()[0])
    except (ValueError, TypeError):
        return None


def _saved() -> str | None:
    try:
        value = json.loads(config_file().read_text(encoding="utf-8")).get("lang")
    except (OSError, ValueError, AttributeError):
        return None
    return value if value in LANGS else None


def detect() -> str:
    env = os.environ.get("FABRA_SUBS_LANG")
    if env in LANGS:
        return env
    return _saved() or _system() or "ca"


def lang() -> str:
    global _current
    if _current is None:
        _current = detect()
    return _current


def set_lang(code: str | None, remember: bool = False) -> str:
    """Canvia la llengua de l'eina. Amb `remember`, la desa per a la propera vegada (finestra i consola)."""
    global _current
    if code not in LANGS:
        return lang()
    _current = code
    if remember:
        path = config_file()
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            data = {}
        data["lang"] = code
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass
    return code


def _(text: str, **values) -> str:
    """El text en la llengua de l'eina. Amb valors, els hi posa: `_("no trobo «{m}»", m=nom)`."""
    code = lang()
    if code != "ca":
        pair = T.get(text)
        if pair:
            text = pair[0] if code == "es" else pair[1]
    return text.format(**values) if values else text


# català: (castellà, anglès)
T: dict[str, tuple[str, str]] = {
    # --- línia d'ordres ---------------------------------------------------------------------------
    "Subtítols en català (SRT, VTT, ASS, TXT o JSON) per a qualsevol vídeo o àudio, amb el model FABRA.\n"
    "Tot es fa al teu ordinador.": (
        "Subtítulos en catalán (SRT, VTT, ASS, TXT o JSON) para cualquier vídeo o audio, con el modelo FABRA.\n"
        "Todo se hace en tu ordenador.",
        "Catalan subtitles (SRT, VTT, ASS, TXT or JSON) for any video or audio file, with the FABRA model.\n"
        "Everything runs on your computer."),
    "entrada": ("entrada", "input"),
    "sortida": ("salida", "output"),
    "text": ("texto", "text"),
    "subtítols": ("subtítulos", "subtitles"),
    "model i rendiment": ("modelo y rendimiento", "model and performance"),
    "altres": ("otras", "other"),
    "FITXER": ("ARCHIVO", "FILE"),
    "CARPETA": ("CARPETA", "FOLDER"),
    "vídeos, àudios o carpetes (qualsevol format que llegeixi ffmpeg)": (
        "vídeos, audios o carpetas (cualquier formato que lea ffmpeg)",
        "videos, audio files or folders (any format ffmpeg can read)"),
    "separats per comes: {formats} (per defecte: srt)": (
        "separados por comas: {formats} (por defecto: srt)", "comma-separated: {formats} (default: srt)"),
    "on es desen (per defecte, al costat de cada fitxer)": (
        "dónde se guardan (por defecto, junto a cada archivo)", "where to save them (default: next to each file)"),
    "escriu el resultat per pantalla en lloc d'un fitxer": (
        "escribe el resultado por pantalla en lugar de en un archivo", "print the result instead of writing a file"),
    "sobreescriu els fitxers que ja existeixin": (
        "sobrescribe los archivos que ya existan", "overwrite files that already exist"),
    "sense puntuació ni majúscules (tal com el dona el model)": (
        "sin puntuación ni mayúsculas (tal como lo da el modelo)",
        "no punctuation or capital letters (raw model output)"),
    "digits (per defecte): de l'11 amunt, percentatges i decimals en xifres; words: en lletres, tal com es diuen": (
        "digits (por defecto): del 11 en adelante, porcentajes y decimales en cifras; words: en letras, tal como "
        "se dicen",
        "digits (default): 11 and up, percentages and decimals as figures; words: spelled out, as spoken"),
    "experimental: qui parla. «auto» ho detecta (fins a 8 veus) o digues quantes n'hi ha. Afegeix [P1], [P2]… al "
    "SRT i «Parlant 1:» al TXT": (
        "experimental: quién habla. «auto» lo detecta (hasta 8 voces) o di cuántas hay. Añade [P1], [P2]… al SRT y "
        "«Hablante 1:» al TXT",
        "experimental: who is speaking. «auto» detects it (up to 8 voices), or give the number of speakers. Adds "
        "[P1], [P2]… to SRT and «Speaker 1:» to TXT"),
    "caràcters per línia (per defecte: 42)": ("caracteres por línea (por defecto: 42)",
                                              "characters per line (default: 42)"),
    "línies per subtítol (per defecte: 2)": ("líneas por subtítulo (por defecto: 2)",
                                             "lines per subtitle (default: 2)"),
    "segons com a màxim per subtítol (per defecte: 6)": ("segundos como máximo por subtítulo (por defecto: 6)",
                                                         "maximum seconds per subtitle (default: 6)"),
    "fabra (per defecte) o whisper; o una carpeta o un repo de Hugging Face": (
        "fabra (por defecto) o whisper; o una carpeta o un repo de Hugging Face",
        "fabra (default) or whisper; or a folder or a Hugging Face repo"),
    "llista els models provats, amb la llicència i la mida": (
        "lista los modelos probados, con la licencia y el tamaño", "list the tested models, with license and size"),
    "int8: 140 MB en lloc de 480 MB, una mica pitjor (per defecte: fp32; Whisper sempre és int8)": (
        "int8: 140 MB en lugar de 480 MB, algo peor (por defecto: fp32; Whisper siempre es int8)",
        "int8: 140 MB instead of 480 MB, slightly worse (default: fp32; Whisper is always int8)"),
    "fils de CPU (per defecte: tots)": ("hilos de CPU (por defecto: todos)", "CPU threads (default: all)"),
    "cuda necessita la versió GPU de sherpa-onnx (per defecte: auto)": (
        "cuda necesita la versión GPU de sherpa-onnx (por defecto: auto)",
        "cuda needs the GPU build of sherpa-onnx (default: auto)"),
    "nemo: el .nemo original amb PyTorch, cal fabra-subs[nemo] (per defecte: onnx)": (
        "nemo: el .nemo original con PyTorch, necesita fabra-subs[nemo] (por defecto: onnx)",
        "nemo: the original .nemo with PyTorch, needs fabra-subs[nemo] (default: onnx)"),
    "llengua de l'eina: ca, es o en (els subtítols sempre són de català)": (
        "idioma de la herramienta: ca, es o en (los subtítulos siempre son en catalán)",
        "language of the tool: ca, es or en (subtitles are always in Catalan)"),
    "no mostris res llevat dels errors": ("no muestres nada salvo los errores", "show nothing but errors"),
    "mostra la versió": ("muestra la versión", "show the version"),
    "mostra aquesta ajuda": ("muestra esta ayuda", "show this help"),
    "format desconegut: {bad}. Tria entre: {formats}": (
        "formato desconocido: {bad}. Elige entre: {formats}", "unknown format: {bad}. Choose from: {formats}"),
    "(buit)": ("(vacío)", "(empty)"),
    "--chunk ha d'estar entre 5 i 30 segons (el model s'ha afinat amb clips de fins a 30 s)": (
        "--chunk debe estar entre 5 y 30 segundos (el modelo se afinó con clips de hasta 30 s)",
        "--chunk must be between 5 and 30 seconds (the model was fine-tuned on clips of up to 30 s)"),
    "--speakers ha de ser un número (1, 2, 3…) o «auto»": (
        "--speakers debe ser un número (1, 2, 3…) o «auto»", "--speakers must be a number (1, 2, 3…) or «auto»"),
    "--stdout només funciona amb un fitxer i un format": (
        "--stdout solo funciona con un archivo y un formato", "--stdout only works with one file and one format"),
    "no trobo «{m}»": ("no encuentro «{m}»", "can't find «{m}»"),
    "no hi ha cap vídeo ni àudio": ("no hay ningún vídeo ni audio", "there is no video or audio file"),
    "{name}: ja hi ha {existing}, me'l salto (--overwrite per refer-lo)": (
        "{name}: ya existe {existing}, lo salto (--overwrite para rehacerlo)",
        "{name}: {existing} already exists, skipping (--overwrite to redo it)"),
    "no he pogut carregar el model: {e}": ("no he podido cargar el modelo: {e}", "could not load the model: {e}"),
    "puntuació": ("puntuación", "punctuation"),
    "puntuació del model": ("puntuación del modelo", "model punctuation"),
    "números en xifres": ("números en cifras", "numbers as figures"),
    "qui parla": ("quién habla", "speakers"),
    "{name}: error inesperat ({e}). Si es repeteix, obre una incidència a GitHub.": (
        "{name}: error inesperado ({e}). Si se repite, abre una incidencia en GitHub.",
        "{name}: unexpected error ({e}). If it happens again, please open an issue on GitHub."),
    "a {where}": ("en {where}", "in {where}"),
    "avís: aquesta versió de NeMo no dona temps per paraula; els temps són aproximats": (
        "aviso: esta versión de NeMo no da tiempos por palabra; los tiempos son aproximados",
        "warning: this NeMo version gives no word timings; times are approximate"),
    "Fet: {n} fitxer, {audio} d'àudio en {time} ({speed}× més ràpid que el temps real).": (
        "Hecho: {n} archivo, {audio} de audio en {time} ({speed}× más rápido que el tiempo real).",
        "Done: {n} file, {audio} of audio in {time} ({speed}× faster than real time)."),
    "Fet: {n} fitxers, {audio} d'àudio en {time} ({speed}× més ràpid que el temps real).": (
        "Hecho: {n} archivos, {audio} de audio en {time} ({speed}× más rápido que el tiempo real).",
        "Done: {n} files, {audio} of audio in {time} ({speed}× faster than real time)."),
    "error: ": ("error: ", "error: "),
    # --- models -----------------------------------------------------------------------------------
    "nom": ("nombre", "name"),
    "model": ("modelo", "model"),
    "llengües": ("idiomas", "languages"),
    "llicència": ("licencia", "license"),
    "baixada": ("descarga", "download"),
    "català": ("catalán", "Catalan"),
    "català, sobretot balear": ("catalán, sobre todo balear", "Catalan, especially Balearic"),
    "Català · el model per defecte": ("Catalán · el modelo por defecto", "Catalan · the default model"),
    "Fort amb l'accent balear · unes 10 vegades més lent": (
        "Fuerte con el acento balear · unas 10 veces más lento", "Strong with Balearic accents · about 10× slower"),
    "{note} · {size} la primera vegada": ("{note} · {size} la primera vez", "{note} · {size} the first time"),
    "Fes-lo servir amb -m, per exemple: fabra-subs video.mp4 -m whisper": (
        "Úsalo con -m, por ejemplo: fabra-subs video.mp4 -m whisper",
        "Use it with -m, for example: fabra-subs video.mp4 -m whisper"),
    "També accepta una carpeta o un repo de Hugging Face: transductors de NeMo en ONNX o Whisper de": (
        "También acepta una carpeta o un repo de Hugging Face: transductores de NeMo en ONNX o Whisper de",
        "It also takes a folder or a Hugging Face repo: NeMo transducers in ONNX, or Whisper models in"),
    "faster-whisper. Els models que no són FABRA són d'altres autors i conserven la seva llicència.": (
        "faster-whisper. Los modelos que no son FABRA son de otros autores y mantienen su licencia.",
        "faster-whisper format. Models other than FABRA belong to their authors and keep their license."),
    # --- motors i baixades ---------------------------------------------------------------------------
    "el model de veu": ("el modelo de voz", "the speech model"),
    "el model Whisper": ("el modelo Whisper", "the Whisper model"),
    "el model de puntuació": ("el modelo de puntuación", "the punctuation model"),
    "el model de majúscules": ("el modelo de mayúsculas", "the capitalization model"),
    "Baixant {what} de Hugging Face (només la primera vegada)…": (
        "Descargando {what} de Hugging Face (solo la primera vez)…",
        "Downloading {what} from Hugging Face (first time only)…"),
    "no trobo la carpeta {folder}": ("no encuentro la carpeta {folder}", "can't find the folder {folder}"),
    "no trobo «{repo}»: no és cap carpeta ni cap repositori públic de Hugging Face": (
        "no encuentro «{repo}»: no es ninguna carpeta ni ningún repositorio público de Hugging Face",
        "can't find «{repo}»: it is neither a folder nor a public Hugging Face repository"),
    "no s'ha pogut baixar {what} de {repo}. Tens connexió a internet? ({e})": (
        "no se ha podido descargar {what} de {repo}. ¿Tienes conexión a internet? ({e})",
        "could not download {what} from {repo}. Are you connected to the internet? ({e})"),
    "Carregant el model de veu…": ("Cargando el modelo de voz…", "Loading the speech model…"),
    "avís: no he pogut carregar la puntuació ({e}); continuo sense": (
        "aviso: no he podido cargar la puntuación ({e}); sigo sin ella",
        "warning: could not load punctuation ({e}); continuing without it"),
    "Carregant el model de parlants (la primera vegada es baixa)…": (
        "Cargando el modelo de hablantes (la primera vez se descarga)…",
        "Loading the speaker model (downloaded the first time)…"),
    "No trobo ffmpeg. Instal·la `imageio-ffmpeg` (pip) o ffmpeg al sistema.": (
        "No encuentro ffmpeg. Instala `imageio-ffmpeg` (pip) o ffmpeg en el sistema.",
        "Can't find ffmpeg. Install `imageio-ffmpeg` (pip) or ffmpeg on your system."),
    "no existeix": ("no existe", "it does not exist"),
    "no és un vídeo o àudio vàlid (o està malmès)": ("no es un vídeo o audio válido (o está dañado)",
                                                     "it is not a valid video or audio file (or it is damaged)"),
    "no tinc permís per llegir-lo": ("no tengo permiso para leerlo", "I don't have permission to read it"),
    "ffmpeg no l'ha pogut descodificar": ("ffmpeg no lo ha podido descodificar", "ffmpeg could not decode it"),
    "no el puc llegir: {why}.": ("no lo puedo leer: {why}.", "can't read it: {why}."),
    "{path} no té cap pista d'àudio.": ("{path} no tiene ninguna pista de audio.", "{path} has no audio track."),
    "motor desconegut: {engine}": ("motor desconocido: {engine}", "unknown engine: {engine}"),
    "A {local} hi falten fitxers: calen {parts} ({precision}) i tokens.txt.": (
        "En {local} faltan archivos: hacen falta {parts} ({precision}) y tokens.txt.",
        "Files are missing in {local}: it needs {parts} ({precision}) and tokens.txt."),
    "{model} no és un model que fabra-subs sàpiga fer servir. Accepta transductors de NeMo exportats a ONNX "
    "(encoder, decoder i joiner{suffix}.onnx i tokens.txt), com FABRA o AINA, o Whisper en format CTranslate2 "
    "(faster-whisper). Escriu «fabra-subs --models» per veure els models provats.": (
        "{model} no es un modelo que fabra-subs sepa usar. Acepta transductores de NeMo exportados a ONNX "
        "(encoder, decoder y joiner{suffix}.onnx y tokens.txt), como FABRA o AINA, o Whisper en formato CTranslate2 "
        "(faster-whisper). Escribe «fabra-subs --models» para ver los modelos probados.",
        "{model} is not a model fabra-subs can use. It takes NeMo transducers exported to ONNX "
        "(encoder, decoder and joiner{suffix}.onnx plus tokens.txt), like FABRA or AINA, or Whisper in CTranslate2 "
        "format (faster-whisper). Run «fabra-subs --models» to see the tested models."),
    "Falta sherpa-onnx. Instal·la'l amb `pip install sherpa-onnx`.": (
        "Falta sherpa-onnx. Instálalo con `pip install sherpa-onnx`.",
        "sherpa-onnx is missing. Install it with `pip install sherpa-onnx`."),
    "els models Whisper necessiten faster-whisper. Instal·la'l amb `pip install \"fabra-subs[whisper]\"`.": (
        "los modelos Whisper necesitan faster-whisper. Instálalo con `pip install \"fabra-subs[whisper]\"`.",
        "Whisper models need faster-whisper. Install it with `pip install \"fabra-subs[whisper]\"`."),
    "a {local} hi falta model.bin: cal un Whisper en format CTranslate2 (faster-whisper)": (
        "en {local} falta model.bin: hace falta un Whisper en formato CTranslate2 (faster-whisper)",
        "model.bin is missing in {local}: it needs a Whisper model in CTranslate2 format (faster-whisper)"),
    "El repositori {repo} no té cap fitxer .nemo.": ("El repositorio {repo} no tiene ningún archivo .nemo.",
                                                    "The repository {repo} has no .nemo file."),
    "aquesta versió (.exe) només porta el motor ONNX: treu --engine nemo, o instal·la fabra-subs amb pip.": (
        "esta versión (.exe) solo lleva el motor ONNX: quita --engine nemo, o instala fabra-subs con pip.",
        "this build (.exe) only has the ONNX engine: drop --engine nemo, or install fabra-subs with pip."),
    "Falta NeMo. Instal·la'l amb `pip install \"fabra-subs[nemo]\"` o fes servir --engine onnx.": (
        "Falta NeMo. Instálalo con `pip install \"fabra-subs[nemo]\"` o usa --engine onnx.",
        "NeMo is missing. Install it with `pip install \"fabra-subs[nemo]\"` or use --engine onnx."),
    "No trobo {name} a {local}": ("No encuentro {name} en {local}", "Can't find {name} in {local}"),
    "la baixada de {url} no és la que esperava (SHA-256 diferent)": (
        "la descarga de {url} no es la esperada (SHA-256 distinto)",
        "the download from {url} is not the expected one (SHA-256 mismatch)"),
    "{model} no és un ONNX de Nemotron 3 Diarization": ("{model} no es un ONNX de Nemotron 3 Diarization",
                                                        "{model} is not a Nemotron 3 Diarization ONNX"),
    "Parlant {n}": ("Hablante {n}", "Speaker {n}"),
    # --- finestra ----------------------------------------------------------------------------------
    "FABRA · Subtítols en català": ("FABRA · Subtítulos en catalán", "FABRA · Catalan subtitles"),
    "obre-la al navegador en lloc d'una finestra pròpia": ("ábrela en el navegador en lugar de en una ventana propia",
                                                          "open it in the browser instead of its own window"),
    "port local (per defecte, un de lliure)": ("puerto local (por defecto, uno libre)",
                                               "local port (default: any free one)"),
    "FABRA Subtítols: {url}\n(tanca aquesta finestra o prem Ctrl+C per sortir)": (
        "FABRA Subtítulos: {url}\n(cierra esta ventana o pulsa Ctrl+C para salir)",
        "FABRA Subtitles: {url}\n(close this window or press Ctrl+C to quit)"),
    "Vídeo i àudio ({exts})": ("Vídeo y audio ({exts})", "Video and audio ({exts})"),
    "Tots els fitxers (*.*)": ("Todos los archivos (*.*)", "All files (*.*)"),
    "Ja s'està fent.": ("Ya se está haciendo.", "Already working."),
    "Tria almenys un format.": ("Elige al menos un formato.", "Choose at least one format."),
    "Afegeix primer algun vídeo o àudio.": ("Añade primero algún vídeo o audio.", "Add a video or audio file first."),
    "Escriu el repositori de Hugging Face o tria la carpeta del model.": (
        "Escribe el repositorio de Hugging Face o elige la carpeta del modelo.",
        "Type the Hugging Face repository or choose the model folder."),
    "Aturant…": ("Deteniendo…", "Stopping…"),
    "Preparant els models (la primera vegada es baixen, pot trigar una estona)…": (
        "Preparando los modelos (la primera vez se descargan, puede tardar un rato)…",
        "Getting the models ready (they are downloaded the first time, this can take a while)…"),
    "No s'ha pogut carregar el model: {e}": ("No se ha podido cargar el modelo: {e}", "Could not load the model: {e}"),
    "Error inesperat: {e}": ("Error inesperado: {e}", "Unexpected error: {e}"),
    "Aturat. Els que falten són a la cua.": ("Detenido. Los que faltan siguen en la cola.",
                                            "Stopped. The rest are still in the queue."),
    "{speed}× més ràpid que el temps real": ("{speed}× más rápido que el tiempo real", "{speed}× faster than real time"),
    "més o menys al temps real": ("más o menos en tiempo real", "about real time"),
    "{speed}× més lent que el temps real": ("{speed}× más lento que el tiempo real", "{speed}× slower than real time"),
}
