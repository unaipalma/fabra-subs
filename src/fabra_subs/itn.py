"""Números en xifres per al català (normalització inversa, ITN).

FABRA escriu els números en lletres («quatre mil vuit-cents noranta-dos»). Aquí els
passem a xifres seguint l'estil habitual de subtitulació: de l'1 al 10 en lletres i
a partir de l'11 en xifres, a més dels percentatges i decimals sempre en xifres.

- «quatre mil vuit-cents noranta-dos metres» → «4.892 metres»
- «vint-i-cinc per cent» → «25 %»
- «tres coma cinc» → «3,5»
- «cent vint mil» → «120.000» (punt de milers, però no en anys: «l'any 2026»)

Treballa amb paraules amb temps: un número de diverses paraules en fa una de sola,
que va de l'inici de la primera al final de l'última. Respecta la majúscula inicial
i el signe de puntuació que porti l'última paraula.
"""

from __future__ import annotations


from .subtitles import Word

UNITS = {
    "zero": 0, "u": 1, "un": 1, "una": 1, "dos": 2, "dues": 2, "tres": 3, "quatre": 4, "cinc": 5,
    "sis": 6, "set": 7, "vuit": 8, "nou": 9, "deu": 10, "onze": 11, "dotze": 12, "tretze": 13,
    "catorze": 14, "quinze": 15, "setze": 16, "disset": 17, "divuit": 18, "dinou": 19,
}
TENS = {"vint": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "seixanta": 60,
        "setanta": 70, "vuitanta": 80, "noranta": 90}
HUNDREDS = {"cent": 100, "cents": 100, "centes": 100}
SCALES = {"mil": 1000, "milió": 1_000_000, "milions": 1_000_000}
MARKS = ".,?!:;"


def parse_token(tok: str) -> int | None:
    """Valor d'una paraula numèrica de 0 a 999 («vint-i-dos», «dues-centes», «cent»)."""
    tok = tok.lower()
    if tok in UNITS:
        return UNITS[tok]
    if tok in TENS:
        return TENS[tok]
    if tok == "cent":
        return 100
    parts = tok.split("-")
    if len(parts) == 2 and parts[1] in ("cents", "centes") and parts[0] in UNITS and 2 <= UNITS[parts[0]] <= 9:
        return UNITS[parts[0]] * 100  # dos-cents, dues-centes
    if len(parts) == 3 and parts[0] == "vint" and parts[1] == "i" and parts[2] in UNITS and 1 <= UNITS[parts[2]] <= 9:
        return 20 + UNITS[parts[2]]  # vint-i-dos
    if len(parts) == 2 and parts[0] in TENS and parts[0] != "vint" and parts[1] in UNITS and 1 <= UNITS[parts[1]] <= 9:
        return TENS[parts[0]] + UNITS[parts[1]]  # trenta-dos
    return None


def _kind(v: int) -> str:
    return "hundreds" if v >= 100 else "small"


def _split(text: str) -> tuple[str, str, str]:
    """«Vint-i-dos,» → ('Vint-i-dos', ',', nucli en minúscules)."""
    core = text.rstrip(MARKS)
    return core, text[len(core):], core.lower()


def _read_pair(cores: list[str], j: int) -> int | None:
    """«quaranta nou» → 49 i «nou cents» → 900: el reconeixedor de vegades es deixa el guionet."""
    if j + 1 >= len(cores):
        return None
    a, b = cores[j], cores[j + 1]
    if a in UNITS and 2 <= UNITS[a] <= 9 and b in ("cents", "centes"):
        return UNITS[a] * 100
    if a in TENS and a != "vint" and b in UNITS and 1 <= UNITS[b] <= 9:
        return TENS[a] + UNITS[b]
    return None


def _format(v: int) -> str:
    """Punt de milers, excepte en números que semblen anys (1000–2100: «l'any 2026»)."""
    if v < 1000 or 1000 <= v <= 2100:
        return str(v)
    return f"{v:,}".replace(",", ".")


def _read_number(cores: list[str], i: int) -> tuple[int, int] | None:
    """Llegeix un número a partir de cores[i]. Torna (valor, paraules llegides) o None."""
    total, current, n = 0, 0, 0
    last = None  # 'hundreds', 'small' o 'scale'
    j = i
    while j < len(cores):
        c = cores[j]
        if c in SCALES:
            if last is None and c != "mil":
                break
            scale = SCALES[c]
            if scale > 1000 and (total or current == 0):
                break  # «tres mil nou-cents milions» → «3.900 milions»
            total += max(current, 1) * scale
            current = 0
            last = "scale"
            j += 1
            continue
        pair = _read_pair(cores, j)
        v = parse_token(c) if pair is None else pair
        if v is None:
            break
        if last == "small" or (last == "hundreds" and v >= 100):
            break  # «vint dos» o «cent dos-cents»: són números diferents
        current += v
        last = _kind(v)
        j += 1 if pair is None else 2
    n = j - i
    if n == 0:
        return None
    return total + current, n


def numbers_to_digits(words: list[Word], min_value: int = 11) -> list[Word]:
    """Passa a xifres els números de `min_value` en amunt (i tots els percentatges i decimals)."""
    out: list[Word] = []
    i = 0
    split = [_split(w.text) for w in words]
    cores = [s[2] for s in split]
    while i < len(words):
        read = _read_number(cores, i)
        if read is None:
            out.append(words[i])
            i += 1
            continue
        value, n = read
        # si una paraula del mig porta signe («cent, vint»), el número acaba allà
        for k in range(i, i + n - 1):
            if split[k][1]:
                n = k - i + 1
                value = _read_number(cores[: k + 1], i)[0]
                break
        end = i + n
        text = _format(value)
        mark = split[end - 1][1]
        force = False
        # decimals: «tres coma cinc»
        # (el model de puntuació de vegades hi posa una coma: «quatre, coma u»)
        if mark in ("", ",") and end + 1 < len(words) and cores[end] == "coma" and not split[end][1]:
            dec = _read_number(cores, end + 1)
            if dec is not None and dec[1] == 1:
                text = f"{text},{dec[0]}"
                end += 2
                mark = split[end - 1][1]
                force = True
        # percentatges: «vint per cent»
        if not mark and end + 1 < len(words) and cores[end] == "per" and cores[end + 1] == "cent" \
                and not split[end][1]:
            text = f"{text} %"
            end += 2
            mark = split[end - 1][1]
            force = True
        lone_article = n == 1 and cores[i] in ("un", "una", "u")
        if (value < min_value and not force) or (lone_article and not force):
            out.extend(words[i:end])
            i = end
            continue
        out.append(Word(text + mark, words[i].start, words[end - 1].end, words[i].speaker))
        i = end
    return out
