"""C7: escrituras atómicas (un corte a mitad no deja un archivo roto)."""
import pytest
from minero import archivos


def test_si_falla_queda_el_archivo_anterior(tmp_path, monkeypatch):
    p = tmp_path / "estado.json"
    archivos.texto(p, '{"ok": 1}')
    import os
    def corte(*a, **k):
        raise OSError("corte de luz")
    monkeypatch.setattr(os, "replace", corte)
    with pytest.raises(OSError):
        archivos.texto(p, '{"ok": 2, "a medias"')
    assert p.read_text(encoding="utf-8") == '{"ok": 1}'


def test_afinar_guarda_y_lee(tmp_path, monkeypatch):
    from minero import afinar
    monkeypatch.setattr(afinar, "CARPETA", tmp_path)
    afinar.guardar("x", {"estado": "afinando", "ñ": "sí"}, {"h1": (1.5, {"tf": "M5"}, {"pf": 1.2})})
    assert afinar.cargar_estado("x")["ñ"] == "sí"
    assert afinar.cargar_ensayos("x")["h1"][0] == 1.5
