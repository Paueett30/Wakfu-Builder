"""Explicaciones: por qué se eligió cada pieza, alternativas reales y comparador de objetos."""
from __future__ import annotations

from fragua.datos.catalogo import Catalogo
from fragua.motor.evaluador import Contexto, evaluar
from fragua.motor.modelo import Build, Peticion
from fragua.motor.optimizador import candidatos, pesos_lineales, valor_lineal, vector_objeto
from fragua.motor.validador import minimos_incumplidos, validar
from fragua.reglas import constantes as C

ETIQ_EXTRA = {"dom_multi": "dominio en varios elementos", "res_multi": "resistencia en varios elementos"}


def grupo_de(hueco: str) -> str:
    return "anillo" if hueco.startswith("anillo") else hueco


def texto_stat(s: str, v: float, o: dict | None = None) -> str:
    if s == "dom_multi" and o:
        partes = [f"{val} dominio en {n} elemento{'s' if n > 1 else ''}" for val, n in o["multi_dom"]]
        return ", ".join(partes)
    if s == "res_multi" and o:
        partes = [f"{val} resistencia en {n} elemento{'s' if n > 1 else ''}" for val, n in o["multi_res"]]
        return ", ".join(partes)
    v = int(v) if float(v).is_integer() else round(v, 1)
    cortos = {"pa": "PA", "pm": "PM", "pw": "PW", "pv": "PV", "alcance": "alcance"}
    if s in cortos:
        return f"{v} {cortos[s]}"
    etiqueta = C.STATS.get(s, (ETIQ_EXTRA.get(s, s),))[0]
    if etiqueta.startswith("%"):
        return f"{v} {etiqueta}"
    return f"{v} {etiqueta[0].lower() + etiqueta[1:]}"


def ficha_objeto(o: dict, cat: Catalogo) -> dict:
    stats = [{"stat": s, "valor": v, "texto": texto_stat(s, v)} for s, v in o["stats"].items()]
    for val, n in o["multi_dom"]:
        stats.append({"stat": "dom_multi", "valor": val, "n": n, "texto": f"{val} dominio en {n} elemento{'s' if n > 1 else ''}"})
    for val, n in o["multi_res"]:
        stats.append({"stat": "res_multi", "valor": val, "n": n, "texto": f"{val} resistencia en {n} elemento{'s' if n > 1 else ''}"})
    orden = ["pa", "pm", "pw", "alcance", "pv", "critico", "anticipacion", "dom_multi", "dom_elem"]
    stats.sort(key=lambda x: (orden.index(x["stat"]) if x["stat"] in orden else 50, -abs(x["valor"])))
    return {"id": o["id"], "nombre": o["nombre"], "nivel": o["nivel"], "rareza": o["rareza"],
            "rareza_nombre": C.RAREZAS.get(o["rareza"], "?"), "tipo": o["tipo_nombre"], "grupo": o["grupo"],
            "gfx": o["gfx"], "dos_manos": o["dos_manos"], "engarces": o["engarces"],
            "reliquia": o["reliquia"], "epico": o["epico"], "stats": stats,
            "especial": o.get("especial", []),
            "condiciones": o.get("condiciones_texto", []),
            "estados": [cat.estados.get(e, f"estado {e}") for e, _ in o["estados"]]}


def _sin(build: Build, hueco: str) -> Build:
    nb = Build.desde_dict(build.dict())
    nb.objetos.pop(hueco, None)
    nb.runas.pop(hueco, None)
    nb.sublimaciones.pop(hueco, None)
    return nb


def _con(build: Build, hueco: str, o: dict) -> Build:
    nb = Build.desde_dict(build.dict())
    nb.objetos[hueco] = o["id"]
    if o["engarces"] <= 0 or grupo_de(hueco) not in C.GRUPOS_CON_ENGARCES:
        nb.runas.pop(hueco, None)
        nb.sublimaciones.pop(hueco, None)
    return nb


def motivo_invalido(nb: Build, hueco: str, o: dict, build: Build, cat: Catalogo, errores: list[str]) -> str:
    if o["reliquia"] and any(cat.objetos[i]["reliquia"] for h, i in build.objetos.items() if h != hueco):
        otro = next(cat.objetos[i]["nombre"] for h, i in build.objetos.items() if h != hueco and cat.objetos[i]["reliquia"])
        return f"pero el hueco de reliquia ya lo usa {otro}"
    if o["epico"] and any(cat.objetos[i]["epico"] for h, i in build.objetos.items() if h != hueco):
        otro = next(cat.objetos[i]["nombre"] for h, i in build.objetos.items() if h != hueco and cat.objetos[i]["epico"])
        return f"pero el hueco de épico ya lo usa {otro}"
    if any("anillos iguales" in e for e in errores):
        return "pero ya llevas ese anillo en la otra mano"
    if any("dos manos" in e for e in errores):
        return "pero es a dos manos y llevas segunda mano"
    return "pero rompe una regla: " + "; ".join(errores[:2])


