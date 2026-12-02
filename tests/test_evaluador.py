"""Casos conocidos del evaluador exacto."""
import math

import pytest

from fragua.motor.evaluador import Contexto, em, evaluar
from fragua.motor.modelo import Build, Peticion
from fragua.reglas import constantes as C


def pet(**kw):
    base = {"clase": "ocra", "nivel": 200, "elementos": ["fuego", "tierra", "aire"], "rol": "dano",
            "estilo": "distancia", "prioridad": "equilibrado"}
    base.update(kw)
    return Peticion.desde_dict(base)


def test_build_vacio(cat):
    ev = evaluar(Build(), pet(), cat)
    assert ev["firmes"]["pa"] == 6 and ev["firmes"]["pm"] == 3 and ev["firmes"]["pw"] == 6
    assert ev["pv"] == C.pv_base(200)
    assert ev["supervivencia"] == pytest.approx(0, abs=1e-9)


def test_formula_em():
    assert em(0, 0, 0, 0, 0) == pytest.approx(0)
    assert em(100, 0, 0, 0, 0) == pytest.approx(100)          # dominio 100 -> daño x2
    assert em(100, 0, 50, 0, 0) == pytest.approx(200)         # x2 * 1.5 = x3
    assert em(0, 0, 0, 0, 1) == pytest.approx(25)            # siempre crítico: x1.25


def test_porcentaje_resistencia(cat):
    p = pet()
    b = Build(caracteristicas={"may_res": 1, "int_res": 10})   # 50 + 100 = 150 de resistencia
    ev = evaluar(b, p, cat)
    for e in C.ELEMENTOS:
        assert ev["elementos"][e]["res"] == 150
        assert ev["elementos"][e]["res_pct"] == pytest.approx((1 - 0.8 ** 1.5) * 100, abs=0.1)


def test_pv_con_porcentaje(cat):
    p = pet(nivel=100)
    b = Build(caracteristicas={"int_pv_pct": 10, "fue_pv": 5})
    ev = evaluar(b, p, cat)
    assert ev["pv"] == round((C.pv_base(100) + 100) * 1.4)


def test_objeto_multielemento(cat):
    o = next(o for o in cat.objetos.values() if o["multi_dom"] and o["multi_dom"][0][1] == 2 and not o["stats"].get("dom_elem"))
    v, n = o["multi_dom"][0]
    b = Build(objetos={o["grupo"] if o["grupo"] != "anillo" else "anillo1": o["id"]})
    ev3 = evaluar(b, pet(nivel=245, elementos=["fuego", "tierra", "aire"]), cat)
    ev1 = evaluar(b, pet(nivel=245, elementos=["fuego"]), cat)
    assert ev3["dominio_medio"] == round(v * 2 / 3)
    assert ev1["dominio_medio"] == v


def _pergamino(cat, nombre_fr, nivel):
    sb = next(s for s in cat.sublis.values() if s.nombre_fr == nombre_fr)
    return sb.pergaminos[nivel]


def test_sublimacion_acumula_con_tope(cat):
    """Influjo (Influence): +3 % crít. por nivel, máximo 6 -> III + III + III = 6 niveles = 18 %."""
    p = pet(nivel=245, opti=True)
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 245)
    capa = next(o for o in cat.por_grupo["capa"] if o["engarces"] > 0 and o["nivel"] == 245)
    botas = next(o for o in cat.por_grupo["botas"] if o["engarces"] > 0 and o["nivel"] == 245)
    pid = _pergamino(cat, "Influence", 3)
    b = Build(objetos={"casco": casco["id"], "capa": capa["id"], "botas": botas["id"]},
              sublimaciones={"casco": pid, "capa": pid, "botas": pid})
    ev = evaluar(b, p, cat)
    s = next(s for s in ev["sublimaciones"] if s["nombre"].startswith("Influjo"))
    assert s["nivel_acumulado"] == 9 and s["nivel"] == 6
    base_crit = sum(o["stats"].get("critico", 0) for o in (casco, capa, botas))
    assert ev["firmes"]["critico"] == pytest.approx(base_crit + 18)


def test_condicion_incumplida_desactiva(cat):
    """Neutralidad exige dominios secundarios <= 0: con dominio de melé no se activa."""
    p = pet(nivel=245, opti=True)
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 245)
    pid = _pergamino(cat, "Neutralité", 1)
    b = Build(objetos={"casco": casco["id"]}, sublimaciones={"casco": pid}, caracteristicas={"fue_melee": 5})
    ev = evaluar(b, p, cat)
    s = next(s for s in ev["sublimaciones"] if s["estado"] == next(x.estado for x in cat.sublis.values() if x.nombre_fr == "Neutralité"))
    assert s["activa"] is False and "no se cumple" in s["motivo"]
    b2 = Build(objetos={"casco": casco["id"]}, sublimaciones={"casco": pid})
    ev2 = evaluar(b2, p, cat)
    tiene_sec = any(casco["stats"].get(k, 0) > 0 for k in C.SECUNDARIOS)
    s2 = next(s for s in ev2["sublimaciones"] if s["estado"] == s["estado"])
    assert s2["activa"] is (not tiene_sec)


def test_runas_suman(cat):
    p = pet(nivel=245, opti=True)
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 245)
    b0 = Build(objetos={"casco": casco["id"]})
    b1 = Build(objetos={"casco": casco["id"]}, runas={"casco": ["dom_melee"] * 4})
    d = evaluar(b1, p, cat)["firmes"].get("dom_melee", 0) - evaluar(b0, p, cat)["firmes"].get("dom_melee", 0)
    assert d == 4 * 66


def test_supervivencia_lineal_en_resistencia(cat):
    """-ln(1-%res) es lineal en la resistencia plana: 100 de res = ln(1,25)."""
    p = pet(nivel=150)
    ctx = Contexto(p, cat)
    e0 = evaluar(Build(), p, cat, ctx)
    e1 = evaluar(Build(caracteristicas={"int_res": 10}), p, cat, ctx)
    assert e1["supervivencia"] - e0["supervivencia"] == pytest.approx(math.log(1.25), abs=2e-4)


def test_secundarios_cuenta_cada_uno_no_la_suma(cat):
    """Regresión (build 'beliade 200 opti'): +melé compensada con −berserker suma 0, pero en el juego
    'dominios secundarios <= 0' exige que CADA uno sea <= 0, así que Neutralidad NO se activa."""
    p = pet(nivel=245, opti=True)
    capa = next(o for o in cat.por_grupo["capa"] if o["nombre"] == "Capa Ylar")                 # +228 melé
    cint = next(o for o in cat.por_grupo["cinturon"] if o["nombre"] == "Cinturón de las sombras")  # −430 berserker
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and not any(
        o["stats"].get(s, 0) for s in C.SECUNDARIOS) and o["nivel"] >= 200)
    pid = _pergamino(cat, "Neutralité", 1)
    b = Build(objetos={"capa": capa["id"], "cinturon": cint["id"], "casco": casco["id"]}, sublimaciones={"casco": pid})
    ev = evaluar(b, p, cat)
    assert sum(ev["firmes"].get(s, 0) for s in C.SECUNDARIOS) <= 0          # la suma sí sería <= 0
    s = next(s for s in ev["sublimaciones"] if s["nombre"].startswith("Neutralidad"))
    assert s["activa"] is False and "secundarios" in s["motivo"]
