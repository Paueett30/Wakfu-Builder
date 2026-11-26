"""Integridad de los datos normalizados y de las constantes verificadas."""
from fragua.datos.parser import limpiar_nombre
from fragua.reglas import constantes as C


def test_catalogo_basico(cat):
    r = cat.resumen()
    assert r["objetos"] > 7000
    assert r["sublimaciones"] > 150
    assert r["sublimaciones_modeladas"] >= 60
    assert len(cat.runas) == 15            # 17 runas, 2 sin acción conocida
    for g in C.GRUPOS_EQUIPABLES:
        assert cat.por_grupo.get(g), f"sin objetos en {g}"


def test_campos_objetos(cat):
    for o in cat.objetos.values():
        assert o["grupo"] in C.GRUPOS_EQUIPABLES
        assert 0 <= o["rareza"] <= 7
        assert o["nombre"]
        for s in o["stats"]:
            assert s in C.STATS, s
        for v, n in o["multi_dom"] + o["multi_res"]:
            assert 1 <= n <= 4


def test_reliquias_y_epicos_coherentes(cat):
    rel = [o for o in cat.objetos.values() if o["reliquia"]]
    epi = [o for o in cat.objetos.values() if o["epico"]]
    assert rel and epi
    assert sum(o["rareza"] == 5 for o in rel) / len(rel) > 0.95
    assert sum(o["rareza"] == 7 for o in epi) / len(epi) > 0.95


def test_dos_manos_bloquean_segunda(cat):
    dos = [o for o in cat.por_grupo["arma"] if o["dos_manos"]]
    assert dos and all(o["grupo"] == "arma" for o in dos)
    assert not any(o["dos_manos"] for o in cat.por_grupo["segunda_mano"])


def test_runas_valores_verificados(cat):
    """Valores comprobados contra builds reales (Wakfuli) a niveles de runa 8 y 11."""
    r = cat.runa_por_stat
    assert r["dom_melee"].valor(11, "botas") == 33
    assert r["dom_melee"].valor(11, "casco") == 66          # doble en casco
    assert r["dom_melee"].valor(8, "casco") == 38
    assert r["dom_elem"].valor(8, "coraza") == 26
    assert r["dom_elem"].valor(11, "botas") == 22
    assert r["iniciativa"].valor(8, "amuleto") == 52
    assert r["res_agua"].valor(8, "coraza") == 40
    assert r["pv"].valor(11, "arma") == 176
    assert r["esquiva"].valor(11, "anillo") == 132
    assert cat.nivel_runa(245) == 11 and cat.nivel_runa(155) == 8 and cat.nivel_runa(35) == 1


def test_colores_runas(cat):
    r = cat.runa_por_stat
    assert r["dom_melee"].color == 1 and r["res_tierra"].color == 1          # rojo
    assert r["dom_critico"].color == 2 and r["esquiva"].color == 2           # verde
    assert r["dom_elem"].color == 3 and r["pv"].color == 3                   # azul


def test_sublimaciones_parseadas(cat):
    inf = next(s for s in cat.sublis.values() if s.nombre_fr == "Influence")
    assert inf.tipo == "clasica" and inf.nivel_max == 6 and inf.patron == [2, 3, 2]
    assert set(inf.pergaminos) == {1, 2, 3}
    assert inf.modelada
    assert any(s.tipo == "epica" for s in cat.sublis.values())
    assert any(s.tipo == "reliquia" for s in cat.sublis.values())


def test_puntos_por_rama():
    assert C.puntos_por_rama(80) == {"inteligencia": 20, "fuerza": 20, "agilidad": 20, "suerte": 19, "mayor": 2}
    p = C.puntos_por_rama(245)
    assert p["mayor"] == 5 and sum(v for k, v in p.items() if k != "mayor") == 244
    assert C.puntos_por_rama(1)["inteligencia"] == 0


def test_clases():
    assert len(C.CLASES) == 19
    assert C.CLASES["beliade"][1] == ("fuego", "agua", "tierra", "aire")
    assert C.CLASES["ocra"][1] == ("fuego", "tierra", "aire")


def test_limpiar_nombre():
    assert limpiar_nombre("Hacha{[~1]?s:} (Dos manos)") == "Hacha (Dos manos)"
    assert limpiar_nombre("Bast{[~1]?ones:ón} (Una mano)") == "Bastón (Una mano)"
