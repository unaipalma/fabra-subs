"""Els tests esperen els textos en català, sigui quina sigui la llengua de la màquina."""

import pytest

from fabra_subs import i18n


@pytest.fixture(autouse=True)
def _catala(monkeypatch, tmp_path):
    monkeypatch.setenv("FABRA_SUBS_LANG", "ca")
    monkeypatch.setattr(i18n, "config_file", lambda: tmp_path / "config" / "config.json")
    monkeypatch.setattr(i18n, "_current", None)
    yield
