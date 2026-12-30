"""El catàleg de models i com es tria el motor (sense baixar res)."""

from pathlib import Path

from fabra_subs import models
from fabra_subs.punctuation import strip_punctuation
from fabra_subs.subtitles import Word

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_names_are_unique_and_fabra_is_default():
    ids = [m.id for m in models.CATALOG]
    assert len(ids) == len(set(ids))
    assert models.find(None) is models.DEFAULT and models.DEFAULT.id == "fabra"
    assert models.find("Whisper").id == "whisper"
    assert models.find(models.CATALOG[1].repo).id == models.CATALOG[1].id
    assert models.find("usuari/un-altre") is None


def test_every_model_says_its_license():
    for m in models.CATALOG:
        assert m.license in ("CC BY 4.0", "Apache-2.0"), m.id
        assert m.source.startswith("https://huggingface.co/")
    assert "llicència" in models.table() and "whisper" in models.table()


def test_kind_of_folder(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    (w / "model.bin").write_bytes(b"")
    (w / "config.json").write_text("{}")
    t = tmp_path / "t"
    t.mkdir()
    (t / "encoder.int8.onnx").write_bytes(b"")
    (t / "tokens.txt").write_text("a 0\n")
    assert models.kind_of_folder(w) == models.WHISPER
    assert models.kind_of_folder(t) == models.TRANSDUCER
    assert models.kind_of_folder(tmp_path) is None


def test_tokens_with_punctuation(tmp_path):
    plain = tmp_path / "a.txt"
    plain.write_text("<unk> 0\n▁d 1\nen 2\n<blk> 3\n", encoding="utf-8")
    punct = tmp_path / "b.txt"
    punct.write_text("<unk> 0\n▁El 1\n. 2\n, 3\nes 4\n", encoding="utf-8")
    assert not models.tokens_have_punctuation(plain)
    assert models.tokens_have_punctuation(punct)


def test_strip_punctuation_keeps_words_and_numbers():
    words = [Word(t, 0, 0) for t in ["Hola,", "8,5", "l'Anna.", "Què?", "—", "col·legi", "2026."]]
    assert [w.text for w in strip_punctuation(words)] == ["hola", "8,5", "l'anna", "què", "col·legi", "2026"]


def test_installer_license_is_in_catalan_and_keeps_the_original():
    text = (ROOT / "packaging" / "llicencia-ca.txt").read_text(encoding="utf-8-sig")
    assert text.startswith("FABRA Subtítols") and "RESUM EN CATALÀ" in text
    assert text.endswith((ROOT / "LICENSE").read_text(encoding="utf-8"))
    iss = (ROOT / "packaging" / "windows-setup.iss").read_text(encoding="utf-8-sig")
    assert "LicenseFile=llicencia-ca.txt" in iss


def test_installer_speaks_catalan_spanish_and_english():
    iss = (ROOT / "packaging" / "windows-setup.iss").read_bytes()
    assert iss.startswith(b"\xef\xbb\xbf")  # amb BOM, perquè Inno Setup llegeixi bé els accents
    iss = iss.decode("utf-8-sig")
    for lang, lic in (("ca", "llicencia-ca.txt"), ("es", "llicencia-es.txt"), ("en", "license-en.txt")):
        assert f'Name: "{lang}"' in iss and f'LicenseFile: "{lic}"' in iss
        text = (ROOT / "packaging" / lic).read_text(encoding="utf-8-sig")
        assert text.endswith((ROOT / "LICENSE").read_text(encoding="utf-8"))
        for key in ("Drecera", "Terminal", "Obre"):
            assert f"{lang}.{key}=" in iss


def test_whisper_pieces_become_whole_words():
    from fabra_subs.whisper_engine import align_words

    text = "de la medalla d'or als dos-cents de la commonwealth els diners"
    pieces = [(" de", 0, 1), (" la", 1, 2), (" medalla", 2, 3), (" d", 3, 3.2), ("'or", 3.2, 4), (" als", 4, 5),
              (" dos", 5, 5.5), ("-cents", 5.5, 6), (" de", 6, 7), (" la", 7, 8), (" commonwealthels", 8, 10),
              (" diners", 10, 11)]
    out = align_words(text, pieces)
    assert [w for w, _a, _b in out] == text.split()
    assert out[3] == ("d'or", 3, 4) and out[5] == ("dos-cents", 5, 6)
    # «commonwealthels» (8–10 s) es parteix per lletres: «commonwealth» 12 de 15 i «els» la resta
    assert out[8] == ("commonwealth", 8, 9.6) and out[9] == ("els", 9.6, 10) and out[10] == ("diners", 10, 11)
