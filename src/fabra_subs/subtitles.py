"""Agrupa paraules amb temps en subtítols i els escriu en SRT, VTT, TXT o JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field


@dataclass
class Word:
    text: str
    start: float
    end: float


@dataclass
class Cue:
    start: float
    end: float
    words: list[Word] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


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
            if gap > layout.max_gap or too_long or too_slow or sentence_end:
                carry: list[Word] = []
                if (too_long or too_slow) and not sentence_end and gap <= layout.max_gap:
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
        if cur.start - prev.end > layout.max_gap:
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


def to_srt(cues: list[Cue], layout: Layout | None = None) -> str:
    layout = layout or Layout()
    out = []
    for i, c in enumerate(cues, 1):
        lines = "\n".join(wrap_lines(c.text, layout.max_chars, layout.max_lines))
        out.append(f"{i}\n{_ts(c.start, ',')} --> {_ts(c.end, ',')}\n{lines}\n")
    return "\n".join(out)


def to_vtt(cues: list[Cue], layout: Layout | None = None) -> str:
    layout = layout or Layout()
    out = ["WEBVTT\n"]
    for c in cues:
        lines = "\n".join(wrap_lines(c.text, layout.max_chars, layout.max_lines))
        out.append(f"{_ts(c.start, '.')} --> {_ts(c.end, '.')}\n{lines}\n")
    return "\n".join(out)


def to_txt(cues: list[Cue], paragraph_gap: float = 2.0) -> str:
    """Text corregut; una pausa llarga fa un paràgraf nou."""
    paras: list[list[str]] = []
    prev_end = None
    for c in cues:
        if prev_end is None or c.start - prev_end > paragraph_gap:
            paras.append([])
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
                "words": [
                    {**asdict(w), "start": round(w.start, 3), "end": round(w.end, 3)} for w in c.words
                ],
            }
            for c in cues
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


FORMATS = {
    "srt": lambda cues, layout, model: to_srt(cues, layout),
    "vtt": lambda cues, layout, model: to_vtt(cues, layout),
    "txt": lambda cues, layout, model: to_txt(cues),
    "json": lambda cues, layout, model: to_json(cues, model),
}
