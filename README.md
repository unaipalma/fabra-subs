# fabra-subs

**Subtítols en català per a qualsevol àudio o vídeo, en una sola ordre.**

```bash
fabra-subs entrevista.mp4
# → entrevista.srt
```

`fabra-subs` fa servir [FABRA STT v1](https://huggingface.co/palmaunai/fabra-stt-ca-conformer-transducer-large-v1),
un model de reconeixement de veu en català (Conformer-Transducer de ~120 M de paràmetres, afinat a partir del model
d'[AINA](https://huggingface.co/projecte-aina/stt_ca-es_conformer_transducer_large)). És prou petit per anar en CPU
i va molt ràpid en GPU. Tot funciona al teu ordinador: l'àudio no surt d'aquí.

*English: a command-line tool that turns any audio or video into Catalan subtitles (SRT, VTT, TXT, JSON) using the
FABRA STT model. Runs locally on CPU or GPU.*

## Què fa

- Llegeix qualsevol format que entengui **ffmpeg**: mp4, mkv, mov, mp3, wav, ogg, m4a, opus…
- Talla l'àudio pels **silencis** (no per la meitat de les frases), en trossos de fins a 20 s.
- Obté el **temps de cada paraula** i en fa subtítols de 2 línies de 42 caràcters com a màxim i 6 s per subtítol.
- Escriu **SRT**, **VTT**, **TXT** (text corregut amb paràgrafs) o **JSON** (amb temps per paraula).
- Se salta els trams de silenci i no sobreescriu res si no l'hi demanes.

## Instal·lació

Cal Python 3.10 o més nou i [ffmpeg](https://ffmpeg.org/download.html).

```bash
# ffmpeg
sudo apt install ffmpeg        # Debian/Ubuntu
brew install ffmpeg            # macOS

# fabra-subs
pip install git+https://github.com/unaipalma/fabra-subs
```

La primera vegada baixa el model de Hugging Face (uns 500 MB) i el desa a la memòria cau.

> Si només tens CPU i no vols baixar la versió de PyTorch amb CUDA, instal·la primer
> `pip install torch --index-url https://download.pytorch.org/whl/cpu`.

## Ús

```bash
# SRT al costat del vídeo
fabra-subs video.mp4

# Diversos formats i una carpeta de sortida
fabra-subs video.mp4 -f srt,vtt,txt -o subtitols/

# Molts fitxers d'un cop (el model es carrega una sola vegada)
fabra-subs podcast/*.mp3 -f txt

# Per pantalla
fabra-subs nota.ogg -f txt --stdout

# Forçar CPU o GPU
fabra-subs video.mp4 --device cuda
```

| Opció | Per defecte | Què fa |
|---|---|---|
| `-f, --format` | `srt` | `srt`, `vtt`, `txt`, `json`, separats per comes |
| `-o, --output-dir` | carpeta de l'entrada | on es desen els fitxers |
| `--stdout` | | escriu per pantalla (un fitxer i un format) |
| `--overwrite` | | sobreescriu fitxers que ja existeixen |
| `-m, --model` | FABRA STT v1 | fitxer `.nemo` local o repo de HF (`usuari/repo` o `usuari/repo:fitxer.nemo`) |
| `--device` | `auto` | `auto`, `cpu` o `cuda` |
| `--decoding` | `greedy` | `greedy` o `greedy_batch` (més ràpida, però vegeu les limitacions) |
| `--batch-size` | `8` | trossos per lot; abaixa'l si et quedes sense memòria |
| `--chunk` | `20` | segons màxims per tros (5–30) |
| `--max-chars` | `42` | caràcters per línia |
| `--max-lines` | `2` | línies per subtítol |
| `--max-duration` | `6` | segons màxims per subtítol |
| `-q, --quiet` | | sense missatges de progrés |

També es pot fer servir el model base d'AINA o qualsevol altre Conformer de NeMo:

```bash
fabra-subs video.mp4 -m projecte-aina/stt_ca-es_conformer_transducer_large
```

### Cremar els subtítols al vídeo

```bash
fabra-subs video.mp4
ffmpeg -i video.mp4 -vf subtitles=video.srt -c:a copy video_subtitulat.mp4
```

## Com a biblioteca

```python
from fabra_subs.asr import Transcriber
from fabra_subs.audio import load_audio, split_on_silence
from fabra_subs.subtitles import build_cues, to_srt

asr = Transcriber()                       # FABRA STT v1
audio = load_audio("video.mp4")
words, _ = asr.transcribe(audio, split_on_silence(audio))
print(to_srt(build_cues(words)))
```

## Limitacions

- El model escriu **en minúscules i sense puntuació**, igual que el model base. Els subtítols surten així.
- Els números surten en lletres ("noranta-cinc").
- Pensat per a català. El castellà no s'ha avaluat.
- No és en directe: processa fitxers.
- Si la teva versió de NeMo no dona temps per paraula, l'eina ho avisa i reparteix els temps dins de cada tros
  (aproximat). Amb `nemo_toolkit>=2.1` no passa.
- Per defecte la descodificació és `greedy`. A NeMo 3.1 la `greedy_batch` (la que porta el model de sèrie) té un
  error que amb FABRA dona molt més WER o peta. Si fas servir una altra versió de NeMo i vols anar més ràpid, prova
  `--decoding greedy_batch` i compara.
- Provat amb NeMo 2.7.3 + PyTorch 2.8, i amb NeMo 3.0 i 3.1 + PyTorch 2.15. PyTorch 2.16 trenca NeMo, per això el
  `pyproject.toml` el limita a `torch<2.16`.

## Desenvolupament

```bash
git clone https://github.com/unaipalma/fabra-subs && cd fabra-subs
pip install -e ".[test]"
pytest
```

Els tests no necessiten el model: proven el tall per silencis, l'agrupació en subtítols i els formats.

## Llicència i crèdits

El codi és **Apache-2.0**. El model FABRA STT v1 és **CC BY 4.0**: si publiques subtítols fets amb aquesta eina en
un producte, cita'l a ell i al model base:

- FABRA STT v1, Unai Palma: <https://huggingface.co/palmaunai/fabra-stt-ca-conformer-transducer-large-v1>
- Projecte AINA / Barcelona Supercomputing Center: `projecte-aina/stt_ca-es_conformer_transducer_large` (CC BY 4.0)
