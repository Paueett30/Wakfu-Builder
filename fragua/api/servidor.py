"""Servidor local (FastAPI). Arranque: python iniciar.py  (o uvicorn fragua.api.servidor:app)."""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
import urllib.request
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from fragua import __version__, config
from fragua.datos import catalogo as CAT
from fragua.motor.evaluador import Contexto, evaluar
from fragua.motor.explicador import comparar, explicar, explicar_caracteristicas, ficha_objeto
from fragua.motor.modelo import Build, Peticion
from fragua.motor.optimizador import ARQUETIPOS, optimizar
from fragua.motor.validador import minimos_incumplidos, validar
from fragua.reglas import constantes as C
from fragua.reglas import perfiles as P
from fragua.reglas import sublimaciones as SUB

app = FastAPI(title="Fragua · Optimizador de equipo para Wakfu")
_lock = threading.Lock()
_estado_actualizacion = {"en_curso": False, "mensaje": "", "version": None}
RES_ESTANDAR = {"nivel": 200, "pct": 80}
_ICONOS_FALTAN: set[tuple[str, str]] = set()


def cat():
    try:
        return CAT.cargar()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e)) from e


# ----------------------------------------------------------------------------
# Presentación
# ----------------------------------------------------------------------------
def presentar(build: Build, pet: Peticion, c, ctx: Contexto, ev: dict, extra: dict | None = None,
              con_explicacion: bool = True) -> dict:
    exp = explicar(build, pet, c, ctx, ev) if con_explicacion else {}
    huecos = []
    for hueco, grupo, etiqueta in C.HUECOS:
        oid = build.objetos.get(hueco)
        h = {"hueco": hueco, "etiqueta": etiqueta, "objeto": None}
        if oid:
            o = c.objetos[oid]
            h["objeto"] = ficha_objeto(o, c)
            nr = c.nivel_runa(o["nivel"])
            g = "anillo" if hueco.startswith("anillo") else hueco
            h["runas"] = [{"stat": s, "nombre": c.runa_por_stat[s].nombre, "color": C.COLORES[c.runa_por_stat[s].color],
                           "valor": c.runa_por_stat[s].valor(nr, g), "doble": g in c.runa_por_stat[s].doble, "nivel": nr}
                          for s in build.runas.get(hueco, []) if s in c.runa_por_stat]
            pid = build.sublimaciones.get(hueco)
            if pid:
                sb, nv = c.subli_de_pergamino(pid)
                h["sublimacion"] = {"id": pid, "nombre": c.pergaminos[pid]["nombre"], "estado": sb.nombre, "nivel": nv,
                                    "patron": [C.COLORES[x] for x in sb.patron], "texto": (sb.efecto or {}).get("texto", "")}
            h["explicacion"] = exp.get(hueco)
            asign = ev["asignacion"]
            if hueco in asign["dominio"] or hueco in asign["resistencia"]:
                h["elementos_elegidos"] = {"dominio": asign["dominio"].get(hueco, []), "resistencia": asign["resistencia"].get(hueco, [])}
        huecos.append(h)
    sub_epica = None
    for campo in ("epica", "reliquia"):
        pid = getattr(build, campo)
        if pid:
            sb, _ = c.subli_de_pergamino(pid)
            host = next((c.objetos[i]["nombre"] for i in build.objetos.values()
                         if c.objetos[i]["epico" if campo == "epica" else "reliquia"]), None)
            d = {"id": pid, "nombre": c.pergaminos[pid]["nombre"], "texto": (sb.efecto or {}).get("texto", ""), "en": host}
            if campo == "epica":
                sub_epica = d
            else:
                extra = dict(extra or {})
                extra["sub_reliquia"] = d
    evl = {k: v for k, v in ev.items() if not k.startswith("_")}
    out = {"peticion": pet.dict(), "build": build.dict(), "evaluacion": evl, "huecos": huecos,
           "caracteristicas": explicar_caracteristicas(build, pet), "sub_epica": sub_epica,
           "errores": validar(build, pet, c), "minimos": minimos_incumplidos(pet, ev),
           "version_datos": c.version, "em_ref": ctx.em_ref_fijo or ev["em"]["ref"]}
    if extra:
        out.update(extra)
    return out


