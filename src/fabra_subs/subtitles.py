"""Agrupa paraules amb temps en subtítols i els escriu en SRT, VTT, TXT o JSON."""

from __future__ import annotations

from .i18n import _

import json
from dataclasses import asdict, dataclass, field


@dataclass
class Word:
    text: str
    start: float
    end: float
    speaker: int | None = None  # només amb diarització (1, 2, 3…)


@dataclass
class Cue:
    start: float
    end: float
    words: list[Word] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def speaker(self) -> int | None:
        return self.words[0].speaker if self.words else None


@dataclass
class Layout:
    max_chars: int = 42        # caràcters per línia (norma habitual de subtitulació)
    max_lines: int = 2
    max_duration: float = 6.0  # segons per subtítol
    min_duration: float = 1.0
    max_gap: float = 0.8       # una pausa més llarga obre subtítol nou
    min_cue_gap: float = 0.05  # separació mínima entre dos subtítols


def build_cues(words: list[Word], layout: Layout | None = None) -> list[Cue]:
    layout = layout or Layout()
    words = sorted((w for w in words if w.text.strip()), key=lambda w: w.start)
    limit = layout.max_chars * layout.max_lines
    cues: list[Cue] = []
    current: Cue | None = None
    for w in words:
        if current is not None:
            new_len = len(current.text) + 1 + len(w.text)
            gap = w.start - current.end
            too_long = new_len > limit or (
                new_len > layout.max_chars
                and any(len(line) > layout.max_chars
                        for line in wrap_lines(f"{current.text} {w.text}", layout.max_chars, layout.max_lines))
            )
            too_slow = w.end - current.start > layout.max_duration
            # un punt tanca el subtítol si ja fa una estona que dura (no deixem frases soles d'una paraula)
            sentence_end = current.words[-1].text[-1:] in ".?!" and w.start - current.start >= 1.2
            new_speaker = w.speaker != current.words[-1].speaker
            if gap > layout.max_gap or too_long or too_slow or sentence_end or new_speaker:
                carry: list[Word] = []
                if (too_long or too_slow) and not sentence_end and not new_speaker and gap <= layout.max_gap:
                    carry = _carry_after_last_mark(current.words)
                if carry:
                    current.words = current.words[: len(current.words) - len(carry)]
                    current.end = current.words[-1].end
                cues.append(current)
                current = None
                if carry:
                    current = Cue(start=carry[0].start, end=carry[-1].end, words=carry)
        if current is None:
            current = Cue(start=w.start, end=w.end, words=[w])
        else:
            current.words.append(w)
            current.end = max(current.end, w.end)
    if current is not None:
        cues.append(current)
    _rebalance_orphans(cues, layout)
    _fix_timing(cues, layout)
    return cues


def _rebalance_orphans(cues: list[Cue], layout: Layout, min_chars: int = 16) -> None:
    """Evita subtítols d'una o dues paraules que només són la cua del anterior («dia.»).

    Passa paraules del final del subtítol anterior al curt mentre aquest no arribi a
    `min_chars` i l'anterior no s'aturi en un signe.
    """
    limit = layout.max_chars * layout.max_lines
    for prev, cur in zip(cues, cues[1:]):
        if cur.start - prev.end > layout.max_gap or cur.speaker != prev.speaker:
            continue
        while (len(cur.text) < min_chars and len(prev.words) > 3
               and prev.words[-1].text[-1:] not in ".,?!:;"
               and len(prev.words[-1].text) + 1 + len(cur.text) <= limit
               and cur.words[-1].end - prev.words[-1].start <= layout.max_duration):
            cur.words.insert(0, prev.words.pop())
        prev.end = prev.words[-1].end
        cur.start = cur.words[0].start


def _carry_after_last_mark(words: list[Word], min_keep: float = 0.4) -> list[Word]:
    """Si cal tallar un subtítol ple, millor tallar després de l'últim signe (. , ? ! :).

    Torna les paraules que passen al subtítol següent, o res si el signe queda massa
    a prop de l'inici (el subtítol actual quedaria massa buit).
    """
    total = len(" ".join(w.text for w in words))
    pos = 0
    best = None
    for i, w in enumerate(words[:-1]):
        pos += len(w.text) + 1
        if w.text[-1:] in ".,?!:;" and pos >= min_keep * total:
            best = i
    return words[best + 1 :] if best is not None else []


def _fix_timing(cues: list[Cue], layout: Layout) -> None:
    """Allarga els subtítols massa curts sense trepitjar el següent."""
    # cas degenerat: dos subtítols que comencen alhora (paraules amb el mateix temps)
    for prev, cue in zip(cues, cues[1:]):
        if cue.start < prev.start + 0.1:
            cue.start = prev.start + 0.1
            cue.end = max(cue.end, cue.start + 0.01)
    for i, cue in enumerate(cues):
        nxt = cues[i + 1].start if i + 1 < len(cues) else None
        want = cue.start + layout.min_duration
        if cue.end < want:
            cue.end = want if nxt is None else min(want, nxt - layout.min_cue_gap)
        if nxt is not None and cue.end > nxt - layout.min_cue_gap:
            cue.end = nxt - layout.min_cue_gap
        # mai abans de l'inici ni per sobre del següent, encara que quedi molt curt
        cue.end = max(cue.end, cue.start + 0.01)
        if nxt is not None:
            cue.end = min(cue.end, nxt)


