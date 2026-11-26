"""Normaliza los JSON oficiales de Ankama al modelo propio de Fragua.

Salida: datos/catalogo_<versión>.json con objetos, runas, sublimaciones, tipos y avisos.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from fragua import config
from fragua.reglas import constantes as C

_PLURAL = re.compile(r"\{\[~1\]\?([^:}]*):([^}]*)\}")
_ROMANO = re.compile(r"\s+(I{1,3}|IV|V)$")
_NIVEL_MAX = re.compile(r"nivel de (\d+)")


def limpiar_nombre(t: str | None) -> str:
    if not t:
        return ""
    return _PLURAL.sub(lambda m: m.group(2), t).strip()


def _cargar(version: str, tipo: str):
    return json.loads((config.CDN_CACHE / version / f"{tipo}.json").read_text(encoding="utf-8"))


def _valor(params: list[float], nivel: int) -> float:
    base = params[0] if params else 0.0
    inc = params[1] if len(params) > 1 else 0.0
    return base + inc * nivel


def generar_catalogo(version: str, destino: Path | None = None, forzar_wiki: bool = False) -> tuple[Path, list[str]]:
    items = _cargar(version, "items")
    eq_types = _cargar(version, "equipmentItemTypes")
    it_types = _cargar(version, "itemTypes")
    acciones = {a["definition"]["id"]: a for a in _cargar(version, "actions")}
    estados = {s["definition"]["id"]: (s.get("title") or {}).get("es") or (s.get("title") or {}).get("fr") or ""
               for s in _cargar(version, "states")}
    avisos: list[str] = []
    acciones_desconocidas: Counter = Counter()
    sin_titulo: list[int] = []

    tipos = {}
    for t in eq_types:
        d = t["definition"]
        posiciones = d.get("equipmentPositions") or []
        grupo = C.GRUPO_POR_POSICION.get(posiciones[0]) if posiciones else None
        tipos[d["id"]] = {
            "nombre": limpiar_nombre((t.get("title") or {}).get("es")),
            "posiciones": posiciones,
            "bloquea": d.get("equipmentDisabledPositions") or [],
            "grupo": grupo,
        }

    objetos, runas, sublis = [], [], []
    for it in items:
        d = it["definition"]
        base = d["item"]
        bp = base["baseParameters"]
        tipo = bp["itemTypeId"]
        titulo = it.get("title") or {}
        nombre = titulo.get("es") or titulo.get("fr") or ""
        efectos = [e["effect"]["definition"] for e in d.get("equipEffects", [])]

        # --- Runas (Encantamiento) ---
        if "shardsParameters" in base:
            sp = base["shardsParameters"]
            stat = None
            for e in efectos:
                if e["actionId"] in C.ACCIONES:
                    stat = C.ACCIONES[e["actionId"]][0]
                    break
            runas.append({
                "id": base["id"], "nombre": nombre, "stat": stat, "color": sp.get("color"),
                "doble": sp.get("doubleBonusPosition") or [],
                "curva": [[e["params"][0], e["params"][1]] for e in efectos],
                "req": sp.get("shardLevelRequirement") or C.NIVEL_RUNA_REQ,
                "modelada": stat is not None,
            })
            continue

        # --- Sublimaciones ---
        if "sublimationParameters" in base:
            sp = base["sublimationParameters"]
            est = next((e for e in efectos if e["actionId"] == C.ACCION_ESTADO), None)
            if not est:
                avisos.append(f"Sublimación sin estado: {base['id']} {nombre}")
                continue
            desc = (it.get("description") or {}).get("es", "")
            m = _NIVEL_MAX.search(desc)
            nombre_fr = titulo.get("fr", "")
            sublis.append({
                "id": base["id"], "nombre": nombre, "nombre_fr": nombre_fr, "nombre_en": titulo.get("en", ""),
                "base": _ROMANO.sub("", nombre), "base_fr": _ROMANO.sub("", nombre_fr),
                "estado": int(est["params"][0]), "nivel": int(est["params"][2]) if len(est["params"]) > 2 else 1,
                "rareza": bp["rarity"], "patron": sp.get("slotColorPattern") or [],
                "epica": bool(sp.get("isEpic")), "reliquia": bool(sp.get("isRelic")),
                "nivel_max": int(m.group(1)) if m else None,
                "descripcion": desc,
            })
            continue

        # --- Equipamiento ---
        if tipo not in tipos:
            continue
        grupo = tipos[tipo]["grupo"]
        if grupo not in C.GRUPOS_EQUIPABLES:
            continue
        if not nombre:
            sin_titulo.append(base["id"])
            continue
        nivel = base["level"]
        nivel_escala = C.NIVEL_MASCOTA if grupo in ("mascota", "montura") else nivel
        stats: dict[str, float] = {}
        multi_dom, multi_res, est_list = [], [], []
        escala = False
        for e in efectos:
            aid, p = e["actionId"], e.get("params") or []
            if len(p) > 1 and p[1]:
                escala = True
            if aid in C.ACCIONES:
                k, signo = C.ACCIONES[aid]
                stats[k] = stats.get(k, 0) + signo * _valor(p, nivel_escala)
            elif aid in (C.ACCION_MULTI_DOMINIO, C.ACCION_MULTI_RES):
                par = [round(_valor(p, nivel_escala)), int(p[2]) if len(p) > 2 else 1]
                (multi_dom if aid == C.ACCION_MULTI_DOMINIO else multi_res).append(par)
            elif aid in (C.ACCION_CARAC_PARAM, C.ACCION_CARAC_PARAM_NEG):
                carac = int(p[4]) if len(p) > 4 else None
                k = C.CARAC_PARAM.get(carac)
                if k:
                    signo = 1 if aid == C.ACCION_CARAC_PARAM else -1
                    stats[k] = stats.get(k, 0) + signo * _valor(p, nivel_escala)
                else:
                    acciones_desconocidas[f"39/{carac}"] += 1
            elif aid == C.ACCION_ESTADO:
                est_list.append([int(p[0]), int(p[2]) if len(p) > 2 else 0])
            elif aid in C.ACCIONES_IGNORADAS:
                pass
            else:
                acciones_desconocidas[str(aid)] += 1
        stats = {k: int(v) if float(v).is_integer() else round(v, 2) for k, v in stats.items() if v}
        props = base.get("properties") or []
        rareza = bp["rarity"]
        objetos.append({
            "id": base["id"], "nombre": nombre, "nombre_fr": titulo.get("fr", ""), "nombre_en": titulo.get("en", ""),
            "nivel": nivel, "rareza": rareza, "tipo": tipo, "tipo_nombre": tipos[tipo]["nombre"],
            "grupo": grupo, "dos_manos": "SECOND_WEAPON" in tipos[tipo]["bloquea"],
            "gfx": base["graphicParameters"]["gfxId"], "set": bp.get("itemSetId", 0),
            "engarces": bp.get("maximumShardSlotNumber", 0),
            "reliquia": rareza == C.RAREZA_RELIQUIA or C.PROP_RELIQUIA in props,
            "epico": rareza == C.RAREZA_EPICA or C.PROP_EPICA in props,
            "oculto": any(p in C.PROPS_OCULTOS for p in props), "tienda": C.PROP_TIENDA in props,
            "escala": escala,
            "stats": stats, "multi_dom": multi_dom, "multi_res": multi_res, "estados": est_list,
        })

    if sin_titulo:
        avisos.append(f"{len(sin_titulo)} objetos sin título ignorados (ids {sin_titulo[0]}…{sin_titulo[-1]})")
    for k, n in acciones_desconocidas.most_common():
        desc = acciones.get(int(k), {}).get("definition", {}).get("effect", "") if k.isdigit() else ""
        avisos.append(f"Acción {k} sin modelar en {n} efectos {desc}".strip())
    incoherentes = [o["id"] for o in objetos if (o["rareza"] == 5) != o["reliquia"] or (o["rareza"] == 7) != o["epico"]]
    if incoherentes:
        avisos.append(f"{len(incoherentes)} objetos con rareza y propiedad reliquia/épica distintas (se usa cualquiera de las dos)")
    for r in runas:
        if not r["modelada"]:
            avisos.append(f"Runa '{r['nombre']}' sin acción conocida (actionId 400 'efecto vacío'): no se modela")

    # --- efectos de estados desde la Wakfu Wiki (el JSON oficial solo trae los nombres) ---
    from fragua.datos import wiki
    estados_wiki = wiki.cargar_estados(forzar=forzar_wiki, log=lambda m: None)
    usados = {s["estado"] for s in sublis} | {e for o in objetos for e, _ in o["estados"]}
    referenciados = set()
    for e in usados:
        for linea in (estados_wiki.get(e) or {}).get("efectos", []):
            referenciados |= {int(x) for x in re.findall(r"\{\{\s*st\s*\|\s*(\d+)", linea)}
    wiki_out = {str(e): estados_wiki[e] for e in (usados | referenciados) if e in estados_wiki}
    if estados_wiki:
        sin = sorted(s["estado"] for s in sublis if not (estados_wiki.get(s["estado"]) or {}).get("efectos"))
        avisos.append(f"Efectos de sublimaciones desde la wiki: {len({s['estado'] for s in sublis}) - len(set(sin))} "
                      f"de {len({s['estado'] for s in sublis})} estados (sin texto: {sorted(set(sin))})")
    else:
        avisos.append("No se pudieron leer los efectos de estados de la wiki (sin conexión y sin caché)")

    catalogo = {
        "version": version, "generado": datetime.now(timezone.utc).isoformat(),
        "fuente": f"{config.CDN_BASE}/{version}/",
        "tipos": {str(k): v for k, v in tipos.items()},
        "objetos": objetos, "runas": runas, "sublimaciones": sublis,
        "estados": {str(k): v for k, v in estados.items()},
        "estados_wiki": wiki_out,
        "fuente_estados": wiki.URL_ESTADOS,
        "avisos": avisos,
        "resumen": {"objetos": len(objetos), "runas": len(runas), "sublimaciones": len(sublis),
                    "por_grupo": Counter(o["grupo"] for o in objetos)},
    }
    destino = destino or (config.DATOS / f"catalogo_{version}.json")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(catalogo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return destino, avisos
