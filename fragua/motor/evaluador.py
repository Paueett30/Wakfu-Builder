"""Evaluación EXACTA de un build: totales, dominios, resistencias, sublimaciones y puntuación.

Es la referencia: el optimizador usa una versión linealizada, pero todo lo que se muestra al usuario
y todas las comparaciones salen de aquí.
"""
from __future__ import annotations

import math
from collections import defaultdict

from fragua.datos.catalogo import Catalogo, Sublimacion
from fragua.motor.modelo import Build, Peticion
from fragua.reglas import constantes as C
from fragua.reglas import perfiles as P

LN125 = math.log(1.25)
# Con combates cortos (matar desde el turno 1), los bonus que se activan "el turno siguiente" o se
# acumulan por turno apenas llegan a usarse.
FACTOR_COMBATE_CORTO = 0.2


class Contexto:
    """Parámetros derivados de la petición (pesos, usos, utilidades)."""

    def __init__(self, pet: Peticion, cat: Catalogo):
        self.pet, self.cat = pet, cat
        self.L = pet.nivel
        self.E = [e for e in C.ELEMENTOS if e in pet.elementos]
        self.k = max(1, len(self.E))
        perfil = C.PERFIL_CLASE.get(pet.clase, {}) if pet.perfil_clase else {}
        # Kits que copian el dominio más alto a cualquier elemento (Corazón de Luz del Hipermago):
        # cuenta UN elemento, así que «dominio en N elementos» vale entero (kd = 1).
        self.mono: dict = perfil.get("mono") or {}
        self.kd = 1 if self.mono else self.k
        self.fac_elem = self.mono.get("factor", 1.0)
        rol = P.ROLES.get(pet.rol, P.ROLES["dano"])
        self.wd, self.wh = rol["wd"], rol["wh"]
        self.lam = P.PRIORIDADES.get(pet.prioridad, P.PRIORIDADES["equilibrado"])["lambda"] * rol["surv"] \
            * P.MULT_SUPERVIVENCIA_MODO.get(pet.modo, 1.0) * P.MULT_SUPERVIVENCIA_ESTILO.get(pet.estilo, 1.0)
        self.u_esp = pet.uso_espalda if pet.uso_espalda is not None \
            else {**P.USO_ESPALDA, **perfil.get("uso_espalda", {})}.get(pet.modo, 0.3)
        self.u_bers = pet.uso_berserker if pet.uso_berserker is not None \
            else perfil.get("uso_berserker", {}).get(pet.rol, P.USO_BERSERKER)
        # quien juega berserker no quiere objetos que se lo dejen en negativo
        self.bers_no_neg = self.u_bers >= P.BERSERKER_JUGADO
        self.u_ind = pet.uso_indirecto if pet.uso_indirecto is not None else perfil.get("uso_indirecto", 0.0)
        self.fcrit = P.FRACCION_CRIT_RECIBIDO.get(pet.modo, 0.15)
        self.fback = P.FRACCION_ESPALDA_RECIBIDO.get(pet.modo, 0.2)
        self.util = P.utilidades(pet.rol, pet.estilo, pet.modo, bool(perfil.get("voluntad")))
        self.tope_util = P.topes_utilidad(pet.rol, pet.modo, pet.nivel)
        self.fm, self.fd = {"melee": (1.0, 0.0), "distancia": (0.0, 1.0)}.get(pet.estilo, (0.5, 0.5))
        # fracción de cada DOMINIO que cuenta (los % de daños melé/distancia siguen usando fm/fd)
        self.fm_dom, self.fd_dom = (1.0, 1.0) if perfil.get("suma_estilos") else (self.fm, self.fd)
        self.pv_base = C.pv_base(self.L)
        self.S0 = math.log(self.pv_base)
        self.puntos = C.puntos_por_rama(self.L, pet.puntos_extra)
        # Referencia de daño R: fija por petición para que la puntuación sea aditiva y comparable.
        self.em_ref_fijo: float | None = pet.em_ref
        # ¿se prueba «elemental puro» en automático? No si la clase vive de sus dominios secundarios
        self.prueba_elemental = perfil.get("elemental", True) and not self.bers_no_neg
        self.usa_pw = bool(perfil.get("usa_pw"))
        self.combate_corto = pet.combate_corto if pet.combate_corto is not None else pet.nivel >= 200

    # factor de uso de un efecto situacional
    def uptime(self, ef: dict) -> float:
        u = ef.get("uptime", 1.0)
        if u == "hp90":
            u = 1.0 if self.combate_corto else 0.6
            if self.bers_no_neg:          # con PV < 50 % no se puede tener a la vez PV >= 90 %
                u = min(u, 1.0 - self.u_bers)
        elif u == "berserker":
            u = self.u_bers
        elif isinstance(u, dict):
            u = u.get(self.pet.modo, 1.0)
        est = ef.get("estilo")
        if est:
            u *= est.get(self.pet.estilo, 1.0)
        if ef.get("turno_siguiente") and self.combate_corto:
            u *= FACTOR_COMBATE_CORTO
        if ef.get("sin_pw") and self.usa_pw:
            u = 0.0
        if ef.get("gasta_pw") and not self.usa_pw:
            u *= 0.3
        return float(u)

    def factor_elemento(self, ef: dict) -> float:
        e = ef.get("elemento")
        if not e:
            return 1.0
        return (1.0 / self.k) if e in self.E else 0.0

    def ref_util(self, s: str) -> float:
        """Las utilidades se miden por encima de tu mínimo (o de la base si no hay mínimo)."""
        return max(C.BASE.get(s, 0), self.pet.minimos.get(s, 0)) if s in P.TOPE_UTIL else 0.0

    def em_ref_min(self) -> float:
        return 3.0 * self.L + 50.0


