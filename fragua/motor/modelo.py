"""Estructuras de entrada y salida del motor."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from fragua.reglas import constantes as C


@dataclass
class Peticion:
    clase: str = "yopuka"
    nivel: int = 245
    elementos: list[str] = field(default_factory=lambda: ["fuego", "tierra", "aire"])
    rol: str = "dano"              # dano | cura | hibrido | tanque | soporte
    estilo: str = "melee"          # distancia | melee | ambos
    prioridad: str = "equilibrado"  # dano | equilibrado | aguante
    modo: str = "pve"              # pve | pvp
    opti: bool = False             # True = "Set opti" (runas + sublimaciones)
    blancos: bool = False          # permitir engarces blancos (comodín): óptimo teórico
    nivel_pergamino: int = 3       # nivel máximo de pergamino de sublimación (I, II, III)
    arquetipo: str = "auto"        # auto | estandar | elemental  (solo modo opti)
    minimos: dict[str, float] = field(default_factory=dict)   # pa, pm, alcance, pw, critico, res_media
    maximos: dict[str, float] = field(default_factory=dict)   # critico
    permitir_reliquia: bool = True
    permitir_epico: bool = True
    excluir: list[int] = field(default_factory=list)
    fijar: dict[str, int] = field(default_factory=dict)       # hueco -> id de objeto
    incluir_ocultos: bool = False
    rareza_max: int = 7
    puntos_extra: int = 0
    uso_espalda: float | None = None
    uso_berserker: float | None = None
    uso_indirecto: float | None = None
    tiempo_max: float = 20.0
    em_ref: float | None = None    # referencia de daño fija (para comparar builds con la misma escala)
    combate_corto: bool | None = None   # matar desde el turno 1 (None = automático: nivel >= 200)
    perfil_clase: bool = True      # aplicar las preferencias de la clase (berserker, un solo elemento…)
    excluir_sublis: list[str] = field(default_factory=list)   # nombres de sublimaciones vetadas

    @classmethod
    def desde_dict(cls, d: dict) -> "Peticion":
        campos = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        p = cls(**campos)
        p.nivel = max(1, min(C.NIVEL_MAX, int(p.nivel)))
        p.elementos = [e for e in p.elementos if e in C.ELEMENTOS] or list(C.CLASES.get(p.clase, ("", C.ELEMENTOS))[1])
        p.fijar = {k: int(v) for k, v in (p.fijar or {}).items() if v}
        p.excluir = [int(x) for x in p.excluir or []]
        p.minimos = {k: float(v) for k, v in (p.minimos or {}).items() if v not in (None, "", 0)}
        p.maximos = {k: float(v) for k, v in (p.maximos or {}).items() if v not in (None, "")}
        return p

    def dict(self) -> dict:
        return asdict(self)


@dataclass
class Build:
    objetos: dict[str, int] = field(default_factory=dict)            # hueco -> id
    caracteristicas: dict[str, int] = field(default_factory=dict)    # clave -> puntos
    runas: dict[str, list[str]] = field(default_factory=dict)        # hueco -> [stat, …] (máx. 4)
    sublimaciones: dict[str, int] = field(default_factory=dict)      # hueco -> id de pergamino clásico
    epica: int | None = None                                         # id de pergamino épico
    reliquia: int | None = None                                      # id de pergamino de reliquia

    @classmethod
    def desde_dict(cls, d: dict) -> "Build":
        return cls(
            objetos={k: int(v) for k, v in (d.get("objetos") or {}).items() if v},
            caracteristicas={k: int(v) for k, v in (d.get("caracteristicas") or {}).items() if v},
            runas={k: list(v) for k, v in (d.get("runas") or {}).items() if v},
            sublimaciones={k: int(v) for k, v in (d.get("sublimaciones") or {}).items() if v},
            epica=d.get("epica"), reliquia=d.get("reliquia"),
        )

    def dict(self) -> dict:
        return asdict(self)