# ----------------------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------------------
@app.get("/api/meta")
def meta():
    c = cat()
    return {
        "version": c.version, "generado": c.generado, "resumen": c.resumen(), "version_app": __version__,
        "clases": [{"clave": k, "nombre": n, "elementos": list(els), "icono": C.ICONO_CLASE.get(k),
                    "perfil": C.PERFIL_CLASE.get(k)} for k, (n, els) in C.CLASES.items()],
        "sublimaciones": sorted({s.nombre for s in c.sublis.values() if s.modelada}),
        "condiciones_cargadas": c.condiciones_cargadas,
        "elementos": [{"clave": e, "nombre": C.NOMBRE_ELEMENTO[e]} for e in C.ELEMENTOS],
        "roles": {k: v["nombre"] for k, v in P.ROLES.items()},
        "prioridades": {k: v["nombre"] for k, v in P.PRIORIDADES.items()},
        "lambdas": {k: v["lambda"] for k, v in P.PRIORIDADES.items()},
        "estilos": P.ESTILOS, "modos": P.MODOS,
        "usos": {"berserker": P.USO_BERSERKER, "espalda": P.USO_ESPALDA},
        "niveles": C.NIVELES_RAPIDOS, "huecos": [{"hueco": h, "grupo": g, "etiqueta": e} for h, g, e in C.HUECOS],
        "stats": {k: {"nombre": v[0], "corto": v[1]} for k, v in C.STATS.items()},
        "rarezas": C.RAREZAS, "arquetipos": {k: v["nombre"] for k, v in ARQUETIPOS.items()},
        "ramas": C.RAMAS,
        "sublimaciones_fuentes": SUB.FUENTES,
    }


@app.post("/api/optimizar")
def api_optimizar(datos: dict):
    c = cat()
    pet = Peticion.desde_dict(datos)
    pet.em_ref = None      # la escala se calcula para cada set: una heredada de otro nivel falsea el reparto daño/aguante
    pet.tiempo_max = max(3.0, min(90.0, float(datos.get("tiempo_max", 40 if pet.opti else 10))))
    # Estándar a nivel 200+: 80 % de resistencia en cada elemento, salvo que el usuario lo haya
    # quitado a mano (res_auto = false). También protege si el navegador usa una interfaz antigua.
    if datos.get("res_auto") is not False and pet.nivel >= RES_ESTANDAR["nivel"] and "res_pct" not in pet.minimos:
        pet.minimos["res_pct"] = RES_ESTANDAR["pct"]
    with _lock:   # un cálculo a la vez (SCIP usa toda la CPU)
        r = optimizar(pet, c)
    if r["build"] is None:
        raise HTTPException(422, "No hay ningún set que cumpla tus mínimos con estas opciones. "
                                 "Prueba a bajar los mínimos de PA/PM/alcance/PW o permitir reliquias y épicos.")
    pet.em_ref = r.get("em_ref")
    ctx = Contexto(pet, c)
    extra = {"motor": {"estado": r["estado"], "tiempo": r["tiempo"], "historial": r["historial"],
                       "candidatos": r.get("candidatos"), "arquetipo": r.get("arquetipo_nombre"),
                       "arquetipos": r.get("arquetipos"), "mejoras_busqueda_local": r.get("mejoras_busqueda_local")}}
    return presentar(r["build"], pet, c, ctx, r["evaluacion"], extra)


@app.post("/api/evaluar")
def api_evaluar(datos: dict):
    c = cat()
    pet = Peticion.desde_dict(datos.get("peticion") or {})
    build = Build.desde_dict(datos.get("build") or {})
    desconocidos = [i for i in build.objetos.values() if i not in c.objetos]
    if desconocidos:
        raise HTTPException(422, f"Objetos desconocidos en esta versión de datos: {desconocidos}")
    ctx = Contexto(pet, c)
    ev = evaluar(build, pet, c, ctx)
    return presentar(build, pet, c, ctx, ev, con_explicacion=bool(datos.get("explicar", True)))


@app.post("/api/comparar")
def api_comparar(datos: dict):
    c = cat()
    pet = Peticion.desde_dict(datos.get("peticion") or {})
    build = Build.desde_dict(datos.get("build") or {})
    ctx = Contexto(pet, c)
    ev = evaluar(build, pet, c, ctx) if build.objetos else None
    return {"objetos": comparar([int(i) for i in datos.get("ids", [])], build, pet, c, ctx, ev)}


def _norm(t: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(ch) != "Mn")


@app.get("/api/objetos")
def api_objetos(q: str = "", grupo: str = "", nivel_max: int = 245, nivel_min: int = 0, limite: int = 40, ocultos: bool = False):
    c = cat()
    qn = _norm(q)
    res = []
    for o in c.objetos.values():
        if grupo and o["grupo"] != grupo:
            continue
        if not (nivel_min <= o["nivel"] <= nivel_max) or (o["oculto"] and not ocultos):
            continue
        if qn and qn not in _norm(o["nombre"]):
            continue
        res.append(o)
    res.sort(key=lambda o: (-o["nivel"], -o["rareza"], o["nombre"]))
    return {"total": len(res), "objetos": [ficha_objeto(o, c) for o in res[:max(1, min(200, limite))]]}


# --- builds guardados ---------------------------------------------------------
def _ruta_build(nombre: str) -> Path:
    limpio = re.sub(r"[^\w\- ]", "", nombre, flags=re.UNICODE).strip()[:60] or "build"
    return config.BUILDS / f"{limpio}.json"


@app.get("/api/builds")
def builds_listar():
    config.BUILDS.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(config.BUILDS.glob("*.json"), key=lambda f: -f.stat().st_mtime):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            out.append({"nombre": d.get("nombre", f.stem), "guardado": d.get("guardado"),
                        "clase": d.get("peticion", {}).get("clase"), "nivel": d.get("peticion", {}).get("nivel"),
                        "puntuacion": d.get("puntuacion"), "con_notas": bool((d.get("notas") or "").strip()), "opti": d.get("peticion", {}).get("opti")})
        except Exception:  # noqa: BLE001
            continue
    return {"builds": out}