def wrap_lines(text: str, max_chars: int = 42, max_lines: int = 2) -> list[str]:
    """Parteix el text en línies equilibrades (la 1a una mica més curta si cal)."""
    if len(text) <= max_chars or max_lines <= 1:
        return [text]
    words = text.split()
    if len(words) < 2:
        return [text]  # una sola paraula llarguíssima: no es pot partir
    best: list[str] | None = None
    best_score = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        over = max(0, len(a) - max_chars) + max(0, len(b) - max_chars)
        score = (over, abs(len(a) - len(b)))
        if best_score is None or score < best_score:
            best, best_score = [a, b], score
    assert best is not None
    if max_lines > 2 and len(best[1]) > max_chars:
        return [best[0], *wrap_lines(best[1], max_chars, max_lines - 1)]
    return best


def _ts(seconds: float, sep: str) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def speaker_label(n: int) -> str:
    return _("Parlant {n}", n=n)


def _speaker_changes(cues: list[Cue]) -> list[bool]:
    """Per a cada subtítol, si cal posar-hi l'etiqueta de parlant (quan canvia)."""
    many = len({c.speaker for c in cues if c.speaker is not None}) > 1
    prev = None
    out = []
    for c in cues:
        out.append(many and c.speaker is not None and c.speaker != prev)
        prev = c.speaker
    return out


def to_srt(cues: list[Cue], layout: Layout | None = None) -> str:
    layout = layout or Layout()
    out = []
    for (i, c), label in zip(enumerate(cues, 1), _speaker_changes(cues)):
        text = f"[P{c.speaker}] {c.text}" if label else c.text
        lines = "\n".join(wrap_lines(text, layout.max_chars, layout.max_lines))
        out.append(f"{i}\n{_ts(c.start, ',')} --> {_ts(c.end, ',')}\n{lines}\n")
    return "\n".join(out)


def to_vtt(cues: list[Cue], layout: Layout | None = None) -> str:
    layout = layout or Layout()
    out = ["WEBVTT\n"]
    many = len({c.speaker for c in cues if c.speaker is not None}) > 1
    for c in cues:
        lines = "\n".join(wrap_lines(c.text, layout.max_chars, layout.max_lines))
        if many and c.speaker is not None:  # etiqueta de veu nativa de WebVTT
            lines = f"<v {speaker_label(c.speaker)}>{lines}"
        out.append(f"{_ts(c.start, '.')} --> {_ts(c.end, '.')}\n{lines}\n")
    return "\n".join(out)


def to_txt(cues: list[Cue], paragraph_gap: float = 2.0) -> str:
    """Text corregut; una pausa llarga fa un paràgraf nou."""
    paras: list[list[str]] = []
    prev_end = None
    labels = _speaker_changes(cues)
    for c, label in zip(cues, labels):
        if prev_end is None or c.start - prev_end > paragraph_gap or label:
            paras.append([f"{speaker_label(c.speaker)}:"] if label else [])
        paras[-1].append(c.text)
        prev_end = c.end
    return "\n\n".join(" ".join(p) for p in paras) + ("\n" if paras else "")


def to_json(cues: list[Cue], model: str = "") -> str:
    data = {
        "model": model,
        "segments": [
            {
                "start": round(c.start, 3),
                "end": round(c.end, 3),
                "text": c.text,
                **({"speaker": c.speaker} if c.speaker is not None else {}),
                "words": [
                    {k: v for k, v in {**asdict(w), "start": round(w.start, 3), "end": round(w.end, 3)}.items()
                     if v is not None}
                    for w in c.words
                ],
            }
            for c in cues
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


ASS_HEADER = """[Script Info]
; Fet amb fabra-subs (model FABRA STT v1)
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, \
Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, \
MarginV, Encoding
Style: Default,Arial,72,&H0000D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,1,2,80,80,90,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".replace("\\\n", "")


def _ass_ts(seconds: float) -> str:
    cs = int(round(max(0.0, seconds) * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def to_ass(cues: list[Cue], layout: Layout | None = None) -> str:
    """Subtítols ASS amb karaoke: cada paraula s'il·lumina (groc) quan es diu.

    Aegisub, VLC, mpv, CapCut (importació) i ffmpeg (`-vf ass=fitxer.ass`) l'entenen.
    """
    layout = layout or Layout()
    lines = [ASS_HEADER]
    for c, label in zip(cues, _speaker_changes(cues)):
        parts = []
        t = c.start
        for w in c.words:
            # el temps de la paraula inclou la pausa d'abans, perquè el karaoke no s'avanci
            dur = max(1, int(round((max(w.end, t) - t) * 100)))
            text = w.text.replace("{", "(").replace("}", ")")
            parts.append(f"{{\\kf{dur}}}{text}")
            t = max(w.end, t)
        body = " ".join(parts)
        wrapped = wrap_lines(c.text, layout.max_chars, layout.max_lines)
        if label:
            body = f"[P{c.speaker}] {body}"
            wrapped = wrap_lines(f"[P{c.speaker}] {c.text}", layout.max_chars, layout.max_lines)
        if len(wrapped) == 2:  # salt de línia al mateix lloc que al SRT
            k = len(wrapped[0].split())
            toks = body.split(" ")
            body = " ".join(toks[:k]) + "\\N" + " ".join(toks[k:])
        lines.append(f"Dialogue: 0,{_ass_ts(c.start)},{_ass_ts(c.end)},Default,,0,0,0,,{body}")
    return "\n".join(lines) + "\n"


FORMATS = {
    "srt": lambda cues, layout, model: to_srt(cues, layout),
    "vtt": lambda cues, layout, model: to_vtt(cues, layout),
    "txt": lambda cues, layout, model: to_txt(cues),
    "json": lambda cues, layout, model: to_json(cues, model),
    "ass": lambda cues, layout, model: to_ass(cues, layout),
}
