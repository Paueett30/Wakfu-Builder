"""Condiciones de equipo de los objetos (p. ej. «PW máx. ≤ 4»).

El JSON público de Ankama NO incluye las condiciones de equipo, y la enciclopedia de wakfu.com
tampoco las muestra. Wakfuli (https://wakfuli.com) las publica extraídas del cliente del juego en
su API pública, con la expresión original del juego:

    GET https://api.wakfuli.com/api/v2/items?page=N&limit=100
      -> data[].conditions.criteria = [{"expr": 'GetCharacMax("WP") <= 4', "context": "EQUIP"}]

Este módulo descarga solo eso (id -> criterios de equipo), con pausa entre peticiones y caché en
datos/wakfuli/, y traduce las expresiones a restricciones que entiende el optimizador.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from fragua import config

URL = "https://api.wakfuli.com/api/v2/items?page={page}&limit=100"
CARPETA = config.DATOS / "wakfuli"
ARCHIVO = CARPETA / "condiciones.json"

# Característica del juego -> estadística de Fragua
CARAC = {"WP": "pw", "AP": "pa", "MP": "pm", "RANGE": "alcance", "FEROCITY": "critico", "BLOCK": "anticipacion",
         "HP": "pv", "INIT": "iniciativa", "TACKLE": "placaje", "DODGE": "esquiva", "WILLPOWER": "voluntad",
         "CRITICAL_BONUS": "dom_critico", "BACKSTAB_BONUS": "dom_espalda", "MELEE_DMG": "dom_melee",
         "RANGED_DMG": "dom_distancia", "BERSERK_DMG": "dom_berserker", "HEAL_IN_PERCENT": "dom_cura"}
_EXPR = re.compile(r'^\s*GetCharac(Max)?\(\s*"(\w+)"\s*\)\s*(<=|>=|<|>|==|=)\s*(-?\d+(?:\.\d+)?)\s*$')


PARCIAL = CARPETA / "condiciones.parcial.json"


def descargar(forzar: bool = False, pausa: float = 0.3, log=print, max_dias: int = 30) -> Path:
    """Descarga página a página (≈210 páginas de 50 objetos, ~6 s cada una en el servidor de Wakfuli).
    Guarda el progreso tras cada página en condiciones.parcial.json, así que si se corta se reanuda."""
    if ARCHIVO.exists() and not forzar and time.time() - ARCHIVO.stat().st_mtime < max_dias * 86400:
        return ARCHIVO
    CARPETA.mkdir(parents=True, exist_ok=True)
    estado = {"pagina": 1, "ultima": None, "total": 0, "condiciones": {}}
    if PARCIAL.exists() and not forzar:
        estado = json.loads(PARCIAL.read_text(encoding="utf-8"))
        log(f"  reanudando en la página {estado['pagina']}")
    while estado["ultima"] is None or estado["pagina"] <= estado["ultima"]:
        req = urllib.request.Request(URL.format(page=estado["pagina"]),
                                     headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"})
        for intento in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.loads(r.read())
                break
            except Exception as e:  # noqa: BLE001
                if intento == 3:
                    raise RuntimeError(f"Wakfuli no responde en la página {estado['pagina']}: {e}") from e
                time.sleep(3 * (intento + 1))
        estado["ultima"] = d["meta"]["lastPage"]
        for it in d["data"]:
            estado["total"] += 1
            crit = [c for c in ((it.get("conditions") or {}).get("criteria") or []) if c.get("context") == "EQUIP"]
            if crit:
                estado["condiciones"][str(it["id"])] = crit
        if estado["pagina"] % 10 == 0 or estado["pagina"] == estado["ultima"]:
            log(f"  condiciones: página {estado['pagina']}/{estado['ultima']} ({len(estado['condiciones'])} con condición)")
        estado["pagina"] += 1
        PARCIAL.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
        time.sleep(pausa)
    ARCHIVO.write_text(json.dumps({"fuente": "https://api.wakfuli.com/api/v2/items",
                                   "descargado": datetime.now(timezone.utc).isoformat(),
                                   "objetos_revisados": estado["total"], "condiciones": estado["condiciones"]},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
    PARCIAL.unlink(missing_ok=True)
    return ARCHIVO


def cargar(forzar: bool = False, log=print) -> dict[int, list[dict]]:
    try:
        ruta = descargar(forzar, log=log)
    except Exception as e:  # noqa: BLE001 - sin red: caché si existe
        ruta = ARCHIVO
        if not ruta.exists():
            log(f"Aviso: no se pudieron descargar las condiciones de equipo ({e})")
            return {}
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {int(k): v for k, v in datos["condiciones"].items()}


def traducir(expr: str) -> dict | None:
    """'GetCharacMax("WP") <= 4' -> {"stat": "pw", "op": "<=", "valor": 4, "max": True}.
    'not HasAnotherSameEquipment()' -> {"unico": True} (ya cubierto por la regla de anillos).
    None si la expresión no se entiende (se muestra pero no se aplica)."""
    e = expr.strip()
    if re.fullmatch(r"not\s+HasAnotherSameEquipment\(\)", e):
        return {"unico": True}
    m = _EXPR.match(e)
    if not m:
        return None
    stat = CARAC.get(m.group(2))
    if not stat:
        return None
    op, v = m.group(3), float(m.group(4))
    # enteros: "< 5" == "<= 4", "> -10" == ">= -9"
    if op == "<":
        op, v = "<=", v - 1
    elif op == ">":
        op, v = ">=", v + 1
    elif op in ("=", "=="):
        op = "=="
    return {"stat": stat, "op": op, "valor": v, "max": bool(m.group(1))}


# Código de clase del juego (IsBreed) -> clave de Fragua
RAZAS = {"FECA": "feca", "OSAMODAS": "osamodas", "ENUTROF": "anutrof", "SRAM": "sram", "XELOR": "xelor",
         "ECAFLIP": "zurcarak", "ENIRIPSA": "aniripsa", "IOP": "yopuka", "CRA": "ocra", "SADIDA": "sadida",
         "SACRIER": "sacrogrito", "PANDAWA": "pandawa", "ROUBLARD": "tymador", "ZOBAL": "zobal",
         "OUGINAK": "uginak", "STEAMER": "steamer", "ELIOTROPE": "selotrop", "HUPPERMAGE": "hipermago"}


def traducir_todo(expr: str) -> list[dict] | None:
    """Expresión completa (con 'and' / '&&') -> lista de condiciones atómicas, o None si alguna parte
    no se puede comprobar (barra de Wakfu/Stasis, rango de compañía, 'or', 'False'…)."""
    if re.search(r"\bor\b|\|\|", expr):
        return None
    out = []
    for parte in re.split(r"\s+and\s+|\s*&&\s*", expr.strip(), flags=re.S):
        parte = parte.strip()
        m = re.fullmatch(r'IsBreed\(\s*"(\w+)"\s*\)', parte)
        if m:
            clase = RAZAS.get(m.group(1))
            out.append({"clase": clase or m.group(1).lower()})
            continue
        m = re.fullmatch(r"(not\s+)?HasEquipmentId\(\s*(\d+)\s*\)", parte)
        if m:
            out.append({"incompatible" if m.group(1) else "requiere": int(m.group(2))})
            continue
        t = traducir(parte)
        if t is None:
            return None
        out.append(t)
    return out


def texto(c: dict) -> str:
    from fragua.reglas.constantes import CLASES, STATS
    if c.get("unico"):
        return "no se puede llevar dos veces"
    if "clase" in c:
        return f"solo {CLASES.get(c['clase'], (c['clase'],))[0]}"
    if "requiere" in c:
        return f"requiere llevar el objeto {c['requiere']}"
    if "incompatible" in c:
        return f"incompatible con el objeto {c['incompatible']}"
    nombre = {"pw": "PW máx.", "pa": "PA máx.", "pm": "PM máx."}.get(c["stat"], STATS.get(c["stat"], (c["stat"],))[0])
    simb = {"<=": "≤", ">=": "≥", "==": "="}[c["op"]]
    return f"{nombre} {simb} {c['valor']:g}"