@app.post("/api/builds")
def builds_guardar(datos: dict):
    nombre = (datos.get("nombre") or "").strip()
    if not nombre:
        raise HTTPException(422, "Falta el nombre")
    config.BUILDS.mkdir(parents=True, exist_ok=True)
    datos["guardado"] = datetime.now().isoformat(timespec="seconds")
    _ruta_build(nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True}


@app.get("/api/builds/{nombre}")
def builds_leer(nombre: str):
    f = _ruta_build(nombre)
    if not f.exists():
        raise HTTPException(404, "No existe")
    return json.loads(f.read_text(encoding="utf-8"))


@app.put("/api/builds/{nombre}/notas")
def builds_notas(nombre: str, datos: dict):
    """Cambia solo las notas de un build guardado."""
    f = _ruta_build(nombre)
    if not f.exists():
        raise HTTPException(404, "No existe")
    d = json.loads(f.read_text(encoding="utf-8"))
    d["notas"] = str(datos.get("notas") or "")
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True}


@app.delete("/api/builds/{nombre}")
def builds_borrar(nombre: str):
    f = _ruta_build(nombre)
    if f.exists():
        f.unlink()
    return {"ok": True}


# --- datos del juego -----------------------------------------------------------
@app.get("/api/datos/estado")
def datos_estado():
    from fragua.datos import descargar as D
    local = D.version_local()
    remota, error = None, None
    try:
        remota = D.version_remota()
    except Exception as e:  # noqa: BLE001
        error = str(e)
    return {"local": local, "remota": remota, "error": error, "actualizacion": _estado_actualizacion}


@app.post("/api/datos/actualizar")
def datos_actualizar():
    from fragua.datos import descargar as D
    from fragua.datos.parser import generar_catalogo
    if _estado_actualizacion["en_curso"]:
        return _estado_actualizacion

    def tarea():
        _estado_actualizacion.update(en_curso=True, mensaje="Descargando…")
        try:
            v = D.descargar(log=lambda m: _estado_actualizacion.update(mensaje=m))
            _estado_actualizacion["mensaje"] = "Generando catálogo…"
            generar_catalogo(v, forzar_wiki=True)
            _estado_actualizacion["mensaje"] = "Condiciones de equipo (Wakfuli)…"
            from fragua.datos import condiciones
            # las condiciones tardan ~25 min en bajarse: se reutilizan si tienen menos de 7 días
            condiciones.descargar(max_dias=7, log=lambda m: _estado_actualizacion.update(mensaje=m))
            CAT.cargar.cache_clear()
            _estado_actualizacion.update(mensaje=f"Datos actualizados a {v}", version=v)
        except Exception as e:  # noqa: BLE001
            _estado_actualizacion["mensaje"] = f"Error: {e}"
        finally:
            _estado_actualizacion["en_curso"] = False

    threading.Thread(target=tarea, daemon=True).start()
    time.sleep(0.2)
    return _estado_actualizacion


# --- iconos con caché local (repositorio Vertylo/wakassets) -------------------------
def _icono(carpeta: str, nombre: str, url: str) -> Response:
    if not re.fullmatch(r"\d{1,9}", nombre):
        raise HTTPException(400, "id no válido")
    destino = config.ICONOS / carpeta / f"{nombre}.png"
    if (carpeta, nombre) in _ICONOS_FALTAN:
        return Response(status_code=404)
    if not destino.exists():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=8) as r:
                datos = r.read()
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(datos)
        except Exception:  # noqa: BLE001
            _ICONOS_FALTAN.add((carpeta, nombre))   # no existe en wakassets: no se vuelve a pedir
            return Response(status_code=404)
    return FileResponse(destino, media_type="image/png", headers={"Cache-Control": "max-age=604800"})


@app.get("/icono/{gfx}.png")
def icono(gfx: str):
    return _icono("objetos", gfx, config.ICONOS_URL.format(gfx=gfx))


@app.get("/icono/clase/{cid}.png")
def icono_clase(cid: str):
    return _icono("clases", cid, config.ICONOS_CLASE_URL.format(id=cid))


@app.exception_handler(HTTPException)
async def _errores(_req, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


@app.get("/")
def raiz():
    # la versión en las URLs de app.js/estilos.css obliga al navegador a no usar una copia vieja
    html = (config.WEB / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="estilos.css"', f'href="estilos.css?v={__version__}"')
    html = html.replace('src="app.js"', f'src="app.js?v={__version__}"')
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@app.middleware("http")
async def _sin_cache(request, call_next):
    r = await call_next(request)
    if request.url.path.endswith((".js", ".css", ".html")) or request.url.path == "/":
        r.headers["Cache-Control"] = "no-cache"
    return r


app.mount("/", StaticFiles(directory=str(config.WEB)), name="web")
