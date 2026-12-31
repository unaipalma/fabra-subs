"""Números en xifres per al català (normalització inversa, ITN).

FABRA escriu els números en lletres («quatre mil vuit-cents noranta-dos»). Aquí els
passem a xifres seguint l'estil habitual de subtitulació: de l'1 al 10 en lletres i
a partir de l'11 en xifres, a més dels percentatges i decimals sempre en xifres.

- «quatre mil vuit-cents noranta-dos metres» → «4.892 metres»
- «vint-i-cinc per cent» → «25 %»
- «tres coma cinc» → «3,5»
- «vint i nou», «trenta dos» i «cent i tres», sense guionets → «29», «32» i «103»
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
MONTHS = {"abril", "agost", "octubre"}  # els que van amb apòstrof: «trenta un d'octubre»
NOT_PLURAL = {"dels", "més", "menys", "mes", "tros", "cas", "curs"}
# Darrere d'un article («una») no hi van mai: si surten després d'«un», és un número.
AFTER_NUMBER = {"a", "al", "als", "amb", "com", "del", "doncs", "el", "els", "en", "és", "ha", "han", "i", "ja", "la", "les",
                "però", "perquè", "per", "quan", "són", "també", "va", "van"}
MAX_GAP = 0.3  # segons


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


def _un_is_number(cores: list[str], marks: list[str], k: int) -> bool:
    """«trenta i un vots» és 31, però a «el 2030 un full de ruta» l'«un» és l'article: el que ve darrere és singular."""
    if marks[k] or k + 1 >= len(cores):
        return True
    a, b = cores[k + 1], cores[k + 2] if k + 2 < len(cores) else ""
    if a in SCALES or a in AFTER_NUMBER or a == "coma":
        return True
    if a == "de":
        return b not in ("cada", "sol", "nou", "les", "els")  # «trenta un de desembre», «l'article trenta un de la llei»
    if a[:2] in ("d'", "d’") and a[2:] in MONTHS:
        return True
    return a.endswith("s") and a not in NOT_PLURAL and parse_token(a) is None


def _read_pair(cores: list[str], marks: list[str], gaps: list[float], j: int, total: int) -> tuple[int, int] | None:
    """El reconeixedor sovint es deixa els guionets: «quaranta nou» → 49, «vint i nou» → 29, «nou cents» → 900.

    Torna (valor, paraules llegides) o None si són dos números («dos mil vint i dos mil vint-i-u»).
    """
    if marks[j] or j + 1 >= len(cores):
        return None
    a, b = cores[j], cores[j + 1]
    if a in UNITS and 2 <= UNITS[a] <= 9 and b in ("cents", "centes"):
        return UNITS[a] * 100, 2
    if a not in TENS:
        return None
    linked = b == "i" and not marks[j + 1] and j + 2 < len(cores)
    k = j + 2 if linked else j + 1
    unit = cores[k]
    if unit not in UNITS or not 1 <= UNITS[unit] <= 9:
        return None
    after = cores[k + 1] if k + 1 < len(cores) and not marks[k] else ""
    if after in ("cents", "centes") or (linked and total % 1_000_000 and after in SCALES):
        return None  # «vint i dos cents», «dos mil vint i dos mil vint-i-u»
    if unit in ("un", "una"):
        if a == "vint" and linked:
            if parse_token(after) is not None:
                return None  # «entre un vint i un trenta per cent»
        elif not _un_is_number(cores, marks, k):
            return None
    if a == "vint" and not linked and (gaps[j] > MAX_GAP or after in SCALES):
        return None  # «vint, dos» amb una pausa, o «la llei vint dos mil catorze»
    return TENS[a] + UNITS[unit], k - j + 1


def _format(v: int) -> str:
    """Punt de milers, excepte en números que semblen anys (1000–2100: «l'any 2026»)."""
    if v < 1000 or 1000 <= v <= 2100:
        return str(v)
    return f"{v:,}".replace(",", ".")


def _read_number(cores: list[str], marks: list[str], gaps: list[float], i: int) -> tuple[int, int] | None:
    """Llegeix un número a partir de cores[i]. Torna (valor, paraules llegides) o None.

    Un signe de puntuació acaba el número: «cent, vint» en són dos.
    """
    total, current = 0, 0
    last = None  # 'hundreds', 'small' o 'scale'
    j = after_scale = i
    while j < len(cores) and not (j > i and marks[j - 1]):
        c = cores[j]
        if c in SCALES:
            if last is None and c != "mil":
                break
            scale = SCALES[c]
            if scale > 1000 and (total or current == 0):
                break  # «tres mil nou-cents milions» → «3.900 milions»
            if scale == 1000 and total % 1_000_000:
                # Dos números sense coma al mig. Si no són anys («mil nou-cents noranta-cinc mil
                # nou-cents noranta-sis»), el tros que va davant del «mil» ja és del segon:
                # «vuitanta-cinc mil noranta mil» → «85.000 90.000».
                if last != "scale" and not (total == 1000 and current >= 100):
                    current, j = 0, after_scale
                break
            total += max(current, 1) * scale
            current = 0
            last = "scale"
            j = after_scale = j + 1
            continue
        if c == "i" and _is_cent_i(cores, marks, gaps, i, j):
            j += 1  # «l'article cent i tres»
            c = cores[j]
        pair = _read_pair(cores, marks, gaps, j, total)
        v, n = pair or (parse_token(c), 1)
        if v is None:
            break
        if last == "small" or (last == "hundreds" and v >= 100):
            break  # «vint dos» o «cent dos-cents»: són números diferents
        current += v
        last = _kind(v)
        j += n
    if j == i:
        return None
    return total + current, j - i


def _is_cent_i(cores: list[str], marks: list[str], gaps: list[float], i: int, j: int) -> bool:
    """«cent i tres» → 103, però no «per cent i tres», «cent i dos-cents» ni «cent i cinquanta mil»."""
    if j == i or cores[j - 1] != "cent" or marks[j] or j + 1 >= len(cores):
        return False
    if (j >= 2 and cores[j - 2] in ("per", "entre")) or cores[j + 1] in ("un", "una"):
        return False
    pair = _read_pair(cores, marks, gaps, j + 1, 0)
    v, n = pair or (parse_token(cores[j + 1]), 1)
    end = j + 1 + n
    after = cores[end] if end < len(cores) and not marks[end - 1] else ""
    return v is not None and 1 <= v < 100 and after not in SCALES and after not in ("cents", "centes")


def _read_decimals(cores: list[str], marks: list[str], gaps: list[float], j: int) -> tuple[int, int] | None:
    """Els decimals són un número petit: a «tres coma cinc milions», el «milions» no hi va."""
    end = j
    while end < len(cores) and cores[end] not in SCALES:
        end += 1
    return _read_number(cores[:end], marks[:end], gaps[:end], j)


def numbers_to_digits(words: list[Word], min_value: int = 11) -> list[Word]:
    """Passa a xifres els números de `min_value` en amunt (i tots els percentatges i decimals)."""
    out: list[Word] = []
    i = 0
    split = [_split(w.text) for w in words]
    cores = [s[2] for s in split]
    marks = [s[1] for s in split]
    gaps = [b.start - a.end for a, b in zip(words, words[1:])] + [0.0]
    while i < len(words):
        read = _read_number(cores, marks, gaps, i)
        if read is None:
            out.append(words[i])
            i += 1
            continue
        value, n = read
        end = i + n
        text = _format(value)
        mark = split[end - 1][1]
        force = False
        # decimals: «tres coma cinc»
        # (el model de puntuació de vegades hi posa una coma: «quatre, coma u»)
        if mark in ("", ",") and end + 1 < len(words) and cores[end] == "coma" and not split[end][1]:
            dec = _read_decimals(cores, marks, gaps, end + 1)
            if dec is not None:
                text = f"{text},{dec[0]}"
                end += 1 + dec[1]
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
