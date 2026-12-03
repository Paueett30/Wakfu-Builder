"""Catálogo en memoria: objetos, runas y sublimaciones con índices."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from fragua import config
from fragua.reglas import constantes as C
from fragua.reglas import sublimaciones as SUB


@dataclass
class Runa:
    id: int
    nombre: str
    stat: str
    color: int
    doble: set[str]          # grupos con bonus doble
    curva: list[tuple[float, float]]
    req: list[int]

    def valor(self, nivel_runa: int, grupo: str) -> int:
        # curva[0] es el texto "X por nivel"; curva[1] y curva[2] son los tramos bajo y alto;
        # curva[3] (si existe) no encaja con los valores reales y se ignora (ver docs/DATOS.md).
        if nivel_runa <= 0:
            return 0
        tramos = self.curva[1:3] if len(self.curva) > 1 else self.curva
        v = math.floor(max(p0 + p1 * nivel_runa for p0, p1 in tramos) + 1e-9)
        return v * (2 if grupo in self.doble else 1)


@dataclass
class Sublimacion:
    """Un estado de sublimación (agrupa los pergaminos I/II/III)."""
    estado: int
    nombre: str
    nombre_fr: str
    tipo: str                    # clasica | epica | reliquia
    patron: list[int]
    nivel_max: int
    pergaminos: dict[int, int] = field(default_factory=dict)   # nivel -> id de pergamino
    efecto: dict | None = None
    fuente: str | None = None    # "curada" (tabla propia) | "wiki" (derivada automáticamente) | None
    texto: list[str] = field(default_factory=list)          # efecto en texto (wiki, con glosario al español)
    nombre_en: str = ""

    @property
    def modelada(self) -> bool:
        return self.efecto is not None


class Catalogo:
    def __init__(self, datos: dict):
        self.version: str = datos["version"]
        self.generado: str = datos.get("generado", "")
        self.avisos: list[str] = datos.get("avisos", [])
        self.tipos = {int(k): v for k, v in datos["tipos"].items()}
        self.objetos: dict[int, dict] = {o["id"]: o for o in datos["objetos"]}
        self.por_grupo: dict[str, list[dict]] = {}
        for o in datos["objetos"]:
            self.por_grupo.setdefault(o["grupo"], []).append(o)
        self.runas: list[Runa] = []
        for r in datos["runas"]:
            if not r["stat"]:
                continue
            doble = set()
            for p in r["doble"]:
                g = next((g for g, i in C.POSICION_RUNA.items() if i == p), None) or C.POSICION_RUNA_EXTRA.get(p)
                if g:
                    doble.add(g)
            self.runas.append(Runa(r["id"], r["nombre"], r["stat"], r["color"], doble,
                                   [tuple(c) for c in r["curva"]], r["req"]))
        self.runa_por_stat = {r.stat: r for r in self.runas}
        self.req_runas = self.runas[0].req if self.runas else C.NIVEL_RUNA_REQ
        self.sublis: dict[int, Sublimacion] = {}
        self.pergaminos: dict[int, dict] = {}
        for s in datos["sublimaciones"]:
            self.pergaminos[s["id"]] = s
            tipo = "epica" if s["epica"] else "reliquia" if s["reliquia"] else "clasica"
            # las épicas/reliquias "II" son estados distintos: se nombran completos
            nombre = s["nombre"] if tipo != "clasica" else s["base"]
            nombre_fr = s["nombre_fr"] if tipo != "clasica" else s["base_fr"]
            sb = self.sublis.get(s["estado"])
            if sb is None:
                sb = Sublimacion(s["estado"], nombre, nombre_fr, tipo, s["patron"], s["nivel_max"] or 1)
                sb.efecto = SUB.efecto(nombre_fr, tipo == "epica", tipo == "reliquia")
                sb.fuente = "curada" if sb.efecto else None
                sb.nombre_en = s.get("nombre_en", "")
                self.sublis[s["estado"]] = sb
            sb.pergaminos[s["nivel"]] = s["id"]
        self.estados = {int(k): v for k, v in datos.get("estados", {}).items()}
        self.estados_wiki = {int(k): v for k, v in datos.get("estados_wiki", {}).items()}
        self._completar_con_wiki()
        self._condiciones_equipo()

    def _condiciones_equipo(self) -> None:
        """Condiciones de equipo (Wakfuli). Solo lee la caché local: la descarga la hace
        `python -m fragua.datos.descargar` o el botón de actualizar datos."""
        from fragua.datos import condiciones as K
        self.condiciones_cargadas = K.ARCHIVO.exists()
        datos = {}
        if self.condiciones_cargadas:
            datos = {int(k): v for k, v in json.loads(K.ARCHIVO.read_text(encoding="utf-8"))["condiciones"].items()}
        for o in self.objetos.values():
            crit = datos.get(o["id"], [])
            o["condiciones"], o["condiciones_texto"], o["condicion_desconocida"] = [], [], False
            o["clases_permitidas"], o["requiere"], o["incompatibles"] = [], [], []
            for c in crit:
                partes = K.traducir_todo(c["expr"])
                if partes is None:
                    o["condicion_desconocida"] = True
                    o["condiciones_texto"].append("no comprobable: " + " ".join(c["expr"].split()))
                    continue
                for t in partes:
                    if t.get("unico"):
                        continue
                    o["condiciones_texto"].append(K.texto(t).replace(
                        f"objeto {t.get('requiere', t.get('incompatible'))}",
                        self.objetos.get(t.get("requiere", t.get("incompatible")), {}).get("nombre", "?"))
                        if ("requiere" in t or "incompatible" in t) else K.texto(t))
                    if "clase" in t:
                        o["clases_permitidas"].append(t["clase"])
                    elif "requiere" in t:
                        o["requiere"].append(t["requiere"])
                    elif "incompatible" in t:
                        o["incompatibles"].append(t["incompatible"])
                    else:
                        o["condiciones"].append(t)

    def _completar_con_wiki(self) -> None:
        """Texto de TODAS las sublimaciones y efectos especiales de objetos desde la wiki; si no hay
        efecto curado, se usa el modelo derivado automáticamente del texto."""
        from fragua.datos.efectos_wiki import modelo_auto, texto_es
        nombres = {k: v.get("nombre", "") for k, v in self.estados_wiki.items()}
        for sb in self.sublis.values():
            w = self.estados_wiki.get(sb.estado)
            if not w or not w.get("efectos"):
                extra = SUB.TEXTOS_SIN_WIKI.get(sb.nombre_fr)
                if extra:
                    sb.texto = [extra]
                continue
            sb.texto = texto_es(w["efectos"], nombres)
            if sb.nivel_max <= 1 and w.get("max_nivel") and sb.tipo == "clasica":
                sb.nivel_max = int(w["max_nivel"])
            if sb.efecto is None:
                auto = modelo_auto(w["efectos"], w.get("max_nivel"))
                # solo si TODAS las líneas se entienden: una línea sin modelar puede ser una penalización
                # (p. ej. Caos: "+20 % de daños" pero "los dominios elementales pasan a 0")
                if auto and not auto.get("parcial"):
                    auto["texto"] = " · ".join(sb.texto)
                    sb.efecto, sb.fuente = auto, "wiki"
        # efectos especiales de objetos (acción 304 en el equipo)
        for o in self.objetos.values():
            o.setdefault("stats_estado", {})
            o.setdefault("stats_estado_cond", {})
            o["especial"] = []
            for est, nv in o.get("estados", []):
                w = self.estados_wiki.get(est)
                nombre = self.estados.get(est) or (w or {}).get("nombre") or f"estado {est}"
                texto = texto_es(w["efectos"], nombres, max(1, nv)) if w and w.get("efectos") else []
                modelo = modelo_auto(w["efectos"], None) if w and w.get("efectos") else None
                info = {"estado": est, "nombre": nombre, "texto": texto, "puntuado": False}
                if (modelo and not modelo.get("parcial") and not modelo.get("cond")
                        and not modelo.get("pct_nivel") and not modelo.get("pct_fijo")):
                    up = modelo.get("uptime", 1.0)
                    if up == "hp90":
                        up = 0.6   # objetos: valor fijo (no dependen de la petición)
                    if isinstance(up, (int, float)):
                        destino = o["stats_estado"] if up >= 0.999 else o["stats_estado_cond"]
                        f = 1.0 if up >= 0.999 else up
                        niv = max(1, nv)
                        for st, v in modelo.get("fijo", {}).items():
                            destino[st] = destino.get(st, 0) + v * f
                        for st, v in modelo.get("por_nivel", {}).items():
                            destino[st] = destino.get(st, 0) + v * niv * f
                        info["puntuado"] = True
                        info["uptime"] = up
                o["especial"].append(info)

    # ------------------------------------------------------------------
    def nivel_runa(self, nivel_objeto: int) -> int:
        return C.nivel_runa_max(nivel_objeto, self.req_runas)

    def objeto(self, oid: int) -> dict:
        return self.objetos[oid]

    def subli_de_pergamino(self, pid: int) -> tuple[Sublimacion, int]:
        p = self.pergaminos[pid]
        return self.sublis[p["estado"]], p["nivel"]

    def resumen(self) -> dict:
        modeladas = [s for s in self.sublis.values() if s.modelada]
        con_texto = [s for s in self.sublis.values() if s.texto]
        return {
            "version": self.version, "generado": self.generado, "objetos": len(self.objetos),
            "runas": len(self.runas), "sublimaciones": len(self.sublis),
            "sublimaciones_modeladas": len(modeladas), "sublimaciones_con_texto": len(con_texto),
            "sublimaciones_curadas": sum(1 for s in modeladas if s.fuente == "curada"),
            "sublimaciones_wiki": sum(1 for s in modeladas if s.fuente == "wiki"),
            "objetos_con_especial": sum(1 for o in self.objetos.values() if o.get("especial")),
            "objetos_especial_puntuado": sum(1 for o in self.objetos.values() if any(e["puntuado"] for e in o.get("especial", []))),
            "avisos": self.avisos,
        }


def ruta_catalogo(version: str | None = None) -> Path:
    if version is None:
        f = config.DATOS / "version_actual.json"
        if not f.exists():
            raise FileNotFoundError("No hay datos descargados. Ejecuta: python -m fragua.datos.descargar")
        version = json.loads(f.read_text(encoding="utf-8"))["version"]
    ruta = config.DATOS / f"catalogo_{version}.json"
    if not ruta.exists():
        from fragua.datos.parser import generar_catalogo
        generar_catalogo(version)
    return ruta


@lru_cache(maxsize=2)
def cargar(version: str | None = None) -> Catalogo:
    return Catalogo(json.loads(ruta_catalogo(version).read_text(encoding="utf-8")))