def explicar(build: Build, pet: Peticion, cat: Catalogo, ctx: Contexto, ev: dict, n_alt: int = 3) -> dict:
    p = dict(ev["_punto"])
    pesos = pesos_lineales(ctx, p)
    cand, _ = candidatos(pet, cat, ctx, "estandar", pesos, 10)
    total = ev["puntuacion"]
    firmes = ev["firmes"]
    out = {}
    for hueco, oid in build.objetos.items():
        o = cat.objetos[oid]
        grupo = grupo_de(hueco)
        ev_sin = evaluar(_sin(build, hueco), pet, cat, ctx)
        aporte = total - ev_sin["puntuacion"]
        vec = vector_objeto(o, ctx.kd)
        contrib = sorted(((s, v, pesos.get(s, 0) * v) for s, v in vec.items() if v), key=lambda t: -t[2])
        destaca = [texto_stat(s, v, o) for s, v, c in contrib[:4] if c > 0]
        notas = []
        for s in ("pa", "pm", "alcance", "pw"):
            if o["stats"].get(s, 0) > 0 and s in pet.minimos and firmes.get(s, 0) - o["stats"][s] < pet.minimos[s]:
                notas.append(f"Aporta {texto_stat(s, o['stats'][s])} para tu objetivo.")
        if o["reliquia"]:
            notas.append("Ocupa el único hueco de reliquia porque es donde más rinde.")
        if o["epico"]:
            notas.append("Ocupa el único hueco de épico porque es donde más rinde.")
        # alternativas por intercambio real
        alternativas, mejor_invalida = [], None
        lista = sorted(cand.get(grupo, []), key=lambda x: -valor_lineal(x, grupo, pet, cat, ctx, pesos))
        for alt in lista[:14]:
            if alt["id"] == oid or alt["id"] in build.objetos.values():
                continue
            nb = _con(build, hueco, alt)
            nev = evaluar(nb, pet, cat, ctx)
            errores = validar(nb, pet, cat)
            puntos_alt = round(nev["puntuacion"] - ev_sin["puntuacion"], 1)
            info = {"id": alt["id"], "nombre": alt["nombre"], "rareza": alt["rareza"], "nivel": alt["nivel"], "engarces": alt["engarces"],
                    "gfx": alt["gfx"], "rareza_nombre": C.RAREZAS.get(alt["rareza"], "?"),
                    "puntos": puntos_alt, "delta": round(nev["puntuacion"] - total, 1)}
            if errores:
                if nev["puntuacion"] > total and (mejor_invalida is None or puntos_alt > mejor_invalida["puntos"]):
                    info["motivo"] = motivo_invalido(nb, hueco, alt, build, cat, errores)
                    mejor_invalida = info
                continue
            mins = minimos_incumplidos(pet, nev)
            if mins:
                info["motivo"] = "no cumpliría: " + mins[0]
            alternativas.append(info)
        alternativas.sort(key=lambda a: (bool(a.get("motivo")), -a["puntos"]))
        alternativas = alternativas[:n_alt]
        texto = f"Destaca por {', '.join(destaca) if destaca else 'sus estadísticas'} ({round(aporte)} pts)."
        if notas:
            texto += " " + " ".join(notas)
        if mejor_invalida:
            texto += (f" {mejor_invalida['nombre']} [{mejor_invalida['rareza_nombre']}] puntúa más "
                      f"({round(mejor_invalida['puntos'])}), {mejor_invalida['motivo']}.")
        if alternativas:
            a = alternativas[0]
            texto += f" Alternativa: {a['nombre']} [{a['rareza_nombre']}, nv {a['nivel']}] con {round(a['puntos'])} pts."
        out[hueco] = {"aporte": round(aporte, 1), "destaca": destaca, "notas": notas, "texto": texto,
                      "alternativas": alternativas, "mejor_invalida": mejor_invalida}
    return out


def explicar_caracteristicas(build: Build, pet: Peticion) -> list[dict]:
    puntos = C.puntos_por_rama(pet.nivel, pet.puntos_extra)
    ramas = []
    for rama, nombre in C.RAMAS.items():
        items = []
        for clave, (r, etiqueta, efectos, maximo, texto) in C.CARACTERISTICAS.items():
            if r != rama:
                continue
            v = build.caracteristicas.get(clave, 0)
            if v > 0:
                items.append({"clave": clave, "nombre": etiqueta, "puntos": v, "maximo": maximo, "texto": texto})
        usados = sum(i["puntos"] for i in items)
        ramas.append({"rama": rama, "nombre": nombre, "disponibles": puntos.get(rama, 0), "usados": usados, "opciones": items})
    return ramas


def comparar(ids: list[int], build: Build, pet: Peticion, cat: Catalogo, ctx: Contexto, ev: dict | None) -> list[dict]:
    """Compara objetos: ficha, valor lineal y efecto exacto de ponerlos en tu build actual."""
    p = dict(ev["_punto"]) if ev else None
    pesos = pesos_lineales(ctx, p) if p else {}
    res = []
    for oid in ids:
        o = cat.objetos.get(oid)
        if not o:
            continue
        ficha = ficha_objeto(o, cat)
        ficha["valor_lineal"] = round(valor_lineal(o, o["grupo"], pet, cat, ctx, pesos), 1) if pesos else None
        if ev:
            huecos = [h for h, _, _ in C.HUECOS if grupo_de(h) == o["grupo"]]
            mejor = None
            for h in huecos:
                nb = _con(build, h, o)
                nev = evaluar(nb, pet, cat, ctx)
                errores = validar(nb, pet, cat)
                d = {"hueco": h, "delta": round(nev["puntuacion"] - ev["puntuacion"], 1), "errores": errores,
                     "minimos": minimos_incumplidos(pet, nev),
                     "reemplaza": cat.objetos[build.objetos[h]]["nombre"] if h in build.objetos else None}
                if mejor is None or d["delta"] > mejor["delta"]:
                    mejor = d
            ficha["en_tu_build"] = mejor
        res.append(ficha)
    return res
