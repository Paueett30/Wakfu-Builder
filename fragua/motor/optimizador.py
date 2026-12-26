"""Optimizador de builds: programación entera mixta (OR-Tools + SCIP).

Variables
- x_i ∈ {0,1}      objeto i equipado (tras poda por dominancia exacta)
- c_k ∈ ℤ≥0        puntos en la característica k
- n_{g,b,s} ∈ ℤ≥0  runas de la estadística s en el hueco g con nivel de runa b      (modo opti)
- w_{g,b,σ} ∈ {0,1} pergamino clásico σ en el hueco g / nivel de runa b             (modo opti)
- e_σ ∈ {0,1}      sublimación épica o de reliquia σ                                 (modo opti)

Lo no lineal (daño = dominio × %DI × crítico) se linealiza alrededor del build anterior y se
itera; cada build se puntúa con el evaluador exacto y se devuelve el mejor.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
from dataclasses import replace

import numpy as np
from ortools.linear_solver import pywraplp

from fragua.datos.catalogo import Catalogo, Sublimacion
from fragua.motor.evaluador import LN125, Contexto, condicion_estatica, evaluar, rompe_igualdad
from fragua.motor.modelo import Build, Peticion
from fragua.motor.validador import minimos_incumplidos, validar
from fragua.reglas import constantes as C
from fragua.reglas import perfiles as P

STATS_MODELO = list(C.STATS) + ["dom_multi", "res_multi"]
BIGM = {"critico": 400, "anticipacion": 400, "pa": 40, "pm": 40, "pw": 40, "alcance": 40}
BIGM_DEF = 20000
TOPK = 30          # candidatos por hueco y clase tras ordenar por valor lineal
TOPK_RESTR = 8     # además, los mejores en cada estadística con mínimo (PA, PM, alcance, PW…)

# Estadísticas que algunas sublimaciones piden «como máximo» (Constancia, Medida III, Secreto crítico, Brutalidad…):
# en ellas tener menos puede ser mejor, así que no cuentan como ventaja al podar objetos
CON_MAXIMO = {"critico", "alcance", "dom_critico"}

ARQUETIPOS = {
    "estandar": {"nombre": "Estándar", "restr": [], "bidir": set()},
    "elemental": {"nombre": "Elemental puro (dominios secundarios ≤ 0)", "restr": [("secundarios", "<=", 0)],
                  "bidir": set(C.SECUNDARIOS)},
}


def subli_permitida(ef: dict, arquetipo: str) -> bool:
    """Las que exigen secundarios <= 0 solo van en 'elemental'. El resto de condiciones (también las
    de máximo, como «crítico <= 10») las hace cumplir el propio modelo."""
    return arquetipo == "elemental" or all(stat != "secundarios" for stat, _, _ in ef.get("cond", []))


def gradientes(ctx: Contexto, p: dict) -> dict:
    M, Mc, D, Dc, c = p["M"], p["Mc"], p["D"], p["Dc"], p["c"]
    nor = (M + 100) * (1 + D / 100)
    cri = 1.25 * (M + Mc + 100) * (1 + (D + Dc) / 100)
    Mh, Dh = p["Mh"], p["Dh"]
    norh = (Mh + 100) * (1 + Dh / 100)
    crih = 1.25 * (Mh + Mc + 100) * (1 + Dh / 100)
    R = ctx.em_ref_fijo or max(p["em_ref"], ctx.em_ref_min())
    return {
        "gM": (1 - c) * (1 + D / 100) + c * 1.25 * (1 + (D + Dc) / 100),
        "gMc": c * 1.25 * (1 + (D + Dc) / 100),
        "gD": (1 - c) * (M + 100) / 100 + c * 1.25 * (M + Mc + 100) / 100,
        "gDc": c * 1.25 * (M + Mc + 100) / 100,
        "gc": max(0.0, cri - nor) / 100,
        "hM": (1 - c) * (1 + Dh / 100) + c * 1.25 * (1 + Dh / 100),
        "hMc": c * 1.25 * (1 + Dh / 100),
        "hD": (1 - c) * (Mh + 100) / 100 + c * 1.25 * (Mh + Mc + 100) / 100,
        "hc": max(0.0, crih - norh) / 100,
        "R": R, "lamR": ctx.lam * R,
    }


def pesos_lineales(ctx: Contexto, p: dict) -> dict[str, float]:
    """Valor marginal (en puntos) de 1 unidad de cada estadística alrededor del punto p."""
    g = gradientes(ctx, p)
    wd, wh, k = ctx.wd, ctx.wh, ctx.k
    dm = wd * g["gM"] + wh * g["hM"]
    de = dm * ctx.fac_elem
    w = {"dom_elem": de, "dom_multi": de,
         "dom_melee": dm * ctx.fm_dom, "dom_distancia": dm * ctx.fd_dom,
         "dom_espalda": wd * g["gM"] * ctx.u_esp, "dom_berserker": dm * ctx.u_bers,
         "dom_cura": wh * g["hM"], "dom_critico": wd * g["gMc"] + wh * g["hMc"],
         "di": wd * g["gD"], "di_melee": wd * g["gD"] * ctx.fm, "di_distancia": wd * g["gD"] * ctx.fd,
         "indirecto": wd * g["gD"] * ctx.u_ind, "di_critico": wd * g["gDc"], "curas": wh * g["hD"],
         "critico": wd * g["gc"] + wh * g["hc"],
         "pv": g["lamR"] / max(1.0, p.get("pv_flat", ctx.pv_base * 4)),
         "pv_pct": g["lamR"] / (100 + p.get("pv_pct", 100)),
         "res_elem": g["lamR"] * LN125 / 100, "res_multi": g["lamR"] * LN125 / 100,
         "res_critica": g["lamR"] * LN125 / 100 * ctx.fcrit, "res_espalda": g["lamR"] * LN125 / 100 * ctx.fback,
         "anticipacion": g["lamR"] * 0.21 / 100}
    for e in C.ELEMENTOS:
        w[f"dom_{e}"] = de if ctx.mono else dm / k if e in ctx.E else 0.0
        w[f"res_{e}"] = g["lamR"] * LN125 / 100 / 4
    for s, u in ctx.util.items():
        # pasado el tope, una unidad más solo vale el residuo
        w[s] = w.get(s, 0) + u * g["R"] * (P.RESIDUO_UTIL[s] if s in p.get("saturadas", ()) else 1.0)
    return w


def punto_inicial(pet: Peticion, ctx: Contexto) -> dict:
    return {"M": 6.0 * pet.nivel + 50, "Mc": 0.0, "D": 10.0, "Dc": 0.0, "c": 0.25,
            "Mh": 6.0 * pet.nivel + 50, "Dh": 0.0, "em_ref": 8.0 * pet.nivel + 100,
            "pv_flat": ctx.pv_base * 4, "pv_pct": 150}


class Lin:
    """Expresión lineal dispersa: {índice de variable: coeficiente} + constante."""
    __slots__ = ("c", "k")

    def __init__(self, k: float = 0.0):
        self.c: dict[int, float] = defaultdict(float)
        self.k = k

    def add(self, idx: int, coef: float):
        if coef:
            self.c[idx] += coef
        return self

    def add_lin(self, o: "Lin", f: float = 1.0):
        if f:
            for i, v in o.c.items():
                self.c[i] += v * f
            self.k += o.k * f
        return self


class Modelo:
    def __init__(self, nombre: str = "fragua"):
        self.s = pywraplp.Solver.CreateSolver("SCIP") or pywraplp.Solver.CreateSolver("CBC")
        if self.s is None:
            raise RuntimeError("OR-Tools sin solver MIP disponible")
        self.vars: list = []
        self.inf = self.s.infinity()

    def var(self, lb, ub, entero=False, nombre=""):
        v = self.s.IntVar(lb, ub, nombre) if entero else self.s.NumVar(lb, ub, nombre)
        self.vars.append(v)
        return len(self.vars) - 1

    def bin(self, nombre=""):
        return self.var(0, 1, True, nombre)

    def restr(self, lin: Lin, lb=None, ub=None):
        lb = -self.inf if lb is None else lb - lin.k
        ub = self.inf if ub is None else ub - lin.k
        ct = self.s.Constraint(lb, ub)
        for i, v in lin.c.items():
            if v:
                ct.SetCoefficient(self.vars[i], v)
        return ct


# ----------------------------------------------------------------------------
# Candidatos
# ----------------------------------------------------------------------------
def vector_objeto(o: dict, k: int, con_cond: bool = True) -> dict[str, float]:
    """Estadísticas lineales del objeto. Incluye el efecto especial permanente y, si con_cond,
    también el situacional (ya multiplicado por su uso) — para poda y valor lineal."""
    v = dict(o["stats"])
    for s, x in o.get("stats_estado", {}).items():
        v[s] = v.get(s, 0) + x
    if con_cond:
        for s, x in o.get("stats_estado_cond", {}).items():
            v[s] = v.get(s, 0) + x
    v["dom_multi"] = sum(val * min(n, k) / k for val, n in o["multi_dom"])
    v["res_multi"] = sum(val * n / 4 for val, n in o["multi_res"])
    return v


def candidatos(pet: Peticion, cat: Catalogo, ctx: Contexto, arquetipo: str = "estandar",
               pesos: dict | None = None, topk: int | None = TOPK) -> tuple[dict[str, list[dict]], dict]:
    excl = set(pet.excluir)
    fijos = set(pet.fijar.values())
    por_grupo: dict[str, list[dict]] = {}
    info = {"antes": 0, "dominancia": 0, "despues": 0}
    # estadísticas cuya subida puede romper una condición (no monótonas): se exige igualdad
    bidireccionales = set(ARQUETIPOS[arquetipo]["bidir"])
    bidireccionales.update(pet.maximos)
    if pet.opti:
        bidireccionales |= CON_MAXIMO
    for grupo in C.GRUPOS_EQUIPABLES:
        lista = []
        for o in cat.por_grupo.get(grupo, []):
            if o["id"] in fijos:
                lista.append(o)
                continue
            if o["nivel"] > pet.nivel or o["id"] in excl:
                continue
            if o["oculto"] and not pet.incluir_ocultos:
                continue
            if o["reliquia"] and not pet.permitir_reliquia:
                continue
            if o["epico"] and not pet.permitir_epico:
                continue
            if not o["stats"] and not o["multi_dom"] and not o["multi_res"]:
                continue
            if o.get("condicion_desconocida"):
                continue        # no se puede comprobar si se cumple: mejor no proponerlo
            if o.get("clases_permitidas") and pet.clase not in o["clases_permitidas"]:
                continue        # objeto exclusivo de otra clase
            lista.append(o)
        info["antes"] += len(lista)
        lista = podar(lista, grupo, pet, cat, ctx, fijos, bidireccionales)
        info["dominancia"] += len(lista)
        if pesos is not None and topk:
            lista = recortar(lista, grupo, pet, cat, ctx, pesos, topk, fijos)
        info["despues"] += len(lista)
        por_grupo[grupo] = lista
    return por_grupo, info


def valor_lineal(o: dict, grupo: str, pet: Peticion, cat: Catalogo, ctx: Contexto, pesos: dict) -> float:
    v = sum(pesos.get(s, 0.0) * x for s, x in vector_objeto(o, ctx.kd).items())
    if pet.opti and grupo in C.GRUPOS_CON_ENGARCES and o["engarces"] > 0:
        nr = cat.nivel_runa(o["nivel"])
        mejores = sorted((pesos.get(r.stat, 0.0) * r.valor(nr, grupo) for r in cat.runas), reverse=True)
        v += 4 * max(0.0, mejores[0]) if mejores else 0
    return v


def recortar(lista, grupo, pet, cat, ctx, pesos, topk, fijos) -> list[dict]:
    """Se queda con los mejores por valor lineal en cada clase, más los mejores en cada
    estadística con mínimo."""
    clases: dict[tuple, list[dict]] = defaultdict(list)
    for o in lista:
        sub = o["tipo"] if grupo == "segunda_mano" else None
        clases[(o["reliquia"], o["epico"], o["dos_manos"], sub)].append(o)
    keep: dict[int, dict] = {o["id"]: o for o in lista if o["id"] in fijos}
    k = topk * (2 if grupo == "anillo" else 1)
    for objs in clases.values():
        objs = sorted(objs, key=lambda o: -valor_lineal(o, grupo, pet, cat, ctx, pesos))
        for o in objs[:k]:
            keep[o["id"]] = o
    restr = [s for s in ("pa", "pm", "alcance", "pw", "critico") if s in pet.minimos] + ["pa", "pm"]
    for s in set(restr):
        mejores = sorted(lista, key=lambda o: (-o["stats"].get(s, 0), -valor_lineal(o, grupo, pet, cat, ctx, pesos)))
        for o in mejores[:TOPK_RESTR]:
            if o["stats"].get(s, 0) > 0:
                keep[o["id"]] = o
    return list(keep.values())


def firma_condiciones(o: dict) -> tuple:
    return (tuple(sorted((c["stat"], c["op"], c["valor"]) for c in o.get("condiciones", []) if "stat" in c)),
            tuple(sorted(o.get("requiere", []))), tuple(sorted(o.get("incompatibles", []))))


def vetada(sb: Sublimacion, pet: Peticion) -> bool:
    vetos = {v.strip().lower() for v in pet.excluir_sublis}
    return bool(vetos) and (sb.nombre.lower() in vetos or sb.nombre_fr.lower() in vetos or str(sb.estado) in vetos)


def podar(lista, grupo, pet, cat, ctx, fijos, bidir) -> list[dict]:
    """Poda por dominancia exacta dentro del mismo grupo y clase (reliquia/épico/manos/tipo)."""
    if len(lista) < 3:
        return lista
    claves = sorted({s for o in lista for s in vector_objeto(o, ctx.kd)})
    extra = []
    if pet.opti and grupo in C.GRUPOS_CON_ENGARCES:
        extra = ["_runa", "_engarces"]
    clases: dict[tuple, list[dict]] = defaultdict(list)
    for o in lista:
        sub = o["tipo"] if grupo == "segunda_mano" else None
        clases[(o["reliquia"], o["epico"], o["dos_manos"], sub, firma_condiciones(o))].append(o)
    out = []
    for cl, objs in clases.items():
        X = np.array([[vector_objeto(o, ctx.kd).get(s, 0.0) for s in claves]
                      + ([cat.nivel_runa(o["nivel"]), 1.0 if o["engarces"] > 0 else 0.0] if extra else [])
                      for o in objs], dtype=float)
        cols = claves + extra
        bi = [i for i, s in enumerate(cols) if s in bidir]
        nombres = [o["nombre_fr"] for o in objs]
        necesarios = 2 if grupo == "anillo" else 1
        for i, o in enumerate(objs):
            if o["id"] in fijos:
                out.append(o)
                continue
            ge = (X >= X[i] - 1e-9).all(axis=1)
            gt = (X > X[i] + 1e-9).any(axis=1)
            dom = ge & gt
            if bi:
                dom &= (np.abs(X[:, bi] - X[i, bi]) < 1e-9).all(axis=1)
            # empates exactos: se queda el de menor id
            igual = ge & ~gt
            igual[i] = False
            dom |= igual & (np.array([ob["id"] for ob in objs]) < o["id"])
            idx = np.nonzero(dom)[0]
            if grupo == "anillo":
                distintos = {nombres[j] for j in idx if nombres[j] != nombres[i]}
                if len(distintos) >= necesarios:
                    continue
            elif len(idx) >= necesarios:
                continue
            out.append(o)
    return out


# ----------------------------------------------------------------------------
# Optimizador
# ----------------------------------------------------------------------------
class Optimizador:
    def __init__(self, pet: Peticion, cat: Catalogo, arquetipo: str = "estandar", topk: int | None = TOPK):
        self.pet, self.cat = pet, cat
        self.ctx = Contexto(pet, cat)
        self.arquetipo = arquetipo
        self.topk = topk

    # -------------------------------------------------------------- modelo
    def construir(self, p: dict | None = None):
        pet, cat, ctx = self.pet, self.cat, self.ctx
        m = Modelo()
        self.m = m
        pesos = pesos_lineales(ctx, p) if p is not None else None
        cand, self.info_poda = candidatos(pet, cat, ctx, self.arquetipo, pesos, self.topk)
        self.cand = cand
        F = {s: Lin() for s in STATS_MODELO}      # totales firmes (cuentan para mínimos)
        Cn = {s: Lin() for s in STATS_MODELO}     # condicionales (solo puntuación, ya × uptime)
        for s, v in C.BASE.items():
            F[s].k += v

        # --- objetos
        self.x: dict[int, int] = {}
        for grupo, objs in cand.items():
            for o in objs:
                i = m.bin(f"x{o['id']}")
                self.x[o["id"]] = i
                for s, v in vector_objeto(o, ctx.kd, con_cond=False).items():
                    if s in F and v:
                        F[s].add(i, v)
                for s, v in o.get("stats_estado_cond", {}).items():
                    if s in Cn and v:
                        Cn[s].add(i, v)

        def suma_x(pred) -> Lin:
            lin = Lin()
            for grupo, objs in cand.items():
                for o in objs:
                    if pred(o):
                        lin.add(self.x[o["id"]], 1)
            return lin

        for grupo in C.GRUPOS_EQUIPABLES:
            cap = 2 if grupo == "anillo" else 1
            m.restr(suma_x(lambda o, g=grupo: o["grupo"] == g), ub=cap)
        # anillos distintos (mismo nombre = mismo anillo)
        por_nombre = defaultdict(list)
        for o in cand.get("anillo", []):
            por_nombre[o["nombre_fr"]].append(self.x[o["id"]])
        for vs in por_nombre.values():
            if len(vs) > 1:
                lin = Lin()
                for v in vs:
                    lin.add(v, 1)
                m.restr(lin, ub=1)
        # dos manos bloquea segunda mano
        self.lin_2m = suma_x(lambda o: o["grupo"] == "arma" and o["dos_manos"])
        self.lin_2a = suma_x(lambda o: o["grupo"] == "segunda_mano")
        lin = Lin().add_lin(self.lin_2m).add_lin(self.lin_2a)
        m.restr(lin, ub=1)
        # reliquia / épico
        self.lin_rel = suma_x(lambda o: o["reliquia"])
        self.lin_epi = suma_x(lambda o: o["epico"])
        m.restr(self.lin_rel, ub=1)
        m.restr(self.lin_epi, ub=1)
        # objetos fijados
        for hueco, oid in pet.fijar.items():
            if oid in self.x:
                m.restr(Lin().add(self.x[oid], 1), lb=1)

        # --- características
        self.cvar: dict[str, int] = {}
        ramas = defaultdict(Lin)
        for clave, (rama, _, efectos, maximo, _) in C.CARACTERISTICAS.items():
            if not efectos:
                continue
            ub = ctx.puntos.get(rama, 0)
            if maximo is not None:
                ub = min(ub, maximo)
            if ub <= 0:
                continue
            i = m.var(0, ub, True, clave)
            self.cvar[clave] = i
            ramas[rama].add(i, 1)
            for s, v in efectos.items():
                F[s].add(i, v)
        for rama, lin in ramas.items():
            m.restr(lin, ub=ctx.puntos.get(rama, 0))

        # --- modo opti: runas y sublimaciones
        self.runas_v: dict[tuple, int] = {}
        self.z: dict[tuple, Lin] = {}
        self.w: dict[tuple, int] = {}
        self.e: dict[int, int] = {}
        self.niv_sub: dict[int, int] = {}
        self.act_sub: dict[int, int] = {}
        self.conv: list = []
        self.Fficha = None
        self.cond_pend = []
        if pet.opti:
            self._opti(F, Cn, suma_x)
        if self.Fficha is None:
            self.Fficha = {s: Lin().add_lin(F[s]) for s in F}
        # condiciones de equipo (p. ej. "PW máx. <= 4"): si x_i = 1, la ficha debe cumplirlas
        for grupo, objs in cand.items():
            for o in objs:
                xi = self.x[o["id"]]
                for req in o.get("requiere", []):          # exige llevar otro objeto concreto
                    lin = Lin().add(xi, 1)
                    if req in self.x:
                        lin.add(self.x[req], -1)
                    m.restr(lin, ub=0)
                for inc in o.get("incompatibles", []):      # no se puede combinar con otro objeto
                    if inc in self.x and inc != o["id"]:
                        m.restr(Lin().add(xi, 1).add(self.x[inc], 1), ub=1)
                for c in o.get("condiciones", []):
                    if "stat" not in c or c["stat"] not in self.Fficha:
                        continue
                    expr, M = self.Fficha[c["stat"]], BIGM.get(c["stat"], BIGM_DEF)
                    xi = self.x[o["id"]]
                    if c["op"] in ("<=", "=="):
                        m.restr(Lin().add_lin(expr).add(xi, M), ub=c["valor"] + M)
                    if c["op"] in (">=", "=="):
                        m.restr(Lin().add_lin(expr).add(xi, -M), lb=c["valor"] - M)

        # --- totales y términos de la puntuación
        T = {s: Lin().add_lin(F[s]).add_lin(Cn[s]) for s in STATS_MODELO}
        self.F, self.Cn, self.T = F, Cn, T
        E, k = ctx.E, ctx.k
        Mbase = Lin().add_lin(T["dom_elem"], ctx.fac_elem).add_lin(T["dom_multi"], ctx.fac_elem)
        if ctx.mono:
            # solo cuenta el elemento más alto: z <= dom_e del elemento elegido (binaria b_e)
            z, suma_b = m.var(-BIGM_DEF, BIGM_DEF, False, "dom_principal"), Lin()
            for e in C.ELEMENTOS:
                b = m.bin(f"principal_{e}")
                suma_b.add(b, 1)
                m.restr(Lin().add(z, 1).add_lin(T[f"dom_{e}"], -1).add(b, 2 * BIGM_DEF), ub=2 * BIGM_DEF)
            m.restr(suma_b, lb=1, ub=1)
            Mbase.add(z, ctx.fac_elem)
        else:
            for e in E:
                Mbase.add_lin(T[f"dom_{e}"], 1 / k)
        estilo = Lin().add_lin(T["dom_melee"], ctx.fm_dom).add_lin(T["dom_distancia"], ctx.fd_dom)
        self.M = Lin().add_lin(Mbase).add_lin(estilo).add_lin(T["dom_espalda"], ctx.u_esp).add_lin(T["dom_berserker"], ctx.u_bers)
        self.Mh = Lin().add_lin(Mbase).add_lin(estilo).add_lin(T["dom_cura"]).add_lin(T["dom_berserker"], ctx.u_bers)
        self.Mc = T["dom_critico"]
        self.D = Lin().add_lin(T["di"]).add_lin(T["di_melee"], ctx.fm).add_lin(T["di_distancia"], ctx.fd).add_lin(T["indirecto"], ctx.u_ind)
        self.Dc = T["di_critico"]
        self.Dh = T["curas"]
        # crítico y anticipación con tope 100
        self.ccap = m.var(-200, 100, False, "crit")
        m.restr(Lin().add(self.ccap, 1).add_lin(T["critico"], -1), ub=0)
        self.bcap = m.var(-200, 100, False, "antic")
        m.restr(Lin().add(self.bcap, 1).add_lin(T["anticipacion"], -1), ub=0)
        # resistencia media efectiva con tope 1032
        rexpr = Lin().add_lin(T["res_elem"]).add_lin(T["res_multi"]).add_lin(T["res_critica"], ctx.fcrit).add_lin(T["res_espalda"], ctx.fback)
        for e in C.ELEMENTOS:
            rexpr.add_lin(T[f"res_{e}"], 0.25)
        self.rcap = m.var(-5000, C.TOPE_RES, False, "res")
        m.restr(Lin().add(self.rcap, 1).add_lin(rexpr, -1), ub=0)
        # ln(PV planos) y ln(1+%PV) con cortes tangentes
        Hflat = Lin(ctx.pv_base).add_lin(T["pv"])
        self.yhp = m.var(-50, 50, False, "lnpv")
        for f_ in (0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 13, 16):
            h0 = ctx.pv_base * f_
            m.restr(Lin(-math.log(h0) + 1).add(self.yhp, 1).add_lin(Hflat, -1 / h0), ub=0)
        self.ypct = m.var(-50, 50, False, "lnpct")
        for p0 in (-30, 0, 20, 40, 60, 80, 100, 130, 160, 200, 250, 300, 400):
            m.restr(Lin(-math.log(1 + p0 / 100) + p0 / (100 + p0)).add(self.ypct, 1).add_lin(T["pv_pct"], -1 / (100 + p0)), ub=0)
        # utilidades con tope
        self.uvar = {}
        for s in ctx.util:
            if s in ctx.tope_util:
                i = m.var(-BIGM_DEF, ctx.tope_util[s], False, f"u_{s}")
                m.restr(Lin().add(i, 1).add_lin(T[s], -1), ub=0)
                self.uvar[s] = (i, T[s])
            else:
                self.uvar[s] = (None, T[s])

        # --- mínimos y máximos del usuario (sobre totales firmes)
        for s, v in pet.minimos.items():
            if s == "res_pct":
                self._res_por_elemento(F, cand, C.res_plana_para_pct(v))
            elif s == "res_media":
                lin = Lin().add_lin(F["res_elem"]).add_lin(F["res_multi"])
                for e in C.ELEMENTOS:
                    lin.add_lin(F[f"res_{e}"], 0.25)
                m.restr(lin, lb=v)
            elif s in F:
                m.restr(F[s], lb=v)
        for s, v in pet.maximos.items():
            if s in F:
                m.restr(F[s], ub=v)
        if ctx.bers_no_neg:
            m.restr(F["dom_berserker"], lb=0)
        # condiciones de las sublimaciones, sobre los totales finales (sin la contribución propia)
        for s, op, val, act, propio, firme in self.cond_pend:
            expr = Lin().add_lin(F[s]).add_lin(propio, -1 if firme else 0)
            M = BIGM.get(s, BIGM_DEF)
            if op == "<=":
                m.restr(Lin().add_lin(expr).add(act, M), ub=val + M)
            else:
                m.restr(Lin().add_lin(expr).add(act, -M), lb=val - M)
        for stat, op, v in ARQUETIPOS[self.arquetipo]["restr"]:
            # "secundarios <= 0" = cada dominio secundario por separado (no la suma)
            for s in (C.SECUNDARIOS if stat == "secundarios" else [stat]):
                if op == "<=":
                    m.restr(F[s], ub=v)
                else:
                    m.restr(F[s], lb=v)

    def _res_por_elemento(self, F, cand, minimo: float):
        """Resistencia de CADA elemento >= mínimo. Los objetos con "resistencia en N elementos" se
        reparten con variables binarias y_{i,k,e} (el jugador elige los elementos al identificar)."""
        m = self.m
        res = {e: Lin().add_lin(F["res_elem"]).add_lin(F[f"res_{e}"]) for e in C.ELEMENTOS}
        for grupo, objs in cand.items():
            for o in objs:
                xi = self.x[o["id"]]
                for k, (v, n) in enumerate(o["multi_res"]):
                    ys = []
                    for e in C.ELEMENTOS:
                        y = m.bin(f"yres_{o['id']}_{k}_{e}")
                        m.restr(Lin().add(y, 1).add(xi, -1), ub=0)
                        res[e].add(y, v)
                        ys.append(y)
                    lin = Lin().add(xi, -min(n, 4))
                    for y in ys:
                        lin.add(y, 1)
                    m.restr(lin, lb=0, ub=0)
        for e in C.ELEMENTOS:
            m.restr(res[e], lb=minimo)

    def _opti(self, F, Cn, suma_x):
        pet, cat, ctx, m = self.pet, self.cat, self.ctx, self.m
        runas = cat.runas
        # niveles de runa presentes por grupo
        for grupo in C.GRUPOS_CON_ENGARCES:
            brackets = defaultdict(Lin)
            presentes = sorted({cat.nivel_runa(o["nivel"]) for o in self.cand.get(grupo, []) if o["engarces"] > 0})
            # solo los 2 niveles de runa más altos de cada hueco reciben runas en el modelo
            # (una pieza con runas 2+ niveles por debajo casi nunca es óptima y el modelo se dispara)
            utiles = set(presentes[-2:])
            for o in self.cand.get(grupo, []):
                b = cat.nivel_runa(o["nivel"])
                if o["engarces"] > 0 and b in utiles:
                    brackets[b].add(self.x[o["id"]], 1)
            for b, zlin in brackets.items():
                self.z[(grupo, b)] = zlin
                total = Lin()
                for r in runas:
                    val = r.valor(b, grupo)
                    if val <= 0:
                        continue
                    i = m.var(0, 8 if grupo == "anillo" else 4, True, f"n_{grupo}_{b}_{r.stat}")
                    self.runas_v[(grupo, b, r.stat)] = i
                    total.add(i, 1)
                    F[r.stat].add(i, val)
                m.restr(Lin().add_lin(total).add_lin(zlin, -4), ub=0)
        # ficha del personaje fuera de combate (objetos + características + runas, sin sublimaciones):
        # sobre ella se comprueban las condiciones de equipo
        self.Fficha = {s: Lin().add_lin(F[s]) for s in F}

        # sublimaciones clásicas modeladas: el pergamino de mayor nivel permitido
        grupos_arma = None
        self.sub_info = {}
        for sb in cat.sublis.values():
            if sb.tipo != "clasica" or not sb.modelada:
                continue
            niveles = [n for n in sb.pergaminos if n <= pet.nivel_pergamino]
            if (not niveles or condicion_estatica_basica(sb.efecto, ctx) or not subli_permitida(sb.efecto, self.arquetipo)
                    or vetada(sb, pet) or ctx.uptime(sb.efecto) <= 0):
                continue
            nv = max(niveles)
            self.sub_info[sb.estado] = (sb, nv)
            suma_w = Lin()
            a = m.bin(f"a_{sb.estado}")
            self.act_sub[sb.estado] = a
            for (grupo, b), zlin in self.z.items():
                i = m.bin(f"w_{grupo}_{b}_{sb.estado}")
                self.w[(grupo, b, sb.estado)] = i
                suma_w.add(i, nv)
                m.restr(Lin().add(a, 1).add(i, -1), lb=0)        # a >= w
            m.restr(Lin().add(a, 1).add_lin(suma_w, -1 / nv), ub=0)  # a <= Σw
            Lniv = m.var(0, min(sb.nivel_max, sb.efecto.get("nivel_max", sb.nivel_max)), False, f"L_{sb.estado}")
            self.niv_sub[sb.estado] = Lniv
            m.restr(Lin().add(Lniv, 1).add_lin(suma_w, -1), ub=0)
            if any(v < 0 for k_ in ("por_nivel", "pct_nivel") for v in sb.efecto.get(k_, {}).values()):
                # efecto con parte negativa por nivel: el nivel tiene que ser exacto (sin pasar del tope)
                m.restr(Lin().add(Lniv, 1).add_lin(suma_w, -1), lb=0)
            self._efecto(sb, F, Cn, Lniv, a)
        # un pergamino por objeto con engarces y colores compatibles
        for (grupo, b), zlin in self.z.items():
            lin = Lin().add_lin(zlin, -1)
            for (g2, b2, est), i in self.w.items():
                if g2 == grupo and b2 == b:
                    lin.add(i, 1)
            m.restr(lin, ub=0)
            if not pet.blancos:
                for color in (1, 2, 3):
                    lin = Lin()
                    for r in runas:
                        if r.color == color and (grupo, b, r.stat) in self.runas_v:
                            lin.add(self.runas_v[(grupo, b, r.stat)], 1)
                    for (g2, b2, est), i in self.w.items():
                        if g2 == grupo and b2 == b:
                            n = Counter(self.sub_info[est][0].patron)[color]
                            if n:
                                lin.add(i, -n)
                    m.restr(lin, lb=0)

        # épicas y reliquias
        for tipo, lin_obj in (("epica", self.lin_epi), ("reliquia", self.lin_rel)):
            suma = Lin()
            for sb in cat.sublis.values():
                if (sb.tipo != tipo or not sb.modelada or condicion_estatica_basica(sb.efecto, ctx)
                        or not subli_permitida(sb.efecto, self.arquetipo) or vetada(sb, pet)
                        or ctx.uptime(sb.efecto) <= 0):
                    continue
                i = m.bin(f"e_{sb.estado}")
                self.e[sb.estado] = i
                suma.add(i, 1)
                self._efecto(sb, F, Cn, None, i)
            m.restr(Lin().add_lin(suma).add_lin(lin_obj, -1), ub=0)

    def _efecto(self, sb: Sublimacion, F, Cn, Lniv, a):
        """Añade el efecto de una sublimación (por nivel o fijo) y sus condiciones."""
        ctx, m = self.ctx, self.m
        ef = sb.efecto
        up = ctx.uptime(ef)
        destino = F if up >= 0.999 else Cn
        f_up = 1.0 if up >= 0.999 else up
        fe = ctx.factor_elemento(ef)
        propio = defaultdict(Lin)
        for s, v in ef.get("por_nivel", {}).items():
            siempre = s in ef.get("permanente", ())      # p. ej. los PW que quita Fuerza bruta
            coef = v * (1.0 if siempre else f_up) * (fe if s == "di" and ef.get("elemento") else 1)
            if Lniv is not None:
                (F if siempre else destino)[s].add(Lniv, coef)
                propio[s].add(Lniv, v)
        for s, v in ef.get("pct_nivel", {}).items():
            if Lniv is not None:
                destino[s].add(Lniv, v / 100 * ctx.L * f_up)
                propio[s].add(Lniv, v / 100 * ctx.L)
        for s, v in ef.get("fijo", {}).items():
            coef = v * f_up * (fe if s == "di" and ef.get("elemento") else 1)
            destino[s].add(a, coef)
            propio[s].add(a, v)
        for s, v in ef.get("pct_fijo", {}).items():
            destino[s].add(a, v / 100 * ctx.L * f_up)
            propio[s].add(a, v / 100 * ctx.L)
        # armas
        arma = ef.get("arma")
        if arma:
            if arma == "dos_manos":
                lin = self.lin_2m
            elif arma in ("escudo", "daga"):
                tipo = C.TIPO_ESCUDO if arma == "escudo" else C.TIPO_DAGA
                lin = Lin()
                for o in self.cand.get("segunda_mano", []):
                    if o["tipo"] == tipo:
                        lin.add(self.x[o["id"]], 1)
            else:  # una mano sin segunda mano: a <= 1 - 2m - segunda
                m.restr(Lin().add(a, 1).add_lin(self.lin_2m).add_lin(self.lin_2a), ub=1)
                lin = None
            if lin is not None:
                m.restr(Lin().add(a, 1).add_lin(lin, -1), ub=0)
        # 3 dominios elementales iguales (Elementalismo): ningún objeto que dé dominio solo a algunos
        if ef.get("iguales"):
            for grupo, objs in self.cand.items():
                cap, lin = (2 if grupo == "anillo" else 1), Lin()
                for o in objs:
                    if rompe_igualdad(o):
                        lin.add(self.x[o["id"]], 1)
                m.restr(lin.add(a, cap), ub=cap)
        # conversión (Desenlace)
        if ef.get("convertir"):
            de, a_ = ef["convertir"]
            t = m.var(0, BIGM_DEF, False, f"conv_{sb.estado}")
            previo = Lin().add_lin(F[de])
            m.restr(Lin().add(t, 1).add_lin(previo, -1), ub=0)                    # t <= dominio crítico
            m.restr(Lin().add(t, 1).add(a, -BIGM_DEF), ub=0)                       # t = 0 si no está activa
            m.restr(Lin().add(t, 1).add_lin(previo, -1).add(a, -BIGM_DEF), lb=-BIGM_DEF)   # activa: t = 100 %
            F[a_].add(t, 1)
            F[de].add(t, -1)
            self.conv.append(t)
        # condiciones sobre estadísticas firmes (sin la contribución propia)
        for stat, op, val in ef.get("cond", []):
            if stat == "min_alcance":
                continue
            st = stat.replace("_base", "")
            # "secundarios <= 0": una restricción por cada dominio secundario (no la suma)
            # se crean al final de construir(), con los totales ya completos (p. ej. tras Desenlace)
            for s in (C.SECUNDARIOS if st == "secundarios" else [st]):
                self.cond_pend.append((s, op, val, a, propio.get(s, Lin()), up >= 0.999))

    # -------------------------------------------------------------- objetivo
    def objetivo(self, p: dict):
        ctx, m = self.ctx, self.m
        g = gradientes(ctx, p)
        wd, wh, R, lam = ctx.wd, ctx.wh, g["R"], g["lamR"]
        obj = Lin()
        obj.add_lin(self.M, wd * g["gM"]).add_lin(self.Mc, wd * g["gMc"] + wh * g["hMc"])
        obj.add_lin(self.D, wd * g["gD"]).add_lin(self.Dc, wd * g["gDc"])
        obj.add(self.ccap, wd * g["gc"] + wh * g["hc"])
        obj.add_lin(self.Mh, wh * g["hM"]).add_lin(self.Dh, wh * g["hD"])
        obj.add(self.yhp, lam).add(self.ypct, lam).add(self.rcap, lam * LN125 / 100).add(self.bcap, lam * 0.21 / 100)
        for s, w in ctx.util.items():
            i, lin = self.uvar[s]
            if i is not None:                      # min(t, tope) + r·(t − tope)⁺ = (1 − r)·min(t, tope) + r·t
                r = P.RESIDUO_UTIL.get(s, 0.0)
                obj.add(i, (1 - r) * w * R)
                if r:
                    obj.add_lin(lin, r * w * R)
            else:
                obj.add_lin(lin, w * R)
        o = self.m.s.Objective()
        o.Clear()
        for i, v in obj.c.items():
            if v:
                o.SetCoefficient(m.vars[i], v)
        o.SetMaximization()

    # -------------------------------------------------------------- extracción
    def extraer(self) -> Build:
        cat, m = self.cat, self.m
        val = lambda i: m.vars[i].solution_value()  # noqa: E731
        build = Build()
        elegidos = defaultdict(list)
        for grupo, objs in self.cand.items():
            for o in objs:
                if val(self.x[o["id"]]) > 0.5:
                    elegidos[grupo].append(o)
        for grupo, objs in elegidos.items():
            if grupo == "anillo":
                for n, o in enumerate(sorted(objs, key=lambda o: -o["nivel"])[:2], 1):
                    build.objetos[f"anillo{n}"] = o["id"]
            else:
                build.objetos[grupo] = objs[0]["id"]
        for clave, i in self.cvar.items():
            v = int(round(val(i)))
            if v > 0:
                build.caracteristicas[clave] = v
        if not self.pet.opti:
            return build
        # runas y sublimaciones por (grupo, nivel de runa) -> objetos concretos
        for (grupo, b), zlin in self.z.items():
            huecos = [h for h, oid in build.objetos.items()
                      if (("anillo" if h.startswith("anillo") else h) == grupo)
                      and cat.objetos[oid]["engarces"] > 0 and cat.nivel_runa(cat.objetos[oid]["nivel"]) == b]
            if not huecos:
                continue
            pool = []
            for r in cat.runas:
                i = self.runas_v.get((grupo, b, r.stat))
                if i is not None:
                    pool += [r.stat] * int(round(val(i)))
            sublis = [est for (g2, b2, est), i in self.w.items() if g2 == grupo and b2 == b and val(i) > 0.5]
            asign = {h: [] for h in huecos}
            for h, est in zip(huecos, sublis):
                sb, nv = self.sub_info[est]
                build.sublimaciones[h] = sb.pergaminos[nv]
                if not self.pet.blancos:
                    for color in sb.patron:
                        st = next((s for s in pool if cat.runa_por_stat[s].color == color), None)
                        if st:
                            pool.remove(st)
                            asign[h].append(st)
            # ordenar el resto por valor (las mejores primero) y rellenar
            for h in huecos:
                while len(asign[h]) < 4 and pool:
                    asign[h].append(pool.pop(0))
            for h, l in asign.items():
                if l:
                    build.runas[h] = l
        for est, i in self.e.items():
            if val(i) > 0.5:
                sb = cat.sublis[est]
                pid = sb.pergaminos[max(sb.pergaminos)]
                if sb.tipo == "epica":
                    build.epica = pid
                else:
                    build.reliquia = pid
        ajustar_pergaminos(build, cat, self.pet.nivel_pergamino)
        return build

    # -------------------------------------------------------------- bucle
    def resolver(self, iteraciones: int = 4, tiempo: float | None = None, p0: dict | None = None) -> dict:
        t0 = time.time()
        pet, cat, ctx = self.pet, self.cat, self.ctx
        tiempo = tiempo or pet.tiempo_max
        p = p0 or punto_inicial(pet, ctx)
        mejor, mejor_ev, historial, vistos = None, None, [], set()
        builds: list[Build] = []
        ref_usuario = pet.em_ref is not None
        estado_txt = "sin resolver"
        for it in range(iteraciones):
            restante = tiempo - (time.time() - t0)
            if it > 0 and restante < 1.0:
                break
            self.construir(p)
            self.objetivo(p)
            self.m.s.SetTimeLimit(int(max(1.0, restante / max(1, iteraciones - it)) * 1000))
            estado = self.m.s.Solve()
            estado_txt = {pywraplp.Solver.OPTIMAL: "óptimo", pywraplp.Solver.FEASIBLE: "factible (límite de tiempo)",
                          pywraplp.Solver.INFEASIBLE: "imposible"}.get(estado, f"estado {estado}")
            if estado == pywraplp.Solver.INFEASIBLE and ctx.bers_no_neg:
                ctx.bers_no_neg = False      # p. ej. un objeto fijado con berserker negativo: se tolera
                continue
            if estado not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                historial.append({"iteracion": it + 1, "puntuacion": None, "estado": estado_txt})
                break
            b = self.extraer()
            ev = evaluar(b, pet, cat, ctx)
            builds.append(b)
            if ctx.em_ref_fijo is None:
                # primera solución: fija la referencia de daño R y vuelve a puntuar con ella
                ctx.em_ref_fijo = round(max(ev["em"]["ofensivo"], ctx.em_ref_min()), -1)
                ev = evaluar(b, pet, cat, ctx)
            elif not ref_usuario:
                # punto fijo amortiguado: R tiende al daño efectivo del propio set
                ctx.em_ref_fijo = round(math.sqrt(ctx.em_ref_fijo * max(ev["em"]["ofensivo"], ctx.em_ref_min())), -1)
            firma = (tuple(sorted(b.objetos.items())), tuple(sorted(b.caracteristicas.items())),
                     tuple(sorted((k, tuple(v)) for k, v in b.runas.items())), tuple(sorted(b.sublimaciones.items())),
                     b.epica, b.reliquia)
            historial.append({"iteracion": it + 1, "puntuacion": ev["puntuacion"], "estado": estado_txt,
                              "candidatos": self.info_poda["despues"], "variables": len(self.m.vars)})
            if mejor_ev is None or ev["puntuacion"] > mejor_ev["puntuacion"]:
                mejor, mejor_ev = b, ev
            if firma in vistos:
                break
            vistos.add(firma)
            # punto siguiente amortiguado (evita oscilar entre dos builds)
            p = {k_: (0.5 * p[k_] + 0.5 * v if it > 0 else v) for k_, v in ev["_punto"].items() if k_ in p}
        # todos los sets se comparan con la misma referencia final
        if builds:
            evs = [evaluar(b, pet, cat, ctx) for b in builds]
            i = max(range(len(evs)), key=lambda j: evs[j]["puntuacion"])
            mejor, mejor_ev = builds[i], evs[i]
        return {"estado": estado_txt, "build": mejor, "evaluacion": mejor_ev, "historial": historial,
                "tiempo": round(time.time() - t0, 2), "candidatos": getattr(self, "info_poda", {}),
                "arquetipo": self.arquetipo, "punto": p}


def ajustar_pergaminos(build: Build, cat: Catalogo, nivel_max_perg: int) -> None:
    """Si una sublimación supera su nivel máximo (p. ej. III + III con tope 4), baja los pergaminos
    al mínimo que mantiene el mismo nivel efectivo: misma puntuación, pergaminos más baratos."""
    por_estado: dict[int, list[str]] = defaultdict(list)
    for hueco, pid in build.sublimaciones.items():
        por_estado[cat.pergaminos[pid]["estado"]].append(hueco)
    for estado, huecos in por_estado.items():
        sb = cat.sublis[estado]
        disponibles = sorted(n for n in sb.pergaminos if n <= nivel_max_perg)
        total = sum(cat.pergaminos[build.sublimaciones[h]]["nivel"] for h in huecos)
        if total <= sb.nivel_max or not disponibles:
            continue
        restante = sb.nivel_max
        for h in sorted(huecos, key=lambda h: -cat.pergaminos[build.sublimaciones[h]]["nivel"]):
            # el menor pergamino que cubre lo que falta (o el mayor disponible si no llega)
            nv = next((n for n in disponibles if n >= restante), disponibles[-1]) if restante > 0 else disponibles[0]
            build.sublimaciones[h] = sb.pergaminos[nv]
            restante -= nv


def condicion_estatica_basica(ef: dict, ctx: Contexto) -> str | None:
    """Condiciones que se pueden descartar antes de construir el modelo (no dependen del equipo)."""
    el = ef.get("elementos")
    if el:
        op, n = el
        if (op == "min" and ctx.k < n) or (op == "max" and ctx.kd > n):
            return "elementos"
    for stat, op, val in ef.get("cond", []):
        if stat == "min_alcance" and ctx.pet.minimos.get("alcance", 0) > val:
            return "alcance"
    return None


def pulir(build: Build, pet: Peticion, cat: Catalogo, ctx: Contexto, ev: dict, p: dict, arquetipo: str,
          limite_s: float = 4.0) -> tuple[Build, dict, int]:
    """Búsqueda local con el evaluador exacto: prueba a cambiar cada pieza por los mejores
    candidatos de su hueco y acepta mejoras que respeten todas las reglas y mínimos."""
    t0 = time.time()
    pesos = pesos_lineales(ctx, p)
    cand, _ = candidatos(pet, cat, ctx, arquetipo, pesos, 12)
    mejoras = 0
    for _ in range(2):
        mejoro = False
        for hueco, _g, _ in C.HUECOS:
            if time.time() - t0 > limite_s or hueco in pet.fijar:
                continue
            grupo = "anillo" if hueco.startswith("anillo") else hueco
            for o in cand.get(grupo, []):
                if o["id"] == build.objetos.get(hueco):
                    continue
                nb = Build.desde_dict(build.dict())
                nb.objetos[hueco] = o["id"]
                if o["engarces"] <= 0 or grupo not in C.GRUPOS_CON_ENGARCES:
                    nb.runas.pop(hueco, None)
                    nb.sublimaciones.pop(hueco, None)
                if validar(nb, pet, cat):
                    continue
                nev = evaluar(nb, pet, cat, ctx)
                if minimos_incumplidos(pet, nev):
                    continue
                if ctx.bers_no_neg and nev["firmes"].get("dom_berserker", 0) < 0:
                    continue
                if nev["puntuacion"] > ev["puntuacion"] + 1e-6:
                    build, ev, mejoro = nb, nev, True
                    mejoras += 1
        if not mejoro:
            break
    return build, ev, mejoras


def probar_con_critico(r: dict, pet: Peticion, cat: Catalogo, arquetipo: str, topk: int | None, tiempo: float) -> dict:
    """Medida III (+20 % de daño crítico con <= 50 % de crítico) solo rinde con mucho crítico, y partiendo de poco
    la linealización no llega a ella: se queda en Constancia, Brutalidad, Manejo: Daga… Si el set no ha salido con
    Medida III, se resuelve otra vez con ella como única épica y se devuelve el mejor de los dos."""
    b = r["build"]
    medida = next((sb for sb in cat.sublis.values() if sb.nombre_fr == "Mesure III"), None)
    if (not b or not b.epica or arquetipo == "elemental" or medida is None or vetada(medida, pet)
            or cat.subli_de_pergamino(b.epica)[0] is medida):
        return r
    resto = [sb.nombre for sb in cat.sublis.values() if sb.tipo == "epica" and sb is not medida]
    otro = Optimizador(replace(pet, excluir_sublis=[*pet.excluir_sublis, *resto]), cat, arquetipo, topk)
    otro.ctx.em_ref_fijo = r["ctx"].em_ref_fijo
    r2 = otro.resolver(tiempo=tiempo)
    if not r2["build"]:
        return r
    ev2 = evaluar(r2["build"], pet, cat, r["ctx"])
    if ev2["puntuacion"] <= evaluar(b, pet, cat, r["ctx"])["puntuacion"] or minimos_incumplidos(pet, ev2):
        return r
    return {**r2, "evaluacion": ev2, "ctx": r["ctx"], "historial": r["historial"] + r2["historial"]}


def optimizar(pet: Peticion, cat: Catalogo, topk: int | None = TOPK) -> dict:
    """Resuelve cada arquetipo aplicable, pule el mejor con búsqueda local y valida."""
    t0 = time.time()
    arqs = ["estandar"]
    arq_pedido = getattr(pet, "arquetipo", "auto")
    if pet.opti and arq_pedido in ("auto", "elemental"):
        arqs = ["estandar", "elemental"] if arq_pedido == "auto" else ["elemental"]
        # clases que viven de melé/espalda/berserker: elemental puro solo si el usuario lo pide
        if arq_pedido == "auto" and not Contexto(pet, cat).prueba_elemental:
            arqs = ["estandar"]
    resultados = []
    p0 = None
    em_ref = pet.em_ref
    for a in arqs:
        opt = Optimizador(pet, cat, a, topk)
        opt.ctx.em_ref_fijo = em_ref
        # el modo opti arranca desde el punto del modo normal (mejor linealización)
        t_arq, turno = time.time(), pet.tiempo_max / len(arqs)
        r = opt.resolver(tiempo=turno, p0=p0)
        r["ctx"] = opt.ctx
        r = probar_con_critico(r, pet, cat, a, topk, max(3.0, turno - (time.time() - t_arq)))
        resultados.append(r)
        if r["evaluacion"] and p0 is None:
            p0 = r["punto"]
        em_ref = opt.ctx.em_ref_fijo
    validos = [r for r in resultados if r["evaluacion"]]
    if not validos:
        return {"estado": resultados[-1]["estado"], "build": None, "evaluacion": None,
                "historial": [h for r in resultados for h in r["historial"]],
                "tiempo": round(time.time() - t0, 2), "errores": [], "minimos": [],
                "arquetipos": [{"arquetipo": r["arquetipo"], "estado": r["estado"], "puntuacion": None} for r in resultados]}
    # comparación entre arquetipos con la referencia del primero (estándar)
    ctx_ref = validos[0]["ctx"]
    for r in validos[1:]:
        r["ctx"].em_ref_fijo = ctx_ref.em_ref_fijo
        r["evaluacion"] = evaluar(r["build"], pet, cat, r["ctx"])
    em_ref = ctx_ref.em_ref_fijo
    mejor = max(validos, key=lambda r: r["evaluacion"]["puntuacion"])
    build, ev, mejoras = pulir(mejor["build"], pet, cat, mejor["ctx"], mejor["evaluacion"], mejor["punto"], mejor["arquetipo"])
    res = {
        "estado": mejor["estado"], "build": build, "evaluacion": ev,
        "historial": [dict(h, arquetipo=r["arquetipo"]) for r in resultados for h in r["historial"]],
        "tiempo": round(time.time() - t0, 2), "candidatos": mejor["candidatos"],
        "arquetipo": mejor["arquetipo"], "arquetipo_nombre": ARQUETIPOS[mejor["arquetipo"]]["nombre"],
        "arquetipos": [{"arquetipo": r["arquetipo"], "nombre": ARQUETIPOS[r["arquetipo"]]["nombre"], "estado": r["estado"],
                        "puntuacion": r["evaluacion"]["puntuacion"] if r["evaluacion"] else None} for r in resultados],
        "mejoras_busqueda_local": mejoras, "punto": mejor["punto"], "em_ref": em_ref,
    }
    res["errores"] = validar(build, pet, cat)
    res["minimos"] = minimos_incumplidos(pet, ev)
    return res
