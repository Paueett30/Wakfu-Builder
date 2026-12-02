"""Descarga reproducible de los datos oficiales de Wakfu.

Uso:
    python -m fragua.datos.descargar            # descarga la versión actual si no está en caché y regenera el catálogo
    python -m fragua.datos.descargar --forzar   # vuelve a descargar aunque esté en caché
    python -m fragua.datos.descargar --version 1.94.3.64
    python -m fragua.datos.descargar --limpiar  # borra versiones antiguas de la caché

Cada versión se guarda en datos/cdn/<versión>/ con un manifest.json (tamaño, sha256, fecha).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from fragua import config


def _get(url: str, intentos: int = 4, timeout: int = 120) -> bytes:
    ultimo: Exception | None = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if r.status != 200:
                    raise RuntimeError(f"HTTP {r.status} en {url}")
                return r.read()
        except Exception as e:  # noqa: BLE001 - reintentos de red
            ultimo = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"No se pudo descargar {url}: {ultimo}")


def version_remota() -> str:
    datos = json.loads(_get(config.CDN_CONFIG, timeout=30))
    v = datos.get("version")
    if not v:
        raise RuntimeError(f"config.json sin campo 'version': {datos}")
    return v


def version_local() -> str | None:
    f = config.DATOS / "version_actual.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8")).get("version")
    return None


def carpeta_version(version: str) -> Path:
    return config.CDN_CACHE / version


def esta_completa(version: str) -> bool:
    man = carpeta_version(version) / "manifest.json"
    if not man.exists():
        return False
    m = json.loads(man.read_text(encoding="utf-8"))
    for tipo in config.TIPOS_NECESARIOS:
        f = carpeta_version(version) / f"{tipo}.json"
        info = m.get("archivos", {}).get(tipo)
        if not info or not f.exists() or f.stat().st_size != info["bytes"]:
            return False
    return True


def descargar(version: str | None = None, forzar: bool = False, log=print) -> str:
    version = version or version_remota()
    destino = carpeta_version(version)
    if esta_completa(version) and not forzar:
        log(f"Versión {version} ya en caché ({destino}).")
    else:
        destino.mkdir(parents=True, exist_ok=True)
        manifest = {"version": version, "descargado": datetime.now(timezone.utc).isoformat(),
                    "fuente": f"{config.CDN_BASE}/{version}/", "archivos": {}}
        for tipo in config.TIPOS_NECESARIOS:
            url = f"{config.CDN_BASE}/{version}/{tipo}.json"
            log(f"Descargando {url} …")
            contenido = _get(url)
            json.loads(contenido)  # valida que es JSON
            tmp = destino / f"{tipo}.json.part"
            tmp.write_bytes(contenido)
            tmp.replace(destino / f"{tipo}.json")
            manifest["archivos"][tipo] = {"bytes": len(contenido),
                                          "sha256": hashlib.sha256(contenido).hexdigest()}
        (destino / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    config.DATOS.mkdir(parents=True, exist_ok=True)
    (config.DATOS / "version_actual.json").write_text(
        json.dumps({"version": version, "actualizado": datetime.now(timezone.utc).isoformat()}, indent=2),
        encoding="utf-8")
    return version


def limpiar(mantener: str, log=print) -> None:
    if not config.CDN_CACHE.exists():
        return
    for d in config.CDN_CACHE.iterdir():
        if d.is_dir() and d.name != mantener:
            log(f"Borrando caché antigua {d.name}")
            shutil.rmtree(d, ignore_errors=True)
    for f in config.DATOS.glob("catalogo_*.json"):
        if f.name != f"catalogo_{mantener}.json":
            f.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    ap = argparse.ArgumentParser(description="Descarga y normaliza los datos oficiales de Wakfu.")
    ap.add_argument("--version", help="versión concreta (por defecto, la del config.json del CDN)")
    ap.add_argument("--forzar", action="store_true", help="descargar aunque esté en caché")
    ap.add_argument("--limpiar", action="store_true", help="borrar versiones antiguas")
    a = ap.parse_args(argv)
    try:
        v = descargar(a.version, a.forzar)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    from fragua.datos.parser import generar_catalogo
    ruta, avisos = generar_catalogo(v, forzar_wiki=a.forzar or a.version is None)
    print(f"Catálogo generado: {ruta}")
    from fragua.datos import condiciones
    print("Condiciones de equipo (Wakfuli)…")
    try:
        condiciones.descargar(forzar=a.forzar, log=print)
    except Exception as e:  # noqa: BLE001
        print(f"  aviso: no se pudieron descargar las condiciones de equipo: {e}")
    for a_ in avisos:
        print(f"  aviso: {a_}")
    if a.limpiar:
        limpiar(v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
