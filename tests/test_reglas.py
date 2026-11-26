"""El validador debe detectar cada violación de las reglas del juego."""
from fragua.motor.modelo import Build, Peticion
from fragua.motor.validador import validar


def pet(**kw):
    d = {"clase": "yopuka", "nivel": 245, "elementos": ["fuego"]}
    d.update(kw)
    return Peticion.desde_dict(d)


def obj(cat, grupo, **cond):
    for o in cat.por_grupo[grupo]:
        if all(o.get(k) == v for k, v in cond.items()):
            return o
    raise LookupError(cond)


def test_build_valido(cat):
    casco = obj(cat, "casco", nivel=245)
    assert validar(Build(objetos={"casco": casco["id"]}), pet(), cat) == []


def test_dos_reliquias(cat):
    r1 = obj(cat, "casco", reliquia=True)
    r2 = obj(cat, "capa", reliquia=True)
    err = validar(Build(objetos={"casco": r1["id"], "capa": r2["id"]}), pet(), cat)
    assert any("reliquia" in e for e in err)


def test_dos_epicos(cat):
    e1 = obj(cat, "casco", epico=True)
    e2 = obj(cat, "botas", epico=True)
    err = validar(Build(objetos={"casco": e1["id"], "botas": e2["id"]}), pet(), cat)
    assert any("épico" in e for e in err)


def test_anillos_iguales(cat):
    a = obj(cat, "anillo", nivel=245)
    err = validar(Build(objetos={"anillo1": a["id"], "anillo2": a["id"]}), pet(), cat)
    assert any("anillos iguales" in e for e in err)
    # misma familia en otra rareza también cuenta como igual
    otro = next((o for o in cat.por_grupo["anillo"] if o["nombre_fr"] == a["nombre_fr"] and o["id"] != a["id"]), None)
    if otro:
        err = validar(Build(objetos={"anillo1": a["id"], "anillo2": otro["id"]}), pet(), cat)
        assert any("anillos iguales" in e for e in err)


def test_dos_manos_con_segunda(cat):
    arma = obj(cat, "arma", dos_manos=True)
    seg = cat.por_grupo["segunda_mano"][0]
    err = validar(Build(objetos={"arma": arma["id"], "segunda_mano": seg["id"]}), pet(), cat)
    assert any("dos manos" in e for e in err)


def test_nivel_excesivo(cat):
    casco = obj(cat, "casco", nivel=245)
    err = validar(Build(objetos={"casco": casco["id"]}), pet(nivel=100), cat)
    assert any("nivel" in e for e in err)


def test_hueco_equivocado(cat):
    casco = obj(cat, "casco", nivel=245)
    assert validar(Build(objetos={"botas": casco["id"]}), pet(), cat)


def test_caracteristicas(cat):
    assert any("máximo" in e for e in validar(Build(caracteristicas={"sue_critico": 25}), pet(), cat))
    assert any("Rama" in e for e in validar(Build(caracteristicas={"fue_dom": 70}), pet(), cat))
    assert any("Rama" in e for e in validar(Build(caracteristicas={"may_pa": 1, "may_pm": 1}), pet(nivel=30), cat))


def test_runas_en_emblema(cat):
    emb = obj(cat, "accesorio", nivel=245)
    err = validar(Build(objetos={"accesorio": emb["id"]}, runas={"accesorio": ["dom_elem"]}), pet(), cat)
    assert any("engarces" in e for e in err)


def test_patron_sublimacion(cat):
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 245)
    sb = next(s for s in cat.sublis.values() if s.nombre_fr == "Influence")   # verde-azul-verde
    pid = sb.pergaminos[3]
    malo = Build(objetos={"casco": casco["id"]}, runas={"casco": ["dom_melee"] * 4}, sublimaciones={"casco": pid})
    assert any("patrón" in e for e in validar(malo, pet(opti=True), cat))
    bueno = Build(objetos={"casco": casco["id"]}, runas={"casco": ["dom_critico", "dom_elem", "dom_critico", "dom_melee"]},
                  sublimaciones={"casco": pid})
    assert validar(bueno, pet(opti=True), cat) == []
    assert validar(malo, pet(opti=True, blancos=True), cat) == []          # con blancos vale cualquiera


def test_sublimacion_epica_sin_epico(cat):
    sb = next(s for s in cat.sublis.values() if s.tipo == "epica")
    err = validar(Build(epica=sb.pergaminos[max(sb.pergaminos)]), pet(), cat)
    assert any("sin objeto" in e for e in err)


def test_ajustar_pergaminos_sin_desperdicio(cat):
    from fragua.motor.optimizador import ajustar_pergaminos
    sb = next(s for s in cat.sublis.values() if s.nombre_fr == "Neutralité")      # tope 4
    casco = next(o for o in cat.por_grupo["casco"] if o["engarces"] > 0 and o["nivel"] == 245)
    capa = next(o for o in cat.por_grupo["capa"] if o["engarces"] > 0 and o["nivel"] == 245)
    b = Build(objetos={"casco": casco["id"], "capa": capa["id"]},
              sublimaciones={"casco": sb.pergaminos[3], "capa": sb.pergaminos[3]})
    ajustar_pergaminos(b, cat, 3)
    niveles = sorted(cat.pergaminos[p]["nivel"] for p in b.sublimaciones.values())
    assert niveles == [1, 3]
