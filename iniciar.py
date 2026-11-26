"""Arranque de Fragua con un solo comando:  python iniciar.py

1. Crea el entorno virtual .venv e instala las dependencias (solo la primera vez).
2. Descarga los datos oficiales de Wakfu si no están (o si hay versión nueva, con --actualizar).
3. Arranca el servidor en http://127.0.0.1:8765 y abre el navegador.

Opciones:  --puerto 8765   --sin-navegador   --actualizar
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
import venv
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VENV = RAIZ / ".venv"
PY_VENV = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def en_venv() -> bool:
    return Path(sys.executable).resolve() == PY_VENV.resolve() if PY_VENV.exists() else False


def preparar_entorno() -> None:
    if not PY_VENV.exists():
        print("Creando entorno virtual en .venv …")
        venv.EnvBuilder(with_pip=True).create(VENV)
    marca = VENV / ".fragua_deps"
    req = RAIZ / "requirements.txt"
    if not marca.exists() or marca.read_text() != req.read_text():
        print("Instalando dependencias (solo la primera vez) …")
        subprocess.check_call([str(PY_VENV), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        subprocess.check_call([str(PY_VENV), "-m", "pip", "install", "-q", "-r", str(req)])
        marca.write_text(req.read_text())


def main() -> int:
    ap = argparse.ArgumentParser(description="Arranca Fragua")
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("FRAGUA_PUERTO", "8765")))
    ap.add_argument("--sin-navegador", action="store_true")
    ap.add_argument("--actualizar", action="store_true", help="comprobar y descargar datos nuevos del juego")
    a = ap.parse_args()

    if not en_venv():
        preparar_entorno()
        return subprocess.call([str(PY_VENV), str(Path(__file__).resolve()), *sys.argv[1:]])

    sys.path.insert(0, str(RAIZ))
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    from fragua import config
    from fragua.datos import descargar

    if a.actualizar or descargar.version_local() is None:
        print("Descargando datos oficiales de Wakfu …")
        if descargar.main([]) != 0:
            print("No se pudieron descargar los datos. Revisa tu conexión e inténtalo de nuevo.")
            return 1

    url = f"http://127.0.0.1:{a.puerto}/"
    if not a.sin_navegador:
        threading.Thread(target=lambda: (time.sleep(1.8), webbrowser.open(url)), daemon=True).start()
    print(f"\nFragua en marcha: {url}   (Ctrl+C para salir)\n")
    import uvicorn
    os.environ.setdefault("FRAGUA_DATOS", str(config.DATOS))
    uvicorn.run("fragua.api.servidor:app", host="127.0.0.1", port=a.puerto, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
