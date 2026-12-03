"""Comprobación de las reglas del juego sobre un build (se aplica a todo set generado)."""
from __future__ import annotations

from collections import Counter

from fragua.datos.catalogo import Catalogo
from fragua.motor.modelo import Build, Peticion
from fragua.reglas import constantes as C

HUECOS_VALIDOS = {h for h, _, _ in C.HUECOS}


def validar(build: Build, pet: Peticion, cat: Catalogo, evaluacion: dict | None = None) -> list[str]:
    errores: list[str] = []
    objs = {}
    for hueco, oid in build.objetos.items():
        if hueco not in HUECOS_VALIDOS:
            errores.append(f"Hueco desconocido: {hueco}")
            continue
        o = cat.objetos.get(oid)
        if o is None:
            errores.append(f"Objeto {oid} no existe")
            continue
        grupo = "anillo" if hueco.startswith("anillo") else hueco
        if o["grupo"] != grupo:
            errores.append(f"{o['nombre']} ({o['grupo']}) no puede ir en {hueco}")
        if o["nivel"] > pet.nivel:
            errores.append(f"{o['nombre']} es de nivel {o['nivel']} > {pet.nivel}")
        objs[hueco] = o

    if sum(1 for o in objs.values() if o["reliquia"]) > 1:
        errores.append("Más de una reliquia equipada")
    if sum(1 for o in objs.values() if o["epico"]) > 1:
        errores.append("Más de un épico equipado")
    a1, a2 = objs.get("anillo1"), objs.get("anillo2")
    if a1 and a2 and (a1["id"] == a2["id"] or a1["nombre_fr"] == a2["nombre_fr"]):
        errores.append(f"Dos anillos iguales: {a1['nombre']}")
    arma = objs.get("arma")
    if arma and arma["dos_manos"] and "segunda_mano" in objs:
        errores.append("Arma a dos manos con segunda mano")
    for oid in pet.excluir:
        if oid in build.objetos.values():
            errores.append(f"Objeto excluido equipado: {oid}")

    # Condiciones de equipo (p. ej. "PW máx. <= 4"), sobre la ficha fuera de combate
    if any(o.get("condiciones") or o.get("condicion_desconocida") or o.get("clases_permitidas")
           or o.get("requiere") or o.get("incompatibles") for o in objs.values()):
        from fragua.datos import condiciones as K
        from fragua.motor.evaluador import evaluar
        ficha = (evaluacion or evaluar(build, pet, cat))["ficha"]
        ids = {o["id"] for o in objs.values()}
        for o in objs.values():
            if o.get("clases_permitidas") and pet.clase not in o["clases_permitidas"]:
                errores.append(f"{o['nombre']} es exclusivo de otra clase")
            for req in o.get("requiere", []):
                if req not in ids:
                    errores.append(f"{o['nombre']} requiere llevar {cat.objetos.get(req, {}).get('nombre', req)}")
            for inc in o.get("incompatibles", []):
                if inc in ids:
                    errores.append(f"{o['nombre']} es incompatible con {cat.objetos.get(inc, {}).get('nombre', inc)}")
            for c in o.get("condiciones", []):
                v = ficha.get(c["stat"], 0)
                ok = (v <= c["valor"] + 1e-6 if c["op"] == "<=" else v >= c["valor"] - 1e-6 if c["op"] == ">=" else abs(v - c["valor"]) < 1e-6)
                if not ok:
                    errores.append(f"{o['nombre']} exige {K.texto(c)} (tienes {v:g})")
            if o.get("condicion_desconocida"):
                errores.append(f"{o['nombre']} tiene una condición de equipo que Fragua no sabe comprobar: {'; '.join(o['condiciones_texto'])}")

    # Características
    puntos = C.puntos_por_rama(pet.nivel, pet.puntos_extra)
    usados = Counter()
    for clave, pts in build.caracteristicas.items():
        if clave not in C.CARACTERISTICAS:
            errores.append(f"Característica desconocida: {clave}")
            continue
        rama, etiqueta, _, maximo, _ = C.CARACTERISTICAS[clave]
        if pts < 0:
            errores.append(f"Puntos negativos en {etiqueta}")
        if maximo is not None and pts > maximo:
            errores.append(f"{etiqueta}: {pts} > máximo {maximo}")
        usados[rama] += pts
    for rama, n in usados.items():
        if n > puntos.get(rama, 0):
            errores.append(f"Rama {rama}: {n} puntos usados de {puntos.get(rama, 0)}")

    # Runas y sublimaciones
    for hueco, runas in build.runas.items():
        o = objs.get(hueco)
        grupo = "anillo" if hueco.startswith("anillo") else hueco
        if not o:
            errores.append(f"Runas en hueco vacío: {hueco}")
            continue
        if grupo not in C.GRUPOS_CON_ENGARCES or o["engarces"] <= 0:
            errores.append(f"{o['nombre']} no admite engarces")
        if len(runas) > 4:
            errores.append(f"Más de 4 runas en {o['nombre']}")
        for s in runas:
            if s not in cat.runa_por_stat:
                errores.append(f"Runa desconocida {s}")
    for hueco, pid in build.sublimaciones.items():
        o = objs.get(hueco)
        if pid not in cat.pergaminos:
            errores.append(f"Pergamino {pid} desconocido")
            continue
        sb, nv = cat.subli_de_pergamino(pid)
        if sb.tipo != "clasica":
            errores.append(f"{sb.nombre} no es una sublimación clásica")
        if not o:
            errores.append(f"Sublimación en hueco vacío: {hueco}")
            continue
        grupo = "anillo" if hueco.startswith("anillo") else hueco
        if grupo not in C.GRUPOS_CON_ENGARCES:
            errores.append(f"{o['nombre']} no admite sublimaciones")
        if nv > pet.nivel_pergamino:
            errores.append(f"Pergamino de nivel {nv} > {pet.nivel_pergamino} permitido")
        if not pet.blancos:
            colores = Counter(cat.runa_por_stat[s].color for s in build.runas.get(hueco, []) if s in cat.runa_por_stat)
            necesita = Counter(sb.patron)
            if any(colores[c] < n for c, n in necesita.items()):
                errores.append(f"Los engarces de {o['nombre']} no cumplen el patrón de {sb.nombre}")
    for campo, tipo, flag in (("epica", "epica", "epico"), ("reliquia", "reliquia", "reliquia")):
        pid = getattr(build, campo)
        if pid:
            if pid not in cat.pergaminos:
                errores.append(f"Pergamino {pid} desconocido")
                continue
            sb, _ = cat.subli_de_pergamino(pid)
            if sb.tipo != tipo:
                errores.append(f"{sb.nombre} no es una sublimación {tipo}")
            if not any(o[flag] for o in objs.values()):
                errores.append(f"Sublimación {tipo} sin objeto {tipo} equipado")
    return errores


def minimos_incumplidos(pet: Peticion, evaluacion: dict) -> list[str]:
    f = evaluacion["firmes"]
    out = []
    for s, v in pet.minimos.items():
        if s == "res_pct":
            plana = C.res_plana_para_pct(v)
            for e, d in evaluacion["elementos"].items():
                if d["res_firme"] + 1e-6 < plana:
                    out.append(f"Resistencia {e} {d['res_pct_firme']:g} % ({d['res_firme']}) < {v:g} % ({plana})")
        elif s == "res_media":
            media = sum(e["res"] for e in evaluacion["elementos"].values()) / 4
            if media + 1e-6 < v:
                out.append(f"Resistencia media {media:.0f} < {v:g}")
        elif f.get(s, 0) + 1e-6 < v:
            out.append(f"{C.STATS.get(s, (s,))[0]} {f.get(s, 0):g} < {v:g}")
    for s, v in pet.maximos.items():
        if f.get(s, 0) - 1e-6 > v:
            out.append(f"{C.STATS.get(s, (s,))[0]} {f.get(s, 0):g} > {v:g}")
    return out