# ----------------------------------------------------------------------------
# Efectos de sublimación
# ----------------------------------------------------------------------------
def aplicar_efecto(ef: dict, nivel: int, ctx: Contexto) -> tuple[dict[str, float], float]:
    """Devuelve (stats, uptime) de una sublimación a un nivel efectivo."""
    out: dict[str, float] = defaultdict(float)
    fe = ctx.factor_elemento(ef)
    for s, v in ef.get("por_nivel", {}).items():
        out[s] += v * nivel
    for s, v in ef.get("pct_nivel", {}).items():
        out[s] += math.floor(v / 100.0 * ctx.L * nivel)
    for s, v in ef.get("pct_fijo", {}).items():
        out[s] += math.floor(v / 100.0 * ctx.L)
    for s, v in ef.get("fijo", {}).items():
        out[s] += v
    if ef.get("elemento"):
        out["di"] = out.get("di", 0) * fe
    return dict(out), ctx.uptime(ef)


def rompe_igualdad(o: dict) -> bool:
    """¿El objeto da dominio a unos elementos y a otros no? (criterio prudente para Elementalismo)"""
    return bool(o["multi_dom"]) or any(o["stats"].get(f"dom_{e}") for e in C.ELEMENTOS)


def condicion_estatica(ef: dict, ctx: Contexto, grupos_arma: dict) -> str | None:
    """Condiciones que no dependen de estadísticas: armas, número de elementos, mínimos del usuario."""
    arma = ef.get("arma")
    if arma == "dos_manos" and not grupos_arma.get("dos_manos"):
        return "requiere arma a dos manos"
    if arma == "escudo" and grupos_arma.get("segunda_tipo") != C.TIPO_ESCUDO:
        return "requiere escudo"
    if arma == "daga" and grupos_arma.get("segunda_tipo") != C.TIPO_DAGA:
        return "requiere daga"
    if arma == "una_mano_sola" and (grupos_arma.get("dos_manos") or grupos_arma.get("segunda_tipo")):
        return "requiere arma a una mano sin segunda mano"
    if ef.get("iguales") and grupos_arma.get("dominios_desiguales"):
        return "requiere 3 dominios elementales iguales"
    el = ef.get("elementos")
    if el:
        op, n = el
        if op == "min" and ctx.k < n:
            return f"requiere {n}+ elementos"
        if op == "max" and ctx.kd > n:
            return f"solo sin penalización con {n} elemento"
    for stat, op, val in ef.get("cond", []):
        if stat == "min_alcance" and ctx.pet.minimos.get("alcance", 0) > val:
            return "incompatible con tu mínimo de alcance"
    return None


