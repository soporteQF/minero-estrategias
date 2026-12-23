"""A1: dos corridas que escriben estado/ a la vez no se pisan."""
import subprocess
import importlib
import pytest


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repos(tmp_path):
    remoto = tmp_path / "remoto.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", "main", str(remoto))
    a = tmp_path / "a"
    sh(tmp_path, "git", "clone", "-q", str(remoto), str(a))
    for d in (a,):
        sh(d, "git", "config", "user.email", "t@t"); sh(d, "git", "config", "user.name", "t")
    (a / "estado").mkdir()
    (a / "estado" / "registro.db").write_bytes(b"\x00base")
    (a / "codigo.py").write_text("x = 1\n")
    sh(a, "git", "add", "."); sh(a, "git", "commit", "-qm", "base"); sh(a, "git", "push", "-q", "origin", "main")
    b = tmp_path / "b"
    sh(tmp_path, "git", "clone", "-q", str(remoto), str(b))
    sh(b, "git", "config", "user.email", "t@t"); sh(b, "git", "config", "user.name", "t")
    return remoto, a, b


def cand(raiz, monkeypatch):
    import candado
    importlib.reload(candado)
    monkeypatch.setattr(candado, "RAIZ", raiz)
    return candado


def test_conflicto_en_binario_no_pisa(repos, monkeypatch):
    remoto, a, b = repos
    # B sube su versión de registro.db primero
    (b / "estado" / "registro.db").write_bytes(b"\x00version-B")
    sh(b, "git", "commit", "-qam", "B"); sh(b, "git", "push", "-q", "origin", "main")
    # A también cambió registro.db: guardar debe negarse a subir
    (a / "estado" / "registro.db").write_bytes(b"\x00version-A")
    c = cand(a, monkeypatch)
    assert c.guardar("A", "estado de A") == 3
    verif = remoto.parent / "v"
    sh(remoto.parent, "git", "clone", "-q", str(remoto), str(verif))
    assert (verif / "estado" / "registro.db").read_bytes() == b"\x00version-B"


def test_sin_conflicto_sube_sobre_codigo_nuevo(repos, monkeypatch):
    remoto, a, b = repos
    (b / "codigo.py").write_text("x = 2\n")
    sh(b, "git", "commit", "-qam", "código"); sh(b, "git", "push", "-q", "origin", "main")
    (a / "estado" / "registro.db").write_bytes(b"\x00version-A")
    c = cand(a, monkeypatch)
    assert c.guardar("A", "estado de A") == 0
    verif = remoto.parent / "v"
    sh(remoto.parent, "git", "clone", "-q", str(remoto), str(verif))
    assert (verif / "estado" / "registro.db").read_bytes() == b"\x00version-A"
    assert (verif / "codigo.py").read_text() == "x = 2\n"


def test_candado_ocupado_y_liberado(repos, monkeypatch):
    remoto, a, b = repos
    ca = cand(a, monkeypatch)
    assert ca.tomar("A") == 0
    cb = cand(b, monkeypatch)
    assert cb.tomar("B", esperar_min=0) == 2          # lo tiene A
    ca = cand(a, monkeypatch)
    (a / "estado" / "registro.db").write_bytes(b"\x00A")
    assert ca.guardar("A", "estado de A") == 0         # guarda y suelta en el mismo commit
    assert not (a / "estado" / "LOCK").exists()
    cb = cand(b, monkeypatch)
    assert cb.tomar("B") == 0
    assert cb.soltar("B") == 0
    assert not (b / "estado" / "LOCK").exists()


def test_candado_vencido_se_puede_tomar(repos, monkeypatch):
    remoto, a, b = repos
    ca = cand(a, monkeypatch)
    assert ca.tomar("A", vence_min=0) == 0
    cb = cand(b, monkeypatch)
    assert cb.tomar("B") == 0
    assert '"B"' in (b / "estado" / "LOCK").read_text()


def test_soltar_no_toca_candado_ajeno(repos, monkeypatch):
    remoto, a, b = repos
    ca = cand(a, monkeypatch)
    assert ca.tomar("A") == 0
    cb = cand(b, monkeypatch)
    assert cb.soltar("B") == 0
    assert (b / "estado" / "LOCK").exists()


def test_conflicto_deja_rama_aparte_y_suelta(repos, monkeypatch):
    remoto, a, b = repos
    ca = cand(a, monkeypatch)
    assert ca.tomar("A") == 0
    # alguien se saltó el candado y subió registro.db
    sh(b, "git", "pull", "-q", "--rebase", "origin", "main")
    (b / "estado" / "registro.db").write_bytes(b"\x00intruso")
    sh(b, "git", "commit", "-qam", "intruso"); sh(b, "git", "push", "-q", "origin", "main")
    (a / "estado" / "registro.db").write_bytes(b"\x00A")
    ca = cand(a, monkeypatch)
    assert ca.guardar("A", "estado de A") == 3
    ramas = sh(a, "git", "ls-remote", "--heads", "origin")
    assert "estado-sin-subir/A-" in ramas
    verif = remoto.parent / "v"
    sh(remoto.parent, "git", "clone", "-q", str(remoto), str(verif))
    assert (verif / "estado" / "registro.db").read_bytes() == b"\x00intruso"
    assert not (verif / "estado" / "LOCK").exists()
