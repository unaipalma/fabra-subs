"""Números que surten trencats: sense guionets, amb una «i» de més, dos de seguits o amb decimals i milions.

La majoria són frases que FABRA ha escrit de debò amb gravacions de plens i del Parlament.
"""
import pytest

from fabra_subs.itn import numbers_to_digits
from fabra_subs.subtitles import Word


def itn(text, pausa=0.0):
    words = [Word(w, i, i + 1 - pausa, None) for i, w in enumerate(text.split())]
    return " ".join(w.text for w in numbers_to_digits(words))


@pytest.mark.parametrize("text, esperat", [
    ("de vint nou de novembre de dos mil divuit", "de 29 de novembre de 2018"),
    ("al llarg dels seus vint i cinc anys", "al llarg dels seus 25 anys"),
    ("la Llei Vint Dos, Dinou, Noranta Vuit", "la Llei 22, 19, 98"),
    ("la carretera n cent i quaranta un de Montfullà", "la carretera n 141 de Montfullà"),
    ("l'article cent i tres del Reglament", "l'article 103 del Reglament"),
    ("els trenta i dos consells", "els 32 consells"),
    ("dos mil vint i u", "2021"),
    ("cent vint i un vots a favor", "121 vots a favor"),
    ("vint i un mil euros", "21.000 euros"),
    ("quasi vint i quatre mil persones", "quasi 24.000 persones"),
    ("dos milions vint i dos mil euros", "2.022.000 euros"),
    ("un vint i tres per cent", "un 23 %"),
    ("trenta i un vots", "31 vots"),
    ("el trenta un d'octubre", "el 31 d'octubre"),
    ("l'article trenta un de la llei", "l'article 31 de la llei"),
    ("vint i cinc coma cinc", "25,5"),
    ("tres coma vint i cinc per cent", "3,25 %"),
])
def test_un_sol_numero(text, esperat):
    assert itn(text) == esperat


@pytest.mark.parametrize("text, esperat", [
    ("dos mil vint i dos mil vint-i-u", "2020 i 2021"),
    ("dos mil vint i dos mil vint i u", "2020 i 2021"),
    ("vint i dos cents metres", "20 i 200 metres"),
    ("entre vint i trenta persones", "entre 20 i 30 persones"),
    ("cent i dos cents metres", "100 i 200 metres"),
    ("cent i cinquanta mil", "100 i 50.000"),
    ("el cent per cent i tres persones", "el 100 % i tres persones"),
    ("el tant per cent i tres persones", "el tant per 100 i tres persones"),
    ("la llei vint dos mil catorze", "la llei 20 2014"),
    ("un vint i un trenta per cent", "un 20 i un 30 %"),
    ("un cinquanta i un setanta per cent", "un 50 i un 70 %"),
    ("trenta i una finestra", "30 i una finestra"),
    ("dos mil trenta un full de ruta", "2030 un full de ruta"),
    ("vint, i cinc més", "20, i cinc més"),
    ("vint i, cinc més", "20 i, cinc més"),
])
def test_dos_numeros(text, esperat):
    assert itn(text) == esperat


def test_una_pausa_separa_vint_i_dos():
    assert itn("vint dos", pausa=0.5) == "20 dos"
    assert itn("vint i dos", pausa=0.5) == "22"


@pytest.mark.parametrize("text, esperat", [
    ("vuitanta-cinc mil noranta mil euros", "85.000 90.000 euros"),
    ("mil nou-cents noranta-cinc mil nou-cents noranta-sis", "1995 1996"),
    ("dos mil dos mil tres", "2000 2003"),
    ("setanta-vuit milions dos-cents setanta-set mil nou-cents cinc", "78.277.905"),
])
def test_dos_numeros_seguits_no_se_sumen(text, esperat):
    assert itn(text) == esperat


@pytest.mark.parametrize("text, esperat", [
    ("tres coma cinc milions d'euros", "3,5 milions d'euros"),
    ("cent seixanta-sis coma sis milions", "166,6 milions"),
    ("zero coma quatre-cents onze euros", "0,411 euros"),
    ("zero coma cinc.", "0,5."),
])
def test_decimals(text, esperat):
    assert itn(text) == esperat


@pytest.mark.parametrize("text", ["i", "coma", "vint i", "cent i", "tres coma", "i cinc", "per cent"])
def test_frases_tallades(text):
    itn(text)
