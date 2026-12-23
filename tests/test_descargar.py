"""C14: una descarga a medias o distinta no queda como dato bueno."""
import hashlib
import pytest
from minero.data import descargar


def test_descarga_cortada_no_queda(tmp_path, monkeypatch):
    bueno = b"datos completos"
    esperado = hashlib.sha256(bueno).hexdigest()
    def baja(url, p):
        p.write_bytes(b"datos a me")          # cortada
    monkeypatch.setattr(descargar.urllib.request, "urlretrieve", baja)
    destino = tmp_path / "x.csv"
    with pytest.raises(RuntimeError):
        descargar.bajar_verificado("u", destino, esperado)
    assert not destino.exists() and not (tmp_path / "x.csv.part").exists()
    monkeypatch.setattr(descargar.urllib.request, "urlretrieve", lambda url, p: p.write_bytes(bueno))
    assert descargar.bajar_verificado("u", destino, esperado) is True
    assert descargar.bajar_verificado("u", destino, esperado) is False   # ya está y coincide: no baja otra vez
