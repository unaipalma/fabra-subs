# fabra-subs

[![tests](https://github.com/unaipalma/fabra-subs/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/unaipalma/fabra-subs/actions/workflows/tests.yml)
[![executables](https://github.com/unaipalma/fabra-subs/actions/workflows/build-exe.yml/badge.svg)](https://github.com/unaipalma/fabra-subs/actions/workflows/build-exe.yml)
[![llicència](https://img.shields.io/badge/llic%C3%A8ncia-Apache--2.0-blue)](https://github.com/unaipalma/fabra-subs/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%E2%80%933.13-3776AB?logo=python&logoColor=white)](https://github.com/unaipalma/fabra-subs/blob/main/pyproject.toml)
[![Windows · macOS · Linux](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-CPU-555)](#instal%C2%B7laci%C3%B3)
[![model a Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20model-FABRA%20STT%20v1-FFD21E)](https://huggingface.co/palmaunai/fabra-stt-ca-v1-onnx)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Unai%20Palma-0A66C2?logo=data:image/svg%2bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHBhdGggZmlsbD0iI2ZmZiIgZD0iTTIwLjQ1IDIwLjQ1aC0zLjU2di01LjU3YzAtMS4zMy0uMDItMy4wNC0xLjg1LTMuMDQtMS44NSAwLTIuMTQgMS40NS0yLjE0IDIuOTR2NS42N0g5LjM1VjloMy40MXYxLjU2aC4wNWMuNDgtLjkgMS42NC0xLjg1IDMuMzctMS44NSAzLjYgMCA0LjI3IDIuMzcgNC4yNyA1LjQ2djYuMjh6TTUuMzQgNy40M2EyLjA2IDIuMDYgMCAxIDEgMC00LjEzIDIuMDYgMi4wNiAwIDAgMSAwIDQuMTN6TTcuMTIgMjAuNDVIMy41NlY5aDMuNTZ2MTEuNDV6TTIyLjIyIDBIMS43N0MuNzkgMCAwIC43NyAwIDEuNzN2MjAuNTRDMCAyMy4yMy43OSAyNCAxLjc3IDI0aDIwLjQ1Yy45OCAwIDEuNzgtLjc3IDEuNzgtMS43M1YxLjczQzI0IC43NyAyMy4yIDAgMjIuMjIgMHoiLz48L3N2Zz4K)](https://www.linkedin.com/in/unaipalma)
[![release](https://img.shields.io/github/v/release/unaipalma/fabra-subs?label=versi%C3%B3)](https://github.com/unaipalma/fabra-subs/releases/latest)
[![baixades](https://img.shields.io/github/downloads/unaipalma/fabra-subs/total?label=baixades)](https://github.com/unaipalma/fabra-subs/releases)
[![PyPI](https://img.shields.io/pypi/v/fabra-subs)](https://pypi.org/project/fabra-subs/)

**Subtítols en català, ben fets, per a qualsevol vídeo o àudio. Al teu ordinador, sense internet un cop instal·lat.**

Escrius `fabra-subs video.mp4` i en surt un `.srt` amb puntuació, majúscules, números en xifres i talls de línia com
els d'un subtitulador. Funciona a **Windows, macOS i Linux**, en CPU, i no necessita PyTorch.

![fabra-subs a la terminal](https://raw.githubusercontent.com/unaipalma/fabra-subs/main/docs/cli.png)

Si no vols terminal, hi ha una finestra senzilla (`fabra-subs-gui`, o l'executable de Windows): hi deixes anar els
fitxers i prem «Fes els subtítols». Les opcions (formats, puntuació, carpeta, model i idioma) són a la roda dentada, i
es poden aturar a mig fer amb «Atura».

<img src="https://raw.githubusercontent.com/unaipalma/fabra-subs/main/docs/finestra.png" alt="La finestra de fabra-subs" width="480">

![Subtítols ASS paraula a paraula](https://raw.githubusercontent.com/unaipalma/fabra-subs/main/docs/karaoke.gif)

**English.** Offline subtitles for **Catalan** audio and video (SRT, VTT, ASS karaoke, TXT, JSON), with punctuation,
capitalisation and numbers as digits. Windows, macOS and Linux, on CPU, no PyTorch. You don't need to speak Catalan to
use it: the window, the installer and the command line are also in English (`fabra-subs --lang en`, or the gear →
Language). The audio has to be in Catalan, and the subtitles come out in Catalan.

**Castellano.** Subtítulos sin conexión para audio y vídeo **en catalán** (SRT, VTT, ASS karaoke, TXT, JSON), con
puntuación, mayúsculas y números en cifras. Windows, macOS y Linux, con CPU y sin PyTorch. No hace falta saber catalán
para usarlo: la ventana, el instalador y la línea de órdenes también están en castellano (`fabra-subs --lang es`, o la
rueda dentada → Idioma). El audio tiene que ser en catalán, y los subtítulos salen en catalán.

## Per a qui és

- **Periodistes:** entrevistes i rodes de premsa a text (`-f txt`), amb qui parla (`--speakers 2`).
- **Docents i escoles:** subtítols per a vídeos de classe, accessibles i sense pujar res enlloc.
- **Youtubers i creadors:** SRT per a YouTube, Premiere, DaVinci o CapCut, i **ASS paraula a paraula** per a Reels,
  Shorts i TikTok.
- **Desenvolupadors:** biblioteca Python i imatge Docker.

## Instal·lació

### Windows sense res instal·lat

A les [Releases](https://github.com/unaipalma/fabra-subs/releases) n'hi ha dues versions:

- **Instal·lador** (`fabra-subs-windows-setup.exe`): no demana administrador, posa FABRA Subtítols al menú d'inici
  i l'ordre `fabra-subs` a la terminal, i es desinstal·la des de la configuració de Windows com qualsevol programa.
- **Portable** (`fabra-subs-windows-portable.zip`): un sol `fabra-subs.exe` que pots posar on vulguis, fins i tot en un
  USB. Amb doble clic obre la finestra; des d'una terminal fa de consola (`fabra-subs.exe video.mp4`).

La primera vegada baixa els models (uns 700 MB) a la carpeta de l'usuari, i després funciona sense internet.

L'executable no està signat, així que Windows pot avisar amb «Windows ha protegit l'ordinador». Prem «Més
informació» i després «Executa igualment».

### Amb Python (Windows, macOS, Linux)

```bash
pip install fabra-subs
```

Cal Python 3.10 o més nou. No cal instal·lar ffmpeg: ja ve inclòs (si en tens un al sistema, es fa servir aquell).

### Amb Docker

```bash
docker build -t fabra-subs https://github.com/unaipalma/fabra-subs.git
docker run --rm -v "$PWD:/dades" -v fabra-models:/models fabra-subs entrevista.mp4 -f srt,txt
```

## Ús

La finestra fa servir el visor web del sistema (WebView2 a Windows, WebKit a macOS). Si no n'hi ha, com passa en
molts Linux, s'obre al navegador; tot continua passant al teu ordinador, perquè el servidor només escolta a
`127.0.0.1`.

```bash
fabra-subs-gui                          # la finestra (--browser: al navegador)
fabra-subs video.mp4                    # → video.srt al costat del vídeo
fabra-subs video.mp4 -f srt,vtt,txt     # diversos formats
fabra-subs reel.mp4 -f ass              # paraula a paraula, per a xarxes
fabra-subs entrevista.m4a -f txt --speakers 2
fabra-subs classes/ -o subtitols/       # una carpeta sencera (els models es carreguen un sol cop)
fabra-subs nota.ogg -f txt --stdout     # per pantalla
```

Cremar els subtítols al vídeo:

```bash
ffmpeg -i video.mp4 -vf subtitles=video.srt -c:a copy video_subtitulat.mp4
ffmpeg -i reel.mp4 -vf ass=reel.ass -c:a copy reel_subtitulat.mp4
```

| Opció | Per defecte | Què fa |
|---|---|---|
| `-f, --format` | `srt` | `srt`, `vtt`, `ass`, `txt`, `json`, separats per comes |
| `-o, --output-dir` | carpeta de l'entrada | on es desen els fitxers |
| `--speakers N\|auto` | (no) | experimental: qui parla. `[P1]` al SRT, `Parlant 1:` al TXT, `<v>` al VTT |
| `--no-punctuation` | | text tal com el dona el model, en minúscules i sense signes |
| `--numbers words` | `digits` | deixa els números en lletres |
| `--precision int8` | `fp32` | model de 140 MB en lloc de 480 MB (una mica pitjor, vegeu la taula) |
| `--device cuda` | `auto` | GPU NVIDIA (cal la versió GPU de sherpa-onnx) |
| `--threads` | tots | fils de CPU |
| `--max-chars / --max-lines / --max-duration` | `42 / 2 / 6` | format dels subtítols |
| `-m, --model` | `fabra` | `whisper`, una carpeta o un repo de Hugging Face (vegeu [Models](#models)) |
| `--models` | | la llista de models, amb la llicència i la mida |
| `--engine nemo` | `onnx` | el model `.nemo` original (cal `pip install "fabra-subs[nemo]"`) |
| `--lang ca\|es\|en` | el del sistema | idioma dels missatges i de l'ajuda (els subtítols sempre són de català) |
| `--overwrite`, `-q`, `--stdout` | | sobreescriure, silenci, per pantalla |

## Amb una IA

Qualsevol assistent que pugui fer servir una terminal (Claude Code, Codex, Cursor, Gemini CLI…) ja el pot fer servir
sense res més. Digues-li, per exemple: «instal·la `fabra-subs` amb pip i fes-me els subtítols de `entrevista.mp4`».
Per a una IA, el més còmode és treure el text per la sortida estàndard:

```bash
pip install fabra-subs
fabra-subs entrevista.mp4 --stdout -f txt -q      # només el text
fabra-subs entrevista.mp4 --stdout -f json -q     # amb els temps de cada paraula
```

## Models

Per defecte fa servir FABRA, però en pots triar un altre, des de la consola amb `-m` o des de la finestra a «Opcions → Model».
Tots funcionen amb CPU i sense internet un cop baixats:

| `-m` | Model | Llengües | Llicència | Baixada | Amb CPU |
|---|---|---|---|---|---|
| `fabra` | [FABRA STT v1](https://huggingface.co/palmaunai/fabra-stt-ca-conformer-transducer-large-v1) (per defecte) | català | CC BY 4.0 | 720 MB | ràpid |
| `whisper` | [Whisper 3Cat balear](https://huggingface.co/BSC-LT/whisper-3cat-balearic), del BSC | català, sobretot balear | Apache-2.0 | 3 GB | unes 10 vegades més lent |

```bash
fabra-subs entrevista.mp4 -m whisper   # amb el Whisper del BSC
fabra-subs --models                    # la llista, amb la llicència de cada model
```

- **Whisper 3Cat balear** és un Whisper gran (1.550 milions de paràmetres) que el BSC ha afinat amb programes de 3Cat,
  sobretot per a l'accent balear. És el Whisper català que millor queda a l'Arena dels que van bé amb CPU. Amb CPU va
  més o menys a temps real, o sigui que una hora de vídeo triga una hora, i necessita uns 3 GB de RAM. Només entén
  català: si es barreja amb castellà, val més FABRA. Com tots els Whisper, on no hi ha veu de vegades s'inventa
  frases: fabra-subs descarta les que el model dona amb poca confiança, però alguna se'n pot escapar. Als
  executables ja hi va; amb pip, instal·la `pip install "fabra-subs[whisper]"`.

Per comparar-los amb dades, mira el [Catalan ASR Arena](https://huggingface.co/spaces/BSC-LT/CATALAN-ASR-ARENA) del BSC.
Whisper és del BSC, es baixa tal com el publica i conserva la seva llicència.

### Un model que no és a la llista

`-m` també accepta una carpeta del teu ordinador o un repositori de Hugging Face, i a la finestra hi ha
«Opcions → Model → Un altre model…»:

```bash
fabra-subs video.mp4 -m C:\models\el-meu-model    # una carpeta
fabra-subs video.mp4 -m usuari/el-seu-model         # un repositori de Hugging Face
```

Pot ser de dos tipus:

- **Un transductor de NeMo exportat a ONNX** per a [sherpa-onnx](https://k2-fsa.github.io/sherpa/onnx/), amb
  `encoder.onnx`, `decoder.onnx`, `joiner.onnx` i `tokens.txt` (o les versions `.int8.onnx` amb `--precision int8`).
- **Un Whisper en format CTranslate2**, el de [faster-whisper](https://github.com/SYSTRAN/faster-whisper), amb
  `model.bin`, `config.json` i `tokenizer.json`. Amb pip cal instal·lar-lo amb `pip install "fabra-subs[whisper]"`.

Si el model ja posa signes i majúscules, fabra-subs no hi passa els seus. Si li passes un model que no sap fer servir,
t'ho diu.

## Què fa per dins

1. **Àudio:** qualsevol format que llegeixi ffmpeg, a 16 kHz mono.
2. **Trossos per silencis:** com a molt 20 s, tallats al punt més silenciós (no per la meitat d'una frase).
3. **Veu a text:** [FABRA STT v1](https://huggingface.co/palmaunai/fabra-stt-ca-conformer-transducer-large-v1)
   exportat a ONNX i executat amb [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), amb el temps de cada paraula.
4. **Puntuació** amb el model de [Softcatalà](https://huggingface.co/softcatala/fullstop-catalan-punctuation-prediction)
   i **majúscules de noms propis** amb el d'[UMUTeam](https://huggingface.co/UMUTeam/catalan_capitalization_punctuation_restoration_int8).
5. **Números en xifres:** de l'11 amunt, percentatges i decimals (`quatre mil vuit-cents noranta-dos` → `4.892`,
   `vint-i-cinc per cent` → `25 %`, `tres coma cinc` → `3,5`). De l'1 al 10 en lletres, com mana l'estil de subtitulació.
6. **Subtítols:** 2 línies de 42 caràcters com a molt, 6 s per subtítol, talls després de punts i comes, sense
   subtítols d'una sola paraula i sense solapaments.
7. **Qui parla** (opcional): [Nemotron 3 Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) de NVIDIA, en
   ONNX. Detecta fins a 8 parlants. Si en demanes més, fa servir segmentació pyannote 3.0 i veus amb TitaNet.

## Resultats

> **Mesura pròpia, no oficial.** Són proves fetes per nosaltres, no un rànquing independent. El resultat oficial de
> FABRA serà el del [Catalan ASR Arena](https://huggingface.co/spaces/BSC-LT/CATALAN-ASR-ARENA) del BSC.

Mesurat amb **FLEURS català, dev** (404 clips, 78 min), en una CPU de 4 nuclis, normalització de FLEURS
(minúscules, sense signes).

| | WER (mesura pròpia) | Velocitat | Mida |
|---|---|---|---|
| NeMo (`.nemo` original) | 5,18 % | 10,6× temps real | 480 MB + PyTorch |
| **ONNX fp32 (per defecte)** | **5,13 %** | **12,5×** | 480 MB |
| ONNX int8 | 5,23 % | 9,7× | 140 MB |
| ONNX fp32 + números en xifres | **3,48 %** | | |

Les xifres baixen tant perquè les referències de FLEURS escriuen els números en xifres: en els clips amb números, el
WER passa del 19,1 % al 7,0 %.

Puntuació (mesura pròpia, FLEURS dev, text de referència en blocs de 8 frases): punt F1 0,87, coma F1 0,75.
Majúscules de noms propis a mitja frase: F1 0,81 (precisió 0,90).

Qui parla: és **experimental**. S'ha provat amb reunions simulades en català de 2 a 6 veus, i encara no amb reunions
reals. Amb `--speakers auto` detecta sol quants parlants hi ha (fins a 8). Si ho saps, `--speakers 3` evita que en
surtin de més. Quan dues persones parlen alhora, el text continua sortint barrejat.

## Limitacions

- Pensat per a català. El castellà i les frases que barregen català i castellà només s'han provat amb una gravació
  curta: van bé, però als canvis d'idioma a mitja frase falla més (per exemple, «así que» surt «així que»).
- Pot normalitzar algunes formes dialectals cap a l'estàndard central.
- La puntuació és automàtica: als subtítols per publicar, fes-hi una ullada.
- Processa fitxers; no és en directe.

## Com a biblioteca

```python
from pathlib import Path
from fabra_subs.pipeline import Options, Pipeline

pipe = Pipeline(Options(speakers=None))     # carrega els models un sol cop
result = pipe.run(Path("video.mp4"))
print(pipe.render(result, "srt"))
```

## Desenvolupament

```bash
git clone https://github.com/unaipalma/fabra-subs && cd fabra-subs
pip install -e ".[test]"
pytest                      # no baixa cap model
python packaging/build.py   # executables amb PyInstaller (dist/)
```

Les etiquetes `v*` construeixen els executables de Windows, macOS i Linux i els pengen a la release, publiquen el
paquet a PyPI i la imatge a `ghcr.io/unaipalma/fabra-subs`.

Variables d'entorn útils: `FABRA_SUBS_LANG` (`ca`, `es` o `en`), `FABRA_SUBS_MODEL`, `FABRA_SUBS_PUNCT_MODEL` i `FABRA_SUBS_CAPS_MODEL` (carpetes locals dels models, per funcionar
sense internet), `FABRA_SUBS_NEMOTRON` (l'ONNX de Nemotron, si ja el tens), `FABRA_SUBS_CACHE` (on es desen els
models de parlants), `HF_HOME` (memòria cau de Hugging Face).

## Llicència i crèdits

El codi és **Apache-2.0**. Els models tenen llicència pròpia: si publiques subtítols fets amb aquesta eina en un
producte, cita'ls.

- **FABRA STT v1**, Unai Palma (CC BY 4.0), afinat a partir de `projecte-aina/stt_ca-es_conformer_transducer_large`
  del Projecte AINA / Barcelona Supercomputing Center (CC BY 4.0).
- Puntuació: Softcatalà, `fullstop-catalan-punctuation-prediction` (MIT), sobre RoBERTa-ca del BSC (Apache-2.0).
- Majúscules: UMUTeam (Universitat de Múrcia), `catalan_capitalization_punctuation_restoration_int8` (Apache-2.0).
  Se'n fa servir una còpia sense canvis dins del paquet ONNX de FABRA, carpeta `caps/`.
- Parlants: NVIDIA Nemotron 3 Diarization (OpenMDW-1.1); per a més de 8 veus, pyannote segmentation-3.0 (MIT) i
  NVIDIA TitaNet small (CC BY 4.0). Tots en l'exportació de sherpa-onnx.
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache-2.0), també per a la lògica de `nemotron.py`, i ffmpeg
  via imageio-ffmpeg.
