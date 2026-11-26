"""Efectos de los estados (sublimaciones y efectos especiales de objetos) desde la Wakfu Wiki.

El JSON oficial de Ankama solo publica el NOMBRE de cada estado. La wiki (wakfu.wiki.gg) mantiene
un módulo Lua con la descripción de todos los estados del juego, con los valores por nivel
escritos como {{se|base=X|scale=Y}}  ->  valor(nivel) = X + Y × (nivel − 1):

    https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states?action=raw

Este módulo lo descarga (con caché en datos/wiki/), lo convierte a JSON y limpia el wikitexto.
Licencia del contenido de la wiki: CC BY-SA 4.0 (se cita la fuente en la interfaz y el README).
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from fragua import config

URL_ESTADOS = "https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states?action=raw"
CARPETA = config.DATOS / "wiki"


# ----------------------------------------------------------------------------
# Parser de tablas Lua (subconjunto: tablas, cadenas, números, booleanos, nil)
# ----------------------------------------------------------------------------
_TOKEN = re.compile(r"""
    (?P<ws>\s+|--\[\[.*?\]\]|--[^\n]*)
  | (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<lstr>\[(?P<eq>=*)\[.*?\](?P=eq)\])
  | (?P<num>-?\d+(?:\.\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<sym>[{}\[\]=,;])
""", re.S | re.X)


def _tokens(texto: str):
    pos = 0
    while pos < len(texto):
        m = _TOKEN.match(texto, pos)
        if not m:
            raise ValueError(f"Lua no reconocido en {pos}: {texto[pos:pos + 40]!r}")
        pos = m.end()
        tipo = m.lastgroup if m.lastgroup != "eq" else "lstr"
        if m.group("ws") is not None:
            continue
        if m.group("str") is not None:
            s = m.group("str")[1:-1]
            s = re.sub(r"\\(.)", lambda x: {"n": "\n", "t": "\t"}.get(x.group(1), x.group(1)), s)
            yield ("str", s)
        elif m.group("lstr") is not None:
            raw = m.group("lstr")
            n = len(m.group("eq") or "")
            yield ("str", raw[2 + n:-(2 + n)])
        elif m.group("num") is not None:
            yield ("num", float(m.group("num")))
        elif m.group("name") is not None:
            yield ("name", m.group("name"))
        else:
            yield ("sym", m.group("sym"))
        del tipo


def parse_lua(texto: str):
    toks = list(_tokens(texto))
    i = 0

    def valor():
        nonlocal i
        t, v = toks[i]
        if t == "sym" and v == "{":
            return tabla()
        i += 1
        if t in ("str",):
            return v
        if t == "num":
            return int(v) if v.is_integer() else v
        if t == "name":
            return {"true": True, "false": False, "nil": None}.get(v, v)
        raise ValueError(f"valor inesperado {t} {v}")

    def tabla():
        nonlocal i
        i += 1  # {
        lista, dic = [], {}
        while not (toks[i] == ("sym", "}")):
            t, v = toks[i]
            if t == "sym" and v == "[":
                i += 1
                clave = valor()
                i += 1  # ]
                i += 1  # =
                dic[clave] = valor()
            elif t == "name" and toks[i + 1] == ("sym", "="):
                i += 2
                dic[v] = valor()
            else:
                lista.append(valor())
            if toks[i] in (("sym", ","), ("sym", ";")):
                i += 1
        i += 1  # }
        if dic and lista:
            for n, x in enumerate(lista, 1):
                dic[n] = x
            return dic
        return dic if dic else lista

    while toks[i] != ("name", "return"):
        i += 1
    i += 1
    return valor()


# ----------------------------------------------------------------------------
# Limpieza del wikitexto
# ----------------------------------------------------------------------------
_SE = re.compile(r"\{\{\s*se\s*\|([^{}]*)\}\}", re.I)


def _args(s: str) -> dict:
    out = {}
    for parte in s.split("|"):
        if "=" in parte:
            k, v = parte.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def escala(base: float, paso: float, nivel: int) -> float:
    return base + paso * (nivel - 1)


def texto_plano(linea: str, nombres_estado: dict[int, str] | None = None, nivel: int | None = None) -> str:
    """Wikitexto -> texto legible. Con nivel, sustituye {{se}} por su valor a ese nivel;
    sin nivel, lo deja como «base (+paso/nv)»."""
    def se(m):
        a = _args(m.group(1))
        try:
            base, paso = float(a.get("base", 0)), float(a.get("scale", 0) or 0)
        except ValueError:
            return a.get("base", "?")
        if nivel is not None:
            v = escala(base, paso, nivel)
            return f"{v:g}"
        return f"{base:g}" + ((f" (+{paso:g}/nv)" if paso > 0 else f" ({paso:g}/nv)") if paso else "")
    t = linea
    for _ in range(4):
        t2 = _SE.sub(se, t)
        t2 = re.sub(r"\{\{\s*(?:he|hidden effect)\s*\|([^{}]*)\}\}",
                    lambda m: "|".join(p for p in m.group(1).split("|") if not re.match(r"\s*(hide|hidden)\s*=", p)), t2, flags=re.I)
        t2 = re.sub(r"\{\{\s*gui\s*\|\s*arrow\s*\}\}", "→", t2, flags=re.I)
        t2 = re.sub(r"\{\{\s*gui\s*\|[^{}]*\}\}", "", t2, flags=re.I)
        t2 = re.sub(r"\{\{\s*st\s*\|\s*(\d+)[^{}]*\}\}",
                    lambda m: (nombres_estado or {}).get(int(m.group(1)), f"estado {m.group(1)}"), t2, flags=re.I)
        t2 = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", t2)
        t2 = re.sub(r"\{\{([^{}|]*)\}\}", r"\1", t2)
        if t2 == t:
            break
        t = t2
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    t = t.replace("'''", "").replace("''", "")
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t).strip()


# ----------------------------------------------------------------------------
# Descarga y caché
# ----------------------------------------------------------------------------
def descargar_estados(forzar: bool = False, log=print, max_dias: int = 30) -> Path:
    CARPETA.mkdir(parents=True, exist_ok=True)
    lua = CARPETA / "states.lua"
    meta = CARPETA / "states.meta.json"
    if lua.exists() and not forzar and meta.exists():
        edad = time.time() - lua.stat().st_mtime
        if edad < max_dias * 86400:
            return lua
    log(f"Descargando efectos de estados de la wiki: {URL_ESTADOS}")
    req = urllib.request.Request(URL_ESTADOS, headers={"User-Agent": config.USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        datos = r.read()
    datos.decode("utf-8")
    lua.write_bytes(datos)
    meta.write_text(json.dumps({"fuente": URL_ESTADOS, "descargado": datetime.now(timezone.utc).isoformat(),
                                "bytes": len(datos), "licencia": "CC BY-SA 4.0 (wakfu.wiki.gg)"}, indent=2), encoding="utf-8")
    return lua


def cargar_estados(forzar: bool = False, log=print) -> dict[int, dict]:
    """Devuelve {id_estado: {nombre, efectos[], max_nivel, acumulable, tipo, descripcion}}."""
    try:
        ruta = descargar_estados(forzar, log)
    except Exception as e:  # noqa: BLE001 - sin red: se usa la caché si existe
        ruta = CARPETA / "states.lua"
        if not ruta.exists():
            log(f"Aviso: no se pudieron descargar los estados de la wiki ({e})")
            return {}
    tabla = parse_lua(ruta.read_text(encoding="utf-8"))
    out = {}
    for k, v in tabla.items():
        if not isinstance(k, int) or not isinstance(v, dict):
            continue
        efectos = v.get("effects") or []
        if isinstance(efectos, dict):
            efectos = [efectos[i] for i in sorted(x for x in efectos if isinstance(x, int))]
        out[k] = {"nombre": v.get("name") or "", "efectos": [e for e in efectos if isinstance(e, str)],
                  "max_nivel": v.get("max_level"), "acumulable": bool(v.get("cumulative")),
                  "tipo": v.get("type"), "descripcion": v.get("description")}
    return out
