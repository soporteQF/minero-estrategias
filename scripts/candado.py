"""Candado de escritor único para el estado del repo (estado/registro.db y demás archivos de estado/).

GitHub Actions, tu PC y cualquier sesión que corra el trabajador escriben los mismos archivos binarios.
Git no sabe unir dos versiones de registro.db: si dos corridas suben a la vez, una pisaría a la otra.
Este script evita eso con dos reglas:

  1. Antes de correr, cada corrida toma el candado: un archivo estado/LOCK con su dueño y la hora,
     subido a main. Si otro lo tiene (y no venció), espera o se va sin correr.
  2. Al terminar, guarda el estado y suelta el candado en el mismo commit. Si al traer main aparece un
     conflicto en estado/, NO sube nada: aborta el rebase y termina con error, para que no se pierda
     el trabajo de la otra corrida. Nunca usa "-X theirs".

Uso (desde la raíz del repo o cualquier carpeta):
  python scripts/candado.py tomar   --dueno "actions 123" [--esperar 40] [--vence 180]
  python scripts/candado.py guardar --dueno "actions 123" --mensaje "Trabajador: ciclo del 2026-12-23"
  python scripts/candado.py soltar  --dueno "actions 123"
  python scripts/candado.py ver

Códigos de salida: 0 bien; 2 el candado lo tiene otro; 3 conflicto al guardar (no se subió nada);
1 cualquier otro error.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(os.environ.get("MINERO_RAIZ") or Path(__file__).resolve().parent.parent)
LOCK = "estado/LOCK"
RAMA = os.environ.get("MINERO_RAMA", "main")
REMOTO = os.environ.get("MINERO_REMOTO", "origin")


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} falló: {(r.stderr or r.stdout).strip()}")
    return r


def ahora():
    return dt.datetime.now(dt.timezone.utc)


def leer():
    p = RAIZ / LOCK
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"dueno": "desconocido", "desde": "2000-01-01T00:00:00Z", "vence_min": 0}


def vencido(lk):
    try:
        t = dt.datetime.strptime(lk["desde"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except Exception:
        return True
    return ahora() > t + dt.timedelta(minutes=float(lk.get("vence_min", 180)))


def traer():
    """Pone la rama local al día con el remoto. Solo admite avanzar sin conflictos."""
    git("fetch", REMOTO, RAMA)
    r = git("rebase", "--autostash", f"{REMOTO}/{RAMA}", check=False)
    if r.returncode != 0:
        git("rebase", "--abort", check=False)
        raise RuntimeError("la rama local no se puede poner al día con main sin conflictos: " + (r.stderr or r.stdout).strip())


def subir():
    return git("push", REMOTO, f"HEAD:{RAMA}", check=False).returncode == 0


def deshacer_ultimo_commit_del_candado():
    git("reset", "--soft", "HEAD~1")
    git("reset", "-q", "--", LOCK, check=False)
    p = RAIZ / LOCK
    if p.exists():
        p.unlink()
    git("checkout", "--", LOCK, check=False)   # si existía en main, vuelve la versión de main


def tomar(dueno, esperar_min=0.0, vence_min=180.0, pausa=30.0):
    limite = time.time() + 60 * esperar_min
    while True:
        traer()
        lk = leer()
        if lk and lk.get("dueno") != dueno and not vencido(lk):
            if time.time() >= limite:
                print(f"candado: lo tiene {lk.get('dueno')} desde {lk.get('desde')}; no se corre", flush=True)
                return 2
            print(f"candado: lo tiene {lk.get('dueno')} desde {lk.get('desde')}; espero {pausa:.0f} s", flush=True)
            time.sleep(pausa)
            continue
        if lk and lk.get("dueno") != dueno:
            print(f"candado: el de {lk.get('dueno')} venció ({lk.get('desde')}); lo tomo", flush=True)
        nuevo = dict(dueno=dueno, desde=ahora().strftime("%Y-%m-%dT%H:%M:%SZ"), vence_min=vence_min)
        (RAIZ / LOCK).parent.mkdir(parents=True, exist_ok=True)
        (RAIZ / LOCK).write_text(json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        git("add", LOCK)
        git("commit", "-q", "-m", f"Candado: lo toma {dueno}", "--", LOCK)
        if subir():
            print(f"candado: tomado por {dueno}", flush=True)
            return 0
        # otro subió algo entre medio: se deshace el commit y se vuelve a mirar
        deshacer_ultimo_commit_del_candado()
        time.sleep(3)


def guardar(dueno, mensaje, intentos=4):
    """Commit de estado/ (soltando el candado propio) y push sin pisar a nadie."""
    lk = leer()
    if lk and lk.get("dueno") == dueno:
        (RAIZ / LOCK).unlink()
    elif lk:
        print(f"candado: aviso, el candado es de {lk.get('dueno')}, no de {dueno}; no lo toco", flush=True)
    git("add", "-A", "estado")
    if git("diff", "--cached", "--quiet", check=False).returncode != 0:
        git("commit", "-q", "-m", mensaje)
    for k in range(intentos):
        git("fetch", REMOTO, RAMA)
        r = git("rebase", "--autostash", f"{REMOTO}/{RAMA}", check=False)
        if r.returncode != 0:
            choques = git("diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
            git("rebase", "--abort", check=False)
            print("candado: CONFLICTO al traer main; no se sube nada a main para no pisar el trabajo de otra corrida.", flush=True)
            print("  archivos en conflicto: " + (", ".join(choques) or "(no se pudo listar)"), flush=True)
            # lo de esta corrida no se pierde: queda en una rama aparte para revisarlo
            rama = "estado-sin-subir/" + "".join(ch if ch.isalnum() else "-" for ch in dueno) + ahora().strftime("-%Y%m%d-%H%M%S")
            if git("push", REMOTO, f"HEAD:refs/heads/{rama}", check=False).returncode == 0:
                print(f"  el estado de esta corrida quedó en la rama {rama}", flush=True)
                git("reset", "--keep", f"{REMOTO}/{RAMA}", check=False)
                soltar(dueno)
            return 3
        if git("rev-list", "--count", f"{REMOTO}/{RAMA}..HEAD").stdout.strip() == "0":
            print("candado: no había nada que subir", flush=True)
            return 0
        if subir():
            print("candado: estado guardado y candado soltado", flush=True)
            return 0
        time.sleep(5 * (k + 1))
    print("candado: no se pudo subir después de varios intentos", flush=True)
    return 1


def soltar(dueno, intentos=4):
    for k in range(intentos):
        traer()
        lk = leer()
        if not lk:
            print("candado: ya estaba libre", flush=True)
            return 0
        if lk.get("dueno") != dueno:
            print(f"candado: es de {lk.get('dueno')}, no de {dueno}; no lo toco", flush=True)
            return 0
        git("rm", "-q", "--", LOCK)
        git("commit", "-q", "-m", f"Candado: lo suelta {dueno}", "--", LOCK)
        if subir():
            print(f"candado: soltado por {dueno}", flush=True)
            return 0
        git("reset", "--soft", "HEAD~1")
        git("checkout", "HEAD", "--", LOCK, check=False)
        time.sleep(3)
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["tomar", "guardar", "soltar", "ver"])
    ap.add_argument("--dueno", default=os.environ.get("MINERO_DUENO") or f"pc {os.environ.get('COMPUTERNAME') or os.environ.get('HOSTNAME') or 'local'}")
    ap.add_argument("--esperar", type=float, default=0.0, help="minutos a esperar si otro tiene el candado")
    ap.add_argument("--vence", type=float, default=180.0, help="minutos tras los que un candado abandonado se puede tomar")
    ap.add_argument("--mensaje", default="Trabajador: estado")
    a = ap.parse_args(argv)
    try:
        if a.accion == "tomar":
            return tomar(a.dueno, a.esperar, a.vence)
        if a.accion == "guardar":
            return guardar(a.dueno, a.mensaje)
        if a.accion == "soltar":
            return soltar(a.dueno)
        lk = leer()
        print("libre" if not lk else f"{lk.get('dueno')} desde {lk.get('desde')}{' (vencido)' if vencido(lk) else ''}")
        return 0
    except Exception as e:
        print(f"candado: error: {e}", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
