"""Efectos de estados importados de la Wakfu Wiki."""
import pytest

from fragua.datos import efectos_wiki as W
from fragua.datos.wiki import parse_lua, texto_plano


def test_parse_lua():
    t = parse_lua("""return { [5] = { ['name'] = 'A', ['effects'] = { "x '1'", 'y' }, ['max_level'] = nil,
                     ['cumulative'] = true }, [7] = { name = "B", n = -2.5 } }""")
    assert t[5]["name"] == "A" and t[5]["effects"] == ["x '1'", "y"] and t[5]["max_level"] is None
    assert t[7] == {"name": "B", "n": -2.5}


def test_texto_plano():
    assert texto_plano("'''{{se|base=2|scale=2}}'''% Damage") == "2 (+2/nv)% Damage"
    assert texto_plano("{{se|base=2|scale=2}}% Damage", nivel=3) == "6% Damage"
    assert texto_plano("{{gui|arrow}} {{gui|ap}} 1 AP") == "→ 1 AP"
    assert texto_plano("{{se|base=-150|scale=75}} Res") == "-150 (+75/nv) Res"


def test_modelos_automaticos():
    amb = W.modelo_auto(["'''{{se|base=2|scale=2}}'''% Damage Inflicted on targets in close combat"], 6)
    assert amb["por_nivel"] == {"di_melee": 2.0} and not amb["parcial"]
    inf2 = W.modelo_auto(["At the start of combat, if secondary masteries are less than or equal to O:",
                          "→ 20% Damage inflicted", "→ 20% Heals performed"], None)
    assert inf2["fijo"] == {"di": 20.0, "curas": 20.0} and inf2["cond"] == [("secundarios", "<=", 0)]
    med = W.modelo_auto(["At the start of combat, if the state bearer has 40% Block or greater:",
                         "→ 10% Critical Hit", "→ 10% damage inflicted on critical hit"], None)
    assert med["cond"] == [("anticipacion", ">=", 40)] and med["fijo"] == {"critico": 10.0, "di_critico": 10.0}
    carn = W.modelo_auto(["When HP are above 90%:", "→ {{se|base=15|scale=15}}% of level in Elemental Mastery"], 6)
    assert carn["pct_nivel"] == {"dom_elem": 15.0} and carn["uptime"] == "hp90"
    assert W.modelo_auto(["Regains 1 AP on killing an enemy (2 activations per turn)"], 4) is None


def test_cobertura_sublimaciones(cat):
    r = cat.resumen()
    assert r["sublimaciones_con_texto"] >= 230          # 232 de la wiki + 2 de MethodWakfu
    assert r["sublimaciones_modeladas"] >= 95
    assert r["sublimaciones_wiki"] >= 5


def _valores(ef, L, nivel=200):
    out = {}
    for s, v in ef.get("por_nivel", {}).items():
        out[s] = out.get(s, 0) + v * L
    for s, v in ef.get("fijo", {}).items():
        out[s] = out.get(s, 0) + v
    for s, v in ef.get("pct_nivel", {}).items():
        out[s] = out.get(s, 0) + v / 100 * nivel * L
    for s, v in ef.get("pct_fijo", {}).items():
        out[s] = out.get(s, 0) + v / 100 * nivel
    return {k: round(v, 2) for k, v in out.items() if v}


# Discrepancias conocidas: el módulo de la wiki contradice a la tabla de la propia wiki y a MethodWakfu
CONFLICTOS_CONOCIDOS = {"Dévastation", "Carapace"}


def test_curadas_coinciden_con_wiki(cat):
    """Los valores curados a mano coinciden con los de la wiki en todo lo que ambos modelan."""
    estados = cat.estados_wiki
    comparadas = 0
    for sb in cat.sublis.values():
        if sb.fuente != "curada" or sb.nombre_fr in CONFLICTOS_CONOCIDOS or sb.estado not in estados:
            continue
        auto = W.modelo_auto(estados[sb.estado]["efectos"], estados[sb.estado].get("max_nivel"))
        if not auto or auto["parcial"]:
            continue
        comparadas += 1
        for L in (1, sb.nivel_max):
            assert _valores(sb.efecto, L) == _valores(auto, L), (sb.nombre, L)
        assert sorted(map(tuple, sb.efecto.get("cond", []))) == sorted(map(tuple, auto.get("cond", []))), sb.nombre
    assert comparadas >= 15


def test_efecto_especial_objeto(cat):
    emb = next(o for o in cat.objetos.values() if o["nombre"] == "Emblema del impuro V")
    assert emb["stats_estado_cond"]["di"] == pytest.approx(7.0)          # 10 % × uso 70 %
    assert emb["stats_estado_cond"]["res_elem"] == pytest.approx(-35.0)
    assert emb["especial"][0]["puntuado"]
    dofus = next(o for o in cat.objetos.values() if o["nombre"] == "Dofus Turquesa")
    assert dofus["especial"] and dofus["especial"][0]["texto"]           # texto aunque no puntúe
