"""El optimizador nunca genera sets que violen reglas o mínimos, y la poda no pierde el óptimo."""
import pytest

from fragua.motor.modelo import Peticion
from fragua.motor.optimizador import Optimizador, optimizar
from fragua.motor.validador import minimos_incumplidos, validar
from fragua.reglas import constantes as C

ESCENARIOS = [
    {"clase": "yopuka", "nivel": 245, "rol": "dano", "estilo": "melee", "minimos": {"pa": 12, "pm": 5}},
    {"clase": "ocra", "nivel": 200, "rol": "dano", "estilo": "distancia", "prioridad": "dano", "minimos": {"pa": 11, "alcance": 2}},
    {"clase": "aniripsa", "nivel": 140, "rol": "cura", "estilo": "distancia", "prioridad": "aguante", "minimos": {"pa": 10, "pw": 8}},
    {"clase": "beliade", "nivel": 80, "rol": "hibrido", "estilo": "melee", "prioridad": "dano", "minimos": {"pa": 8}},
    {"clase": "feca", "nivel": 110, "rol": "tanque", "estilo": "ambos", "modo": "pvp", "elementos": ["agua"]},
    {"clase": "sram", "nivel": 50, "rol": "dano", "estilo": "melee", "modo": "pvp", "minimos": {"pm": 4}},
    {"clase": "osamodas", "nivel": 20, "rol": "soporte", "estilo": "distancia"},
]


def comprobar(r, pet, cat):
    assert r["build"] is not None, r["estado"]
    assert r["errores"] == [], r["errores"]
    assert r["minimos"] == [], r["minimos"]
    assert validar(r["build"], pet, cat) == []
    assert minimos_incumplidos(pet, r["evaluacion"]) == []
    for oid in r["build"].objetos.values():
        assert cat.objetos[oid]["nivel"] <= pet.nivel


@pytest.mark.parametrize("esc", ESCENARIOS, ids=lambda e: f"{e['clase']}-{e['nivel']}-{e['rol']}")
def test_modo_normal(cat, esc):
    pet = Peticion.desde_dict(dict(esc, tiempo_max=12))
    r = optimizar(pet, cat)
    comprobar(r, pet, cat)
    assert r["build"].runas == {} and r["build"].sublimaciones == {}


@pytest.mark.parametrize("esc", [ESCENARIOS[0], ESCENARIOS[1], ESCENARIOS[3]], ids=lambda e: f"opti-{e['clase']}-{e['nivel']}")
def test_modo_opti(cat, esc):
    pet = Peticion.desde_dict(dict(esc, opti=True, tiempo_max=30))
    r = optimizar(pet, cat)
    comprobar(r, pet, cat)
    b = r["build"]
    assert b.runas, "el modo opti debe poner runas"
    for hueco, runas in b.runas.items():
        assert len(runas) <= 4
        g = "anillo" if hueco.startswith("anillo") else hueco
        assert g in C.GRUPOS_CON_ENGARCES
    # el set opti debe puntuar al menos como el normal evaluado con la misma referencia
    pet_n = Peticion.desde_dict(dict(esc, tiempo_max=12, em_ref=r["em_ref"]))
    rn = optimizar(pet_n, cat)
    assert r["evaluacion"]["puntuacion"] >= rn["evaluacion"]["puntuacion"] - 1


def test_opti_con_blancos_no_peor(cat):
    base = dict(ESCENARIOS[0], opti=True, tiempo_max=30)
    r1 = optimizar(Peticion.desde_dict(base), cat)
    r2 = optimizar(Peticion.desde_dict(dict(base, blancos=True, em_ref=r1["em_ref"])), cat)
    comprobar(r2, Peticion.desde_dict(dict(base, blancos=True)), cat)
    assert r2["evaluacion"]["puntuacion"] >= r1["evaluacion"]["puntuacion"] - 1


def test_imposible(cat):
    pet = Peticion.desde_dict({"clase": "ocra", "nivel": 20, "minimos": {"pa": 15}, "tiempo_max": 5})
    r = optimizar(pet, cat)
    assert r["build"] is None


def test_fijar_y_excluir(cat):
    casco = next(o for o in cat.por_grupo["casco"] if o["nivel"] == 200 and not o["reliquia"] and not o["epico"])
    pet = Peticion.desde_dict({"clase": "ocra", "nivel": 200, "fijar": {"casco": casco["id"]}, "tiempo_max": 10})
    r = optimizar(pet, cat)
    assert r["build"].objetos["casco"] == casco["id"]
    otro = r["build"].objetos["capa"]
    pet2 = Peticion.desde_dict({"clase": "ocra", "nivel": 200, "excluir": [otro], "tiempo_max": 10})
    r2 = optimizar(pet2, cat)
    assert otro not in r2["build"].objetos.values()
    comprobar(r2, pet2, cat)


def test_sin_reliquias_ni_epicos(cat):
    pet = Peticion.desde_dict({"clase": "ocra", "nivel": 200, "permitir_reliquia": False, "permitir_epico": False, "tiempo_max": 10})
    r = optimizar(pet, cat)
    comprobar(r, pet, cat)
    assert not any(cat.objetos[i]["reliquia"] or cat.objetos[i]["epico"] for i in r["build"].objetos.values())


def test_poda_topk_no_pierde_optimo(cat):
    """Con la misma linealización, el MIP sobre TODOS los candidatos (solo poda por dominancia, que es
    exacta) y el MIP con el recorte top-K dan el mismo valor objetivo."""
    pet = Peticion.desde_dict({"clase": "yopuka", "nivel": 155, "estilo": "melee", "minimos": {"pa": 10}, "tiempo_max": 60})
    valores = []
    for topk in (None, 30):
        o = Optimizador(pet, cat, "estandar", topk)
        o.ctx.em_ref_fijo = 3000
        from fragua.motor.optimizador import punto_inicial
        p = punto_inicial(pet, o.ctx)
        o.construir(p)
        o.objetivo(p)
        o.m.s.SetTimeLimit(60000)
        assert o.m.s.Solve() == 0
        valores.append(o.m.s.Objective().Value())
    assert valores[1] == pytest.approx(valores[0], rel=1e-6)


def test_elemental_puro_cada_secundario_menor_o_igual_cero(cat):
    pet = Peticion.desde_dict({"clase": "beliade", "nivel": 200, "rol": "hibrido", "estilo": "melee",
                               "elementos": ["fuego", "agua", "tierra", "aire"], "opti": True, "blancos": True,
                               "arquetipo": "elemental", "minimos": {"pa": 11}, "tiempo_max": 30})
    r = optimizar(pet, cat)
    comprobar(r, pet, cat)
    f = r["evaluacion"]["firmes"]
    for s in C.SECUNDARIOS:
        assert f.get(s, 0) <= 1e-6, (s, f.get(s))
    for sub in r["evaluacion"]["sublimaciones"]:
        if sub["modelada"]:
            assert sub["activa"], (sub["nombre"], sub["motivo"])
