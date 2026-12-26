"""Perfiles por clase: no a todas les conviene lo mismo."""
import pytest

from fragua.motor.evaluador import Contexto, evaluar, repartir
from fragua.motor.modelo import Build, Peticion
from fragua.motor.optimizador import optimizar
from fragua.reglas import constantes as C

SACRO = {"clase": "sacrogrito", "nivel": 200, "rol": "dano", "estilo": "melee", "opti": True, "blancos": True,
         "minimos": {"pa": 11, "pm": 5, "res_pct": 80}, "tiempo_max": 40}
HIPER = {"clase": "hipermago", "nivel": 200, "elementos": list(C.ELEMENTOS),
         "rol": "dano", "estilo": "distancia", "minimos": {"pa": 11}, "tiempo_max": 15}


def test_perfiles_bien_formados():
    from fragua.reglas import perfiles as P
    for clase, p in C.PERFIL_CLASE.items():
        assert clase in C.CLASES and p["nota"]
        assert p.get("estilo", "melee") in P.ESTILOS
        assert set(p.get("uso_berserker", {})) <= set(P.ROLES)
        assert set(p.get("uso_espalda", {})) <= set(P.MODOS)


@pytest.mark.parametrize("prioridad", ["dano", "equilibrado"])
def test_sacrogrito_de_dano_usa_berserker(cat, prioridad):
    """Regresión: salía con 20 de voluntad, sin berserker e incluso con berserker negativo."""
    pet = Peticion.desde_dict(dict(SACRO, prioridad=prioridad))
    r = optimizar(pet, cat)
    f = r["evaluacion"]["firmes"]
    assert r["errores"] == [] and r["minimos"] == []
    assert f.get("dom_berserker", 0) > 300
    assert r["build"].caracteristicas.get("agi_voluntad", 0) == 0


def test_berserker_negativo_fijado_a_mano_se_tolera(cat):
    """Si el propio usuario fija piezas con berserker negativo, hay set igualmente."""
    peor = {g: min((o for o in cat.por_grupo[g] if o["nivel"] <= 200 and not o["oculto"] and not o["condiciones"]
                    and not o["reliquia"] and not o["epico"]), key=lambda o: o["stats"].get("dom_berserker", 0))
            for g in ("cinturon", "capa", "botas", "casco", "hombreras", "coraza")}
    pet = Peticion.desde_dict({"clase": "sacrogrito", "nivel": 200, "tiempo_max": 12,
                               "fijar": {g: o["id"] for g, o in peor.items()}})
    assert optimizar(pet, cat)["build"] is not None


def test_vida_alta_y_berserker_se_excluyen(cat):
    sacro = Contexto(Peticion.desde_dict({"clase": "sacrogrito", "nivel": 200}), cat)
    yopuka = Contexto(Peticion.desde_dict({"clase": "yopuka", "nivel": 200}), cat)
    assert sacro.uptime({"uptime": "berserker"}) == pytest.approx(0.9)
    assert sacro.uptime({"uptime": "hp90"}) == pytest.approx(0.1)
    assert yopuka.uptime({"uptime": "hp90"}) == 1.0


def test_perfil_se_puede_desactivar_y_lo_manual_manda(cat):
    def u(**kw):
        return Contexto(Peticion.desde_dict({"clase": "sacrogrito", "nivel": 200, **kw}), cat).u_bers
    assert u() == 0.9
    assert u(rol="tanque") == 0.3
    assert u(perfil_clase=False) == 0.1
    assert u(uso_berserker=0.2) == 0.2


def test_hipermago_cuenta_el_elemento_mas_alto(cat):
    o = next(o for o in cat.por_grupo["casco"] if o["nivel"] <= 200 and [n for _, n in o["multi_dom"]] == [2]
             and not any(s.startswith("dom_") for s in o["stats"]))
    v = o["multi_dom"][0][0]
    b = Build(objetos={"casco": o["id"]})
    con = evaluar(b, Peticion.desde_dict(HIPER), cat)
    sin = evaluar(b, Peticion.desde_dict(dict(HIPER, perfil_clase=False)), cat)
    assert con["dominio_medio"] == round(v * 1.2)      # entero en un elemento, +20 % de Corazón de Luz
    assert sin["dominio_medio"] == round(v * 2 / 4)    # media de los 4 elementos
    assert con["elemento_principal"] and sin["elemento_principal"] is None
    assert con["elementos"][con["elemento_principal"]]["dominio"] == v


