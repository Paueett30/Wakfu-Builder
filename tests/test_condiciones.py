"""Condiciones de equipo, perfil de clase, combates cortos y sublimaciones vetadas."""
import pytest

from fragua.datos import condiciones as K
from fragua.motor.evaluador import Contexto, evaluar
from fragua.motor.modelo import Build, Peticion
from fragua.motor.optimizador import Optimizador, optimizar, punto_inicial
from fragua.motor.validador import validar


def test_traducir_condiciones():
    assert K.traducir('GetCharacMax("WP") <= 4') == {"stat": "pw", "op": "<=", "valor": 4, "max": True}
    assert K.traducir('GetCharac("FEROCITY") > -10') == {"stat": "critico", "op": ">=", "valor": -9, "max": False}
    assert K.traducir("not HasAnotherSameEquipment()") == {"unico": True}
    assert K.traducir("HasSomethingWeird(3)") is None
    assert K.texto(K.traducir('GetCharacMax("WP") <= 4')) == "PW máx. ≤ 4"


def _sub(cat, nombre_fr):
    return next(s for s in cat.sublis.values() if s.nombre_fr == nombre_fr)


def test_perfil_beliade_y_combate_corto(cat):
    bel = Contexto(Peticion.desde_dict({"clase": "beliade", "nivel": 200}), cat)
    otra = Contexto(Peticion.desde_dict({"clase": "ocra", "nivel": 150}), cat)
    temporizacion, juicio, fuerza_bruta = _sub(cat, "Temporisation"), _sub(cat, "Jugement"), _sub(cat, "Puissance brute")
    assert bel.uptime(temporizacion.efecto) == 0            # el Belíade gasta PW cada turno
    assert bel.combate_corto and not otra.combate_corto     # automático: nivel >= 200
    assert bel.uptime(juicio.efecto) == pytest.approx(0.6 * 0.2)
    assert otra.uptime(juicio.efecto) == pytest.approx(0.6)
    assert bel.uptime(fuerza_bruta.efecto) == 1.0 and otra.uptime(fuerza_bruta.efecto) == pytest.approx(0.3)


def test_estragos_da_todos_los_dominios(cat):
    p = Peticion.desde_dict({"clase": "ocra", "nivel": 200, "opti": True})
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 200)
    b = Build(objetos={"casco": casco["id"]}, sublimaciones={"casco": _sub(cat, "Ravage").pergaminos[3]})
    f = evaluar(b, p, cat)["firmes"]
    for s in ("dom_melee", "dom_distancia", "dom_critico", "dom_espalda", "dom_berserker", "dom_cura"):
        assert f.get(s, 0) - casco["stats"].get(s, 0) == 30        # 5 % de 200 × nivel 3


def test_fuerza_bruta_limitada_a_nivel_2(cat):
    p = Peticion.desde_dict({"clase": "beliade", "nivel": 200, "opti": True})
    fb = _sub(cat, "Puissance brute")
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 200)
    capa = next(o for o in cat.por_grupo["capa"] if o["engarces"] > 0 and o["nivel"] == 200)
    b = Build(objetos={"casco": casco["id"], "capa": capa["id"]},
              sublimaciones={"casco": fb.pergaminos[max(fb.pergaminos)], "capa": fb.pergaminos[max(fb.pergaminos)]})
    s = next(x for x in evaluar(b, p, cat)["sublimaciones"] if x["estado"] == fb.estado)
    assert s["nivel"] == 2


def test_condicion_de_equipo_en_validador_y_optimizador(cat):
    """Botas con 'PW máx. <= 4': el validador las rechaza con más PW y el optimizador las evita."""
    botas = next(o for o in cat.por_grupo["botas"] if o["nombre"] == "Botas sombrías")
    original = botas.get("condiciones", [])
    botas["condiciones"] = [K.traducir('GetCharacMax("WP") <= 4')]
    try:
        p = Peticion.desde_dict({"clase": "beliade", "nivel": 200})
        err = validar(Build(objetos={"botas": botas["id"]}), p, cat)           # base: 6 PW > 4
        assert any("PW máx. ≤ 4" in e for e in err)
        # fijándolas, el optimizador tiene que bajar el PW máx. a <= 4 (hay objetos con PW negativo)
        pet = Peticion.desde_dict({"clase": "beliade", "nivel": 200, "fijar": {"botas": botas["id"]}})
        o = Optimizador(pet, cat, "estandar", 30)
        o.ctx.em_ref_fijo = 3000
        pt = punto_inicial(o.pet, o.ctx)
        o.construir(pt)
        o.objetivo(pt)
        assert o.m.s.Solve() == 0
        b = o.extraer()
        assert b.objetos["botas"] == botas["id"]
        assert evaluar(b, pet, cat)["ficha"]["pw"] <= 4
        assert validar(b, pet, cat) == []
        # y con un mínimo de 6 PW es imposible
        pet6 = Peticion.desde_dict({"clase": "beliade", "nivel": 200, "fijar": {"botas": botas["id"]}, "minimos": {"pw": 6}})
        o6 = Optimizador(pet6, cat, "estandar", 30)
        o6.ctx.em_ref_fijo = 3000
        o6.construir(pt)
        o6.objetivo(pt)
        assert o6.m.s.Solve() == 2          # INFEASIBLE
    finally:
        botas["condiciones"] = original


def test_sublimacion_vetada(cat):
    pet = Peticion.desde_dict({"clase": "yopuka", "nivel": 200, "estilo": "melee", "opti": True, "blancos": True,
                               "arquetipo": "estandar", "minimos": {"pa": 11}, "tiempo_max": 25,
                               "excluir_sublis": ["Emboscada", "Influjo"]})
    r = optimizar(pet, cat)
    nombres = {s["nombre"] for s in r["evaluacion"]["sublimaciones"]}
    assert "Emboscada" not in nombres and "Influjo" not in nombres
    assert r["errores"] == []