def valor_condicion(stat: str, tot: dict[str, float], propio: dict[str, float] | None = None) -> float:
    """Valor de una estadística para comprobar una condición, sin la contribución propia.
    "secundarios <= 0" se cumple solo si CADA dominio secundario (melé, distancia, berserker,
    crítico, espalda, cura) es <= 0, así que se devuelve el MÁXIMO, no la suma: un −500 de
    berserker no compensa un +500 de melé."""
    propio = propio or {}
    stat = stat.replace("_base", "")
    if stat == "secundarios":
        return max(tot.get(s, 0) - propio.get(s, 0) for s in C.SECUNDARIOS)
    return tot.get(stat, 0) - propio.get(stat, 0)


def cumple(op: str, a: float, b: float) -> bool:
    return a <= b + 1e-9 if op == "<=" else a >= b - 1e-9


# ----------------------------------------------------------------------------
# Totales
# ----------------------------------------------------------------------------
def grupo_de_hueco(hueco: str) -> str:
    return "anillo" if hueco.startswith("anillo") else hueco


def totales(build: Build, ctx: Contexto) -> dict:
    cat = ctx.cat
    firme: dict[str, float] = defaultdict(float)
    cond: dict[str, float] = defaultdict(float)      # ya multiplicado por uptime
    fuentes: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    multi_dom: list[tuple[int, int, str]] = []
    multi_res: list[tuple[int, int, str]] = []
    avisos: list[str] = []

    def suma(stat, v, fuente, firme_=True):
        if not v:
            return
        (firme if firme_ else cond)[stat] += v
        fuentes[stat][fuente] += v

    for s, v in C.BASE.items():
        suma(s, v, "base")

    for clave, pts in build.caracteristicas.items():
        if clave not in C.CARACTERISTICAS or pts <= 0:
            continue
        rama, _, efectos, _, _ = C.CARACTERISTICAS[clave]
        for s, v in efectos.items():
            suma(s, v * pts, "mayor" if rama == "mayor" else "caracteristicas")

    grupos_arma: dict = {}
    for hueco, oid in build.objetos.items():
        o = cat.objetos.get(oid)
        if not o:
            avisos.append(f"Objeto {oid} desconocido en {hueco}")
            continue
        for s, v in o["stats"].items():
            suma(s, v, "equipo")
        for s, v in o.get("stats_estado", {}).items():      # efecto especial permanente (wiki)
            suma(s, v, "equipo")
        for s, v in o.get("stats_estado_cond", {}).items():  # efecto especial situacional (× uso)
            suma(s, v, "equipo", firme_=False)
        for v, n in o["multi_dom"]:
            multi_dom.append((v, n, hueco))
        for v, n in o["multi_res"]:
            multi_res.append((v, n, hueco))
        if rompe_igualdad(o):
            grupos_arma["dominios_desiguales"] = True
        if o["grupo"] == "arma" and o["dos_manos"]:
            grupos_arma["dos_manos"] = True
        if o["grupo"] == "segunda_mano":
            grupos_arma["segunda_tipo"] = o["tipo"]

    # Runas
    for hueco, stats in build.runas.items():
        oid = build.objetos.get(hueco)
        if not oid:
            continue
        o = cat.objetos[oid]
        nr = cat.nivel_runa(o["nivel"])
        g = grupo_de_hueco(hueco)
        for s in stats[:4]:
            r = cat.runa_por_stat.get(s)
            if r:
                suma(r.stat, r.valor(nr, g), "runas")

    # Sublimaciones: niveles acumulados por estado
    niveles: dict[int, int] = defaultdict(int)
    origen: dict[int, list[str]] = defaultdict(list)
    for hueco, pid in build.sublimaciones.items():
        if pid in cat.pergaminos and build.objetos.get(hueco):
            sb, nv = cat.subli_de_pergamino(pid)
            niveles[sb.estado] += nv
            origen[sb.estado].append(hueco)
    for pid in (build.epica, build.reliquia):
        if pid and pid in cat.pergaminos:
            sb, nv = cat.subli_de_pergamino(pid)
            niveles[sb.estado] += max(1, nv)
            origen[sb.estado].append("épica" if sb.tipo == "epica" else "reliquia")

    activas = []
    for estado, nv in niveles.items():
        sb: Sublimacion = cat.sublis[estado]
        nivel_ef = min(nv, sb.nivel_max, (sb.efecto or {}).get("nivel_max", 99)) if sb.tipo == "clasica" else 1
        info = {"estado": estado, "nombre": sb.nombre, "tipo": sb.tipo, "nivel": nivel_ef,
                "nivel_acumulado": nv, "nivel_max": sb.nivel_max, "huecos": origen[estado],
                "modelada": sb.modelada, "fuente": sb.fuente, "parcial": bool((sb.efecto or {}).get("parcial")),
                "texto": (sb.efecto or {}).get("texto") or (" · ".join(sb.texto) if sb.texto else "sin descripción en la wiki"),
                "texto_wiki": sb.texto,
                "activa": False, "motivo": None, "uptime": 1.0, "stats": {},
                "permanente": (sb.efecto or {}).get("permanente", ())}
        if sb.modelada:
            motivo = condicion_estatica(sb.efecto, ctx, grupos_arma)
            if motivo:
                info["motivo"] = motivo
            else:
                st, up = aplicar_efecto(sb.efecto, nivel_ef, ctx)
                info.update(stats=st, uptime=up, activa=True)
        activas.append(info)

    def recalcula():
        f = defaultdict(float, firme)
        c = defaultdict(float, cond)
        for a in activas:
            if not a["activa"]:
                continue
            for s, v in a["stats"].items():
                if a["uptime"] >= 0.999 or s in a["permanente"]:
                    f[s] += v
                else:
                    c[s] += v * a["uptime"]
        # Desenlace convierte "al empezar el combate", ANTES de que se comprueben condiciones como
        # "secundarios <= 0" (al empezar el primer turno): por eso se aplica aquí.
        for a in activas:
            sb_ = cat.sublis[a["estado"]]
            if a["activa"] and sb_.modelada and sb_.efecto.get("convertir"):
                de, a_ = sb_.efecto["convertir"]
                v = f.get(de, 0)
                f[a_] += v
                f[de] = 0
                a["_conv"] = (de, a_, v)
        return f, c

    # condiciones sobre estadísticas (se comprueban sin la contribución propia)
    for _ in range(4):
        f, _c = recalcula()
        cambio = False
        for a in activas:
            sb = cat.sublis[a["estado"]]
            if not sb.modelada or a["motivo"]:
                continue
            for stat, op, val in sb.efecto.get("cond", []):
                if stat == "min_alcance":
                    continue
                propio = a["stats"] if a["activa"] and a["uptime"] >= 0.999 else {}
                ok = cumple(op, valor_condicion(stat, f, propio), val)
                if a["activa"] and not ok:
                    a["activa"], a["motivo"], cambio = False, f"no se cumple: {stat.replace('_base','')} {op} {val:g}", True
                    break
        if not cambio:
            break
    f, c = recalcula()

    # Desenlace: deja constancia de lo convertido (ya aplicado en recalcula)
    for a in activas:
        if a["activa"] and a.get("_conv"):
            de, a_, v = a.pop("_conv")
            a["stats"] = {a_: v, de: -v}

    for a in activas:
        if a["activa"]:
            for s, v in a["stats"].items():
                fuentes[s]["sublimaciones"] += v * (a["uptime"] if a["uptime"] < 0.999 and s not in a["permanente"] else 1)

    return {"firme": dict(f), "cond": dict(c), "fuentes": {k: dict(v) for k, v in fuentes.items()},
            "multi_dom": multi_dom, "multi_res": multi_res, "sublimaciones": activas,
            "armas": grupos_arma, "avisos": avisos}