def test_reparto_con_elemento_principal():
    base = {e: 0.0 for e in C.ELEMENTOS}
    dom, asig = repartir([(100, 2, "a"), (90, 2, "b"), (80, 1, "c")], base, list(C.ELEMENTOS), "agua")
    assert dom["agua"] == 270 and all("agua" in v for v in asig.values())


def test_hipermago_saca_mas_dominio_en_un_elemento(cat):
    def maximo(**kw):
        r = optimizar(Peticion.desde_dict(dict(HIPER, prioridad="dano", **kw)), cat)
        assert r["errores"] == [] and r["minimos"] == []
        return max(x["dominio"] for x in r["evaluacion"]["elementos"].values())
    assert maximo() > maximo(perfil_clase=False)


def test_elemental_puro_solo_si_se_pide(cat):
    def c(clase, **kw):
        return Contexto(Peticion.desde_dict({"clase": clase, "nivel": 200, **kw}), cat).prueba_elemental
    assert not c("sram") and not c("yopuka") and not c("sacrogrito")
    assert c("beliade") and c("hipermago") and c("sacrogrito", rol="tanque") and c("sram", perfil_clase=False)
    pet = Peticion.desde_dict({"clase": "sram", "nivel": 110, "elementos": ["agua"], "opti": True,
                               "arquetipo": "elemental", "tiempo_max": 12})
    assert optimizar(pet, cat)["arquetipo"] == "elemental"      # a mano se respeta


def test_tymador_suma_mele_y_distancia(cat):
    """Huidizo: melé -> distancia; Ruin: distancia -> melé (Wiki, estados 7916 y 7917)."""
    b = Build(caracteristicas={"fue_melee": 20, "fue_dist": 10})
    def estilo(**kw):
        return evaluar(b, Peticion.desde_dict({"clase": "tymador", "nivel": 200, "estilo": "ambos", **kw}), cat)["dominio_estilo"]
    assert estilo() == 240
    assert estilo(perfil_clase=False) == 120


def test_bombas_del_tymador_son_dano_indirecto(cat):
    """Consejo de jugador + guía de MethodWakfu: las bombas hacen daño indirecto, Ruina debe contar."""
    def u(**kw):
        return Contexto(Peticion.desde_dict({"clase": "tymador", "nivel": 200, **kw}), cat).u_ind
    assert u() == 0.7
    assert u(uso_indirecto=0) == 0          # lo que escribe el usuario manda
    assert u(perfil_clase=False) == 0 == u(clase="yopuka")
    r = optimizar(Peticion.desde_dict({"clase": "tymador", "nivel": 200, "estilo": "ambos", "opti": True, "blancos": True,
                                       "prioridad": "dano", "minimos": {"pa": 11, "pm": 5}, "tiempo_max": 30}), cat)
    assert r["errores"] == [] and r["minimos"] == []
    assert r["evaluacion"]["firmes"].get("indirecto", 0) >= 15
    assert "Ruina" in {s["nombre"] for s in r["evaluacion"]["sublimaciones"] if s["activa"]}


def test_elementalismo_exige_dominios_iguales(cat):
    sb = next(s for s in cat.sublis.values() if s.nombre_fr == "Elémentalisme")
    pid = sb.pergaminos[1]
    libres = [o for o in cat.por_grupo["casco"] if o["nivel"] <= 200 and not o["condiciones"] and not o["epico"]]
    igual = next(o for o in libres if not o["multi_dom"] and o["stats"].get("dom_elem", 0) > 0)
    desigual = next(o for o in libres if o["multi_dom"])
    epico = next(o for o in cat.por_grupo["capa"] if o["epico"] and o["nivel"] <= 200 and not o["multi_dom"]
                 and not any(f"dom_{e}" in o["stats"] for e in C.ELEMENTOS))
    pet = Peticion.desde_dict({"clase": "yopuka", "nivel": 200, "opti": True})
    for casco, activa in ((igual, True), (desigual, False)):
        ev = evaluar(Build(objetos={"casco": casco["id"], "capa": epico["id"]}, epica=pid), pet, cat)
        assert next(s for s in ev["sublimaciones"] if s["estado"] == sb.estado)["activa"] is activa


