"""Números que el reconeixedor escriu sense guionet, i milions amb centenes al davant."""
import pytest

from fabra_subs.itn import numbers_to_digits
from fabra_subs.subtitles import Word


def itn(text):
    words = [Word(w, i, i + 1, None) for i, w in enumerate(text.split())]
    return " ".join(w.text for w in numbers_to_digits(words))


@pytest.mark.parametrize("text, esperat", [
    ("quaranta nou mil llocs", "49.000 llocs"),
    ("quaranta-nou mil llocs", "49.000 llocs"),
    ("són trenta dos anys", "són 32 anys"),
    ("nou cents noranta nou euros", "999 euros"),
    ("tres mil nou-cents milions d'euros", "3.900 milions d'euros"),
    ("tres mil nou cents milions d'euros", "3.900 milions d'euros"),
    ("entre el quatre, coma u i el sis", "entre el 4,1 i el sis"),
])
def test_sense_guionet(text, esperat):
    assert itn(text) == esperat


def test_la_coma_separa_dos_numeros():
    assert "32" not in itn("de trenta, dos en van venir")