# ----------------------------------------------------------------------------
# Reparto de elementos de los objetos con "dominio/resistencia en N elementos"
# ----------------------------------------------------------------------------
def repartir(multi: list[tuple[int, int, str]], base: dict[str, float], preferidos: list[str],
             principal: str | None = None) -> tuple[dict[str, float], dict[str, list[str]]]:
    """Reparto voraz equilibrado; con `principal`, ese elemento se elige siempre el primero."""
    actual = dict(base)
    asign: dict[str, list[str]] = {}
    for v, n, hueco in sorted(multi, key=lambda t: -t[0]):
        orden = sorted(C.ELEMENTOS, key=lambda e: (e != principal, e not in preferidos, actual[e]))
        elegidos = orden[:n]
        for e in elegidos:
            actual[e] += v
        asign.setdefault(hueco, []).extend(elegidos)
    return actual, asign


# ----------------------------------------------------------------------------
# Puntuación
# ----------------------------------------------------------------------------
def em(M: float, Mc: float, D: float, Dc: float, c: float) -> float:
    normal = (M + 100) * (1 + D / 100)
    critico = (M + Mc + 100) * (1 + (D + Dc) / 100) * 1.25
    return normal + c * (critico - normal) - 100


def evaluar(build: Build, pet: Peticion, cat: Catalogo, ctx: Contexto | None = None) -> dict:
    ctx = ctx or Contexto(pet, cat)
    t = totales(build, ctx)
    f, cnd = t["firme"], t["cond"]
    tot = defaultdict(float, f)
    for s, v in cnd.items():
        tot[s] += v

    # Dominio medio de los elementos elegidos (o el más alto, si el kit lo copia a los demás)
    k = ctx.k
    principal = None
    if ctx.mono:
        # a igualdad, uno de los elementos elegidos por el usuario
        principal = max(C.ELEMENTOS, key=lambda e: (tot[f"dom_{e}"], e in ctx.E))
        mejor_elem = tot["dom_elem"] + tot[f"dom_{principal}"] + sum(v for v, _, _ in t["multi_dom"])
        avg_elem = mejor_elem * ctx.fac_elem if mejor_elem > 0 else mejor_elem
    else:
        avg_elem = tot["dom_elem"] + sum(tot[f"dom_{e}"] for e in ctx.E) / k \
            + sum(v * min(n, k) / k for v, n, _ in t["multi_dom"])
    estilo = ctx.fm_dom * tot["dom_melee"] + ctx.fd_dom * tot["dom_distancia"]
    M = avg_elem + estilo + ctx.u_esp * tot["dom_espalda"] + ctx.u_bers * tot["dom_berserker"]
    Mc = tot["dom_critico"]
    D = tot["di"] + ctx.fm * tot["di_melee"] + ctx.fd * tot["di_distancia"] + ctx.u_ind * tot["indirecto"] \
        + ctx.mono.get("di", 0)
    Dc = tot["di_critico"]
    c = min(max(tot["critico"], 0), 100) / 100
    em_d = em(M, Mc, D, Dc, c)
    Mh = avg_elem + estilo + tot["dom_cura"] + ctx.u_bers * tot["dom_berserker"]
    Dh = tot["curas"] + ctx.mono.get("curas", 0)
    em_h = em(Mh, Mc, Dh, 0, c)

    # Elementos para mostrar (reparto voraz de los objetos multielemento)
    base_dom = {e: tot["dom_elem"] + tot[f"dom_{e}"] for e in C.ELEMENTOS}
    dom_e, asig_dom = repartir(t["multi_dom"], base_dom, ctx.E, principal)
    base_res = {e: tot["res_elem"] + tot[f"res_{e}"] for e in C.ELEMENTOS}
    res_e, asig_res = repartir(t["multi_res"], base_res, [])
    # resistencia garantizada (sin efectos situacionales): la que cuenta para el mínimo de % por elemento
    base_res_f = {e: f.get("res_elem", 0) + f.get(f"res_{e}", 0) for e in C.ELEMENTOS}
    res_e_firme, _ = repartir(t["multi_res"], base_res_f, [])

    # Supervivencia
    pv = (ctx.pv_base + tot["pv"]) * (1 + tot["pv_pct"] / 100)
    pv_firme = (ctx.pv_base + f.get("pv", 0)) * (1 + f.get("pv_pct", 0) / 100)
    res_ef = [min(C.TOPE_RES, max(-2000.0, res_e[e] + ctx.fcrit * tot["res_critica"] + ctx.fback * tot["res_espalda"]))
              for e in C.ELEMENTOS]
    b = min(max(tot["anticipacion"], 0), 100) / 100
    S = math.log(max(pv, 1)) + sum(res_ef) / 4 * LN125 / 100 - math.log(1 - 0.2 * b)
    ehp = pv / max(1e-6, (0.8 ** (sum(res_ef) / 4 / 100)) * (1 - 0.2 * b))

    em_ref = ctx.em_ref_fijo or max(ctx.wd * em_d + ctx.wh * em_h, ctx.em_ref_min())
    comp = {
        "dano": ctx.wd * em_d,
        "cura": ctx.wh * em_h,
        "supervivencia": ctx.lam * em_ref * (S - ctx.S0),
    }
    util = {}
    for s, w in ctx.util.items():
        ref = ctx.ref_util(s)
        dentro = min(tot[s], ctx.tope_util.get(s, math.inf))
        val = dentro + P.RESIDUO_UTIL.get(s, 0.0) * (tot[s] - dentro) - ref
        util[s] = w * em_ref * val
    comp["utilidades"] = sum(util.values())
    puntuacion = sum(comp.values())

    def pct_res(x):
        return min(90.0, (1 - 0.8 ** (x / 100)) * 100) if x >= 0 else -((0.8 ** (x / 100)) - 1) * 100

    elementos = {}
    for e in C.ELEMENTOS:
        d = dom_e[e]
        elementos[e] = {
            "dominio": round(d), "elegido": e in ctx.E,
            "mult_dano": round(1 + (d + estilo) / 100, 2),
            "mult_cura": round(1 + (d + estilo + tot["dom_cura"]) / 100, 2),
            "res": round(res_e[e]), "res_pct": round(pct_res(res_e[e]), 1),
            "res_firme": round(res_e_firme[e]), "res_pct_firme": round(pct_res(res_e_firme[e]), 1),
        }

    desglose = {}
    for s in ("pa", "pm", "alcance", "pw"):
        fu = t["fuentes"].get(s, {})
        desglose[s] = {"total": round(f.get(s, 0), 2), "base": fu.get("base", 0), "mayor": fu.get("mayor", 0),
                       "equipo": round(fu.get("equipo", 0) + fu.get("runas", 0) + fu.get("caracteristicas", 0), 2),
                       "sublimaciones": round(fu.get("sublimaciones", 0), 2)}

    reliquias = [h for h, oid in build.objetos.items() if cat.objetos.get(oid, {}).get("reliquia")]
    epicos = [h for h, oid in build.objetos.items() if cat.objetos.get(oid, {}).get("epico")]

    return {
        "puntuacion": round(puntuacion, 1),
        "componentes": {k_: round(v, 1) for k_, v in comp.items()},
        "utilidades": {k_: round(v, 1) for k_, v in util.items() if abs(v) >= 0.5},
        "em": {"dano": round(em_d, 1), "cura": round(em_h, 1), "ref": round(em_ref, 1),
               "ofensivo": round(ctx.wd * em_d + ctx.wh * em_h, 1)},
        "pesos": {"dano": ctx.wd, "cura": ctx.wh, "lambda": round(ctx.lam, 3)},
        "elemento_principal": principal,      # solo con kits que copian el dominio más alto
        "dominio_medio": round(avg_elem), "dominio_estilo": round(estilo),
        "totales": {s: round(v, 2) for s, v in tot.items() if abs(v) > 1e-9},
        "firmes": {s: round(v, 2) for s, v in f.items() if abs(v) > 1e-9},
        "condicionales": {s: round(v, 2) for s, v in cnd.items() if abs(v) > 1e-9},
        "fuentes": t["fuentes"],
        # ficha fuera de combate (sin sublimaciones): sobre ella se comprueban las condiciones de equipo
        "ficha": {s: round(sum(v for src, v in fu.items() if src != "sublimaciones"), 2) for s, fu in t["fuentes"].items()},
        "desglose": desglose,
        "elementos": elementos,
        "asignacion": {"dominio": asig_dom, "resistencia": asig_res},
        "pv": round(pv), "pv_firme": round(pv_firme), "pv_efectivos": round(ehp),
        "critico_efectivo": round(c * 100, 1), "anticipacion": round(b * 100, 1),
        "supervivencia": round(S - ctx.S0, 4),
        "sublimaciones": t["sublimaciones"],
        "reliquias": reliquias, "epicos": epicos,
        "avisos": t["avisos"],
        # datos para la linealización del optimizador
        "_punto": {"M": M, "Mc": Mc, "D": D, "Dc": Dc, "c": c, "Mh": Mh, "Dh": Dh,
                   "em_ref": em_ref, "pv_flat": ctx.pv_base + tot["pv"], "pv_pct": tot["pv_pct"],
                   "saturadas": [s for s in ("placaje", "esquiva") if tot[s] >= ctx.tope_util[s]]},
    }