def test_teoria_de_la_materia_tambien_resta_curas(cat):
    """Texto oficial: «-50% Damage and Heals». A un curandero no le sale a cuenta."""
    sb = next(s for s in cat.sublis.values() if s.nombre_fr == "Théorie de la matière")
    assert sb.efecto["fijo"]["curas"] == -50 == sb.efecto["fijo"]["di"]


def test_placaje_y_esquiva_tienen_tope(cat):
    """Sin tope, un Belíade 200 de daño salía con 2.665 de placaje y un 25 % menos de daño."""
    base = {"clase": "beliade", "nivel": 200, "elementos": list(C.ELEMENTOS), "rol": "hibrido", "estilo": "melee",
            "prioridad": "dano", "opti": True, "blancos": True, "arquetipo": "elemental",
            "minimos": {"pa": 11, "pm": 5, "pw": 6, "res_pct": 80}, "tiempo_max": 40}
    normal, tanque = (Contexto(Peticion.desde_dict({**base, "rol": r}), cat).tope_util for r in ("hibrido", "tanque"))
    assert (normal["placaje"], normal["esquiva"]) == (340, 680) and (tanque["placaje"], tanque["esquiva"]) == (900, 1260)
    r = optimizar(Peticion.desde_dict(base), cat)
    ev = r["evaluacion"]
    assert r["errores"] == [] and r["minimos"] == []
    assert ev["firmes"].get("placaje", 0) < 1200
    util = ev["utilidades"]
    assert util.get("placaje", 0) + util.get("esquiva", 0) < 0.15 * ev["em"]["ref"]
    assert ev["em"]["dano"] > 7600      # sin tope: 7058


def test_se_proponen_sublimaciones_con_condicion_de_maximo(cat):
    """Antes el arquetipo estándar las descartaba todas y el hueco épico podía quedarse vacío."""
    base = {"clase": "sacrogrito", "nivel": 65, "elementos": ["fuego", "tierra", "aire"], "rol": "dano", "estilo": "melee",
            "prioridad": "dano", "opti": True, "blancos": True, "minimos": {"pa": 12, "pm": 5, "pw": 6}, "tiempo_max": 30,
            "fijar": {"anillo1": 9723, "anillo2": 21692}}
    def forja(**k):
        r = optimizar(Peticion.desde_dict({**base, **k}), cat)
        assert r["errores"] == [] and r["minimos"] == []
        assert {9723, 21692} <= set(r["build"].objetos.values())
        return r, cat.subli_de_pergamino(r["build"].epica)[0].nombre
    r, epica = forja()
    assert epica == "Constancia" and r["evaluacion"]["firmes"]["critico"] <= 10
    r, epica = forja(excluir_sublis=["Constancia"])
    assert epica == "Medida III" and 25 < r["evaluacion"]["firmes"]["critico"] <= 50


def test_mele_y_distancia_llegan_a_40():
    """Wakfuli y sus builds públicas: 40 puntos de máximo, no 20."""
    assert C.CARACTERISTICAS["fue_melee"][3] == 40 == C.CARACTERISTICAS["fue_dist"][3]


def test_fuerza_bruta_quita_los_pw_siempre(cat):
    """Los daños cuentan en parte si la clase no gasta PW, pero los PW máximos se pierden enteros."""
    fb = next(s for s in cat.sublis.values() if s.nombre_fr == "Puissance brute")
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 200 and not o["stats"].get("pw"))
    b = Build(objetos={"casco": casco["id"]}, sublimaciones={"casco": fb.pergaminos[2]})
    e = evaluar(b, Peticion.desde_dict({"clase": "sacrogrito", "nivel": 200, "opti": True}), cat)
    assert e["firmes"]["pw"] == C.BASE["pw"] - 2 and not e["condicionales"].get("pw")
    assert 0 < e["condicionales"]["di"] < 12
