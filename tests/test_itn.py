import pytest

from fabra_subs.itn import numbers_to_digits, parse_token
from fabra_subs.subtitles import Word


def conv(text, **kw):
    ws = [Word(t, i, i + 0.5) for i, t in enumerate(text.split())]
    return " ".join(w.text for w in numbers_to_digits(ws, **kw))


@pytest.mark.parametrize("tok,val", [
    ("vint-i-dos", 22), ("trenta-u", 31), ("noranta-nou", 99), ("dues-centes", 200),
    ("nou-cents", 900), ("cent", 100), ("dinou", 19), ("vint", 20),
])
def test_parse_token(tok, val):
    assert parse_token(tok) == val


@pytest.mark.parametrize("tok", ["vint-dos", "trenta-i-dos", "un-cents", "hola", "deu-cents"])
def test_parse_token_rejects(tok):
    assert parse_token(tok) is None


@pytest.mark.parametrize("src,dst", [
    ("un màxim de quatre mil vuit-cents noranta-dos metres", "un màxim de 4.892 metres"),
    ("als cent i dos-cents metres", "als 100 i 200 metres"),
    ("el vint-i-cinc per cent de la gent", "el 25 % de la gent"),
    ("tres coma cinc graus", "3,5 graus"),
    ("cent vint mil persones", "120.000 persones"),
    ("dos milions tres-cents mil euros", "2.300.000 euros"),
    ("l'any dos mil vint-i-sis", "l'any 2026"),
    ("mil nou-cents vuitanta-quatre", "1984"),
    ("cent u dàlmates", "101 dàlmates"),
])
def test_numbers(src, dst):
    assert conv(src) == dst


def test_small_numbers_stay_words():
    assert conv("tinc tres gats i un gos") == "tinc tres gats i un gos"
    assert conv("deu minuts") == "deu minuts"
    assert conv("onze minuts") == "11 minuts"


def test_small_percent_and_decimal_are_digits():
    assert conv("un dos per cent") == "un 2 %"
    assert conv("zero coma cinc") == "0,5"


def test_separate_numbers_not_merged():
    assert conv("vint dos") == "20 dos"
    assert conv("dotze tretze") == "12 13"


def test_capital_and_punctuation_kept():
    assert conv("Vint-i-cinc anys després, quinze.") == "25 anys després, 15."
    assert conv("van ser cent, vint menys") == "van ser 100, 20 menys"


def test_times_span_the_whole_number():
    ws = [Word("quatre", 1.0, 1.3), Word("mil", 1.3, 1.5), Word("cents", 1.6, 1.8)]
    out = numbers_to_digits(ws)
    assert out[0].text == "4.000" and out[0].start == 1.0 and out[0].end == 1.5
    assert out[1].text == "cents"


def test_disabled_threshold():
    assert conv("tres gats", min_value=0) == "3 gats"
