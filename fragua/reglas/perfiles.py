"""Pesos de la puntuación por rol, prioridad, estilo y modo (decisiones de diseño de Fragua).

Todo se expresa en "puntos ≈ dominio útil". Las utilidades se dan como fracción del dominio
efectivo de referencia (EMref) por unidad, así escalan con el nivel del personaje.
"""
from __future__ import annotations

ROLES = {
    #            peso daño, peso cura, multiplicador de supervivencia
    "dano":     {"nombre": "Daño", "wd": 1.0, "wh": 0.0, "surv": 1.0},
    "cura":     {"nombre": "Curación", "wd": 0.15, "wh": 1.0, "surv": 1.0},
    "hibrido":  {"nombre": "Híbrido", "wd": 1.0, "wh": 0.5, "surv": 1.0},
    "tanque":   {"nombre": "Tanque", "wd": 0.4, "wh": 0.0, "surv": 2.0},
    "soporte":  {"nombre": "Soporte", "wd": 0.4, "wh": 0.5, "surv": 1.2},
}
PRIORIDADES = {  # λ: cuánto vale 1 % más de PV efectivos en % de daño
    "dano": {"nombre": "Daño", "lambda": 0.25},
    "equilibrado": {"nombre": "Equilibrado", "lambda": 0.6},
    "aguante": {"nombre": "Aguante", "lambda": 1.2},
}
ESTILOS = {"distancia": "Distancia", "melee": "Melé", "ambos": "Ambos"}
MODOS = {"pve": "PvE", "pvp": "PvP"}

# Fracción de golpes recibidos que son críticos / por la espalda (para valorar esas resistencias)
FRACCION_CRIT_RECIBIDO = {"pve": 0.15, "pvp": 0.3}
FRACCION_ESPALDA_RECIBIDO = {"pve": 0.2, "pvp": 0.25}
MULT_SUPERVIVENCIA_MODO = {"pve": 1.0, "pvp": 1.6}
# En melé se reciben más golpes que a distancia: la supervivencia pesa más
MULT_SUPERVIVENCIA_ESTILO = {"melee": 1.25, "ambos": 1.1, "distancia": 1.0}
USO_ESPALDA = {"pve": 0.3, "pvp": 0.2}        # fracción de golpes por la espalda que das
USO_BERSERKER = 0.1                             # fracción del daño con PV < 50 % (la clase puede cambiarlo)
BERSERKER_JUGADO = 0.5                          # desde aquí se considera que juegas berserker


def utilidades(rol: str, estilo: str, modo: str, voluntad: bool = False) -> dict[str, float]:
    """Valor por unidad de estadística como fracción de EMref (ver docs/REGLAS.md §2)."""
    pvp = modo == "pvp"
    u = {
        "pa": 0.08,                        # 1 PA ≈ +8 % de daño (un hechizo más cada pocos turnos)
        "pm": 0.05 if estilo == "melee" else 0.035,
        "alcance": 0.03 if estilo == "distancia" else 0.015 if estilo == "ambos" else 0.004,
        "pw": 0.015,
        "esquiva": 0.00012 if not pvp else 0.00035,
        "placaje": (0.00012 if estilo != "distancia" else 0.00004) if not pvp else 0.00030,
        "iniciativa": 0.00006 if not pvp else 0.0004,
        # en PvE solo compensa frente a esquiva/placaje si tu clase retira PA/PM
        "voluntad": (0.0015 if voluntad else 0.00004) if not pvp else 0.004,
        "armadura_dada": 0.0006,
        "armadura_recibida": 0.0008,
        "curas_recibidas": 0.0005,
    }
    if rol == "tanque":
        u["placaje"] = 0.0006
        u["armadura_recibida"] = 0.002
        u["voluntad"] *= 1.5
    if rol == "soporte":
        u["armadura_dada"] = 0.004
        u["pw"] = 0.03
        u["voluntad"] *= 1.5
    return u


TOPE_UTIL = {"pa": 16, "pm": 8, "pw": 20, "alcance": 6}

# Placaje y esquiva apenas puntúan a partir de N × nivel. Medido en 439 builds públicas de nivel 200-245:
# mediana 1,4 y 2,8 × nivel; el 10 % que más lleva, 2,8 y 4,8 (lo que buscan tanques y PvP).
TOPE_CONTACTO = {"normal": {"placaje": 1.5, "esquiva": 3.0}, "alto": {"placaje": 3.0, "esquiva": 5.0}}
# Lo que pasa del tope vale esta fracción: poco, pero más que la voluntad en clases que no la usan
RESIDUO_UTIL = {"placaje": 0.1, "esquiva": 0.1}


def topes_utilidad(rol: str, modo: str, nivel: int) -> dict[str, float]:
    contacto = TOPE_CONTACTO["alto" if rol == "tanque" or modo == "pvp" else "normal"]
    return {**TOPE_UTIL, **{s: v * nivel for s, v in contacto.items()}}
