"""A6: en Windows Python abre los archivos en cp1252 si no se le dice otra cosa. Todo archivo de texto del
minero se lee y escribe en UTF-8."""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _llamadas_sin_encoding(path):
    malos = []
    arbol = ast.parse(path.read_text(encoding="utf-8"))
    for n in ast.walk(arbol):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        nombre = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
        if nombre in ("read_text", "write_text") or (isinstance(f, ast.Name) and f.id == "open"):
            if any(k.arg == "encoding" for k in n.keywords):
                continue
            modo = [a.value for a in n.args[1:2] if isinstance(a, ast.Constant)]
            if nombre == "open" and modo and "b" in str(modo[0]):
                continue
            malos.append(f"{path.relative_to(RAIZ)}:{n.lineno}")
    return malos


def test_todo_texto_en_utf8():
    malos = []
    for p in list((RAIZ / "minero").rglob("*.py")) + list((RAIZ / "scripts").glob("*.py")):
        malos += _llamadas_sin_encoding(p)
    assert not malos, "sin encoding='utf-8': " + ", ".join(malos)


def test_minero_json_se_lee_aunque_el_sistema_sea_cp1252(monkeypatch):
    import locale
    monkeypatch.setattr(locale, "getpreferredencoding", lambda *a, **k: "cp1252")
    from minero.trabajador import cfg
    assert "busqueda" in cfg()
