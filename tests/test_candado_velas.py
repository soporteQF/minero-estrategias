"""El candado de las velas, con una clave de prueba y archivos inventados."""
import secrets
import pytest
from minero.data import candado_velas as cv

CLAVE = secrets.token_urlsafe(48)


@pytest.fixture
def lugar(tmp_path, monkeypatch):
    monkeypatch.setattr(cv, "ESTADO_DIR", tmp_path / "estado"); monkeypatch.setattr(cv, "PRIVADO_DIR", tmp_path / "abierto")
    for g in cv.GRUPOS:
        (tmp_path / "mio" / g).mkdir(parents=True)
        (tmp_path / "mio" / g / f"NQ_{g}.parquet").write_bytes(b"precio inventado " + g.encode() * 500)
    return tmp_path


def _cerrado(t):
    assert cv.publicar_llave(CLAVE) and not cv.publicar_llave(CLAVE)
    assert len(cv.cerrar(t / "mio")) == 4
    return sorted((t / "estado").rglob("*" + cv.FIN))


def test_ida_y_vuelta_sin_la_reserva(lugar):
    for f in _cerrado(lugar):
        assert b"inventado" not in f.read_bytes()
    assert cv.aviso()                                                   # cerradas y sin abrir: se avisa
    assert cv.abrir(CLAVE + "\n") == ["busqueda/NQ_busqueda.parquet", "importados/NQ_importados.parquet", "examen/NQ_examen.parquet"]
    for g in cv.SE_ABREN:
        assert (lugar / "abierto" / g / f"NQ_{g}.parquet").read_bytes() == (lugar / "mio" / g / f"NQ_{g}.parquet").read_bytes()
    assert not (lugar / "abierto" / "reserva").exists() and cv.aviso() is None
    with pytest.raises(PermissionError):
        cv.abrir(CLAVE, grupos=("reserva",))


def test_sin_clave_u_otra_clave_sigue_y_avisa(lugar, monkeypatch, capsys):
    _cerrado(lugar)
    for k in ("", secrets.token_urlsafe(48), "corta"):
        monkeypatch.setenv("VELAS_CLAVE", k)
        assert cv.main(["abrir"]) == 0
        s = capsys.readouterr().out
        assert "::warning::" in s and "públicas" in s and (not k or k not in s)
        assert not (lugar / "abierto").exists() and cv.aviso()


def test_clave_debil_no_sirve(lugar):
    for k in ("", "minero2026", "a" * 64, "abcabcabc" * 8):
        with pytest.raises(cv.ClaveMala):
            cv.publicar_llave(k)


def test_archivo_tocado_no_abre(lugar):
    f = _cerrado(lugar)[0]; b = bytearray(f.read_bytes()); b[-1] ^= 1; f.write_bytes(bytes(b))
    with pytest.raises(cv.ClaveMala):
        cv.abrir(CLAVE)


def test_cambiar_la_clave_no_deja_velas_huerfanas(lugar):
    _cerrado(lugar)
    with pytest.raises(cv.ClaveMala, match="cambió"):
        cv.publicar_llave(secrets.token_urlsafe(48))


def test_quitar_solo_en_privado(lugar):
    _cerrado(lugar)
    for v in ("public", "internal", None, ""):
        with pytest.raises(PermissionError):
            cv.quitar(CLAVE, v)
    cv.quitar(CLAVE, "private")
    assert [p.parent.name for p in (lugar / "estado").rglob("*" + cv.FIN)] == ["reserva"]
    assert len(cv.abrir("")) == 3 and cv.aviso() is None               # sin candado ya no hace falta la clave


def test_ninguna_vela_abierta_pasa():
    v = ["estado/datos/NQ_extra.parquet", "estado/datos/NQ_extra_202612.parquet", "estado/velas/busqueda/NQ_limpias.parquet.cerrado", "estado/datos/DIX.csv"]
    assert cv.visibles(v) == []
    m = ["estado/datos/importados/NQ_1.parquet", "estado/NQ_M1.parquet", "estado/resultados/x/velas.csv.gz", "estado/velas/abiertas/busqueda/NQ_limpias.parquet"]
    assert cv.visibles(m) == m and cv.visibles(m, privado=True) == m[:3]
