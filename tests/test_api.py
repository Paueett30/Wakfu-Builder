from fastapi.testclient import TestClient

from fragua.api.servidor import app

cliente = TestClient(app)


def test_meta():
    r = cliente.get("/api/meta")
    assert r.status_code == 200
    d = r.json()
    assert len(d["clases"]) == 19 and d["version"]


def test_optimizar_y_evaluar():
    pet = {"clase": "ocra", "nivel": 80, "estilo": "distancia", "minimos": {"pa": 8}, "tiempo_max": 8}
    r = cliente.post("/api/optimizar", json=pet)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["errores"] == [] and d["minimos"] == []
    assert any(h["objeto"] for h in d["huecos"])
    assert all(h["explicacion"]["texto"].startswith("Destaca por") for h in d["huecos"] if h["objeto"])
    # reevaluar el mismo build da la misma puntuación
    r2 = cliente.post("/api/evaluar", json={"peticion": dict(pet, em_ref=d["em_ref"]), "build": d["build"], "explicar": False})
    assert r2.status_code == 200
    assert abs(r2.json()["evaluacion"]["puntuacion"] - d["evaluacion"]["puntuacion"]) < 0.5


def test_imposible_422():
    r = cliente.post("/api/optimizar", json={"clase": "ocra", "nivel": 20, "minimos": {"pa": 16}, "tiempo_max": 4})
    assert r.status_code == 422 and "error" in r.json()


def test_buscar_objetos_y_comparar():
    r = cliente.get("/api/objetos", params={"q": "jalato", "limite": 5})
    assert r.status_code == 200 and r.json()["objetos"]
    ids = [o["id"] for o in r.json()["objetos"][:2]]
    r2 = cliente.post("/api/comparar", json={"peticion": {"clase": "ocra", "nivel": 50}, "build": {}, "ids": ids})
    assert r2.status_code == 200 and len(r2.json()["objetos"]) == 2


def test_optimizar_ignora_la_escala_de_otro_build():
    """Un build abierto dejaba su em_ref en la petición: a nivel 65 hundía el daño a cambio de aguante."""
    pet = {"clase": "sacrogrito", "nivel": 65, "elementos": ["fuego", "tierra", "aire"], "rol": "dano", "estilo": "melee",
           "prioridad": "dano", "opti": True, "blancos": True, "minimos": {"pa": 12, "pm": 5}, "tiempo_max": 20}
    d = cliente.post("/api/optimizar", json=dict(pet, em_ref=3930)).json()
    f = d["evaluacion"]["firmes"]
    assert d["em_ref"] < 3000
    assert d["evaluacion"]["em"]["dano"] > 1200
    assert f.get("dom_melee", 0) > 150 and f.get("dom_berserker", 0) > 100


def test_notas_de_un_build(tmp_path, monkeypatch):
    from fragua import config
    monkeypatch.setattr(config, "BUILDS", tmp_path)
    nombre = "sacro (prueba) ñ"
    url = f"/api/builds/{nombre}"
    pk = {"nombre": nombre, "peticion": {"clase": "sacrogrito", "nivel": 200}, "build": {"objetos": {}}}
    assert cliente.put(f"{url}/notas", json={"notas": "x"}).status_code == 404
    assert cliente.post("/api/builds", json=pk).status_code == 200
    assert cliente.get("/api/builds").json()["builds"][0]["con_notas"] is False
    assert cliente.put(f"{url}/notas", json={"notas": "Línea 1\nLínea 2"}).status_code == 200
    d = cliente.get(url).json()
    assert d["notas"] == "Línea 1\nLínea 2" and d["peticion"] == pk["peticion"]      # lo demás no cambia
    assert cliente.get("/api/builds").json()["builds"][0]["con_notas"] is True
