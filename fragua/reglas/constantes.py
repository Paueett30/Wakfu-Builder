"""Constantes del juego verificadas (ver docs/REGLAS.md para las fuentes)."""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Estadísticas: clave interna -> (etiqueta, etiqueta corta)
# ---------------------------------------------------------------------------
STATS: dict[str, tuple[str, str]] = {
    "pv": ("Puntos de vida", "PV"),
    "pa": ("Puntos de acción", "PA"),
    "pm": ("Puntos de movimiento", "PM"),
    "pw": ("Puntos de wakfu", "PW"),
    "alcance": ("Alcance", "Alc."),
    "dom_elem": ("Dominio elemental", "Dom. elem."),
    "dom_fuego": ("Dominio de fuego", "Dom. fuego"),
    "dom_agua": ("Dominio de agua", "Dom. agua"),
    "dom_tierra": ("Dominio de tierra", "Dom. tierra"),
    "dom_aire": ("Dominio de aire", "Dom. aire"),
    "dom_melee": ("Dominio de melé", "Dom. melé"),
    "dom_distancia": ("Dominio de distancia", "Dom. dist."),
    "dom_berserker": ("Dominio berserker", "Dom. bers."),
    "dom_critico": ("Dominio crítico", "Dom. crít."),
    "dom_espalda": ("Dominio espalda", "Dom. espalda"),
    "dom_cura": ("Dominio de cura", "Dom. cura"),
    "critico": ("% Golpe crítico", "% crít."),
    "anticipacion": ("% Anticipación", "% antic."),
    "iniciativa": ("Iniciativa", "Inic."),
    "placaje": ("Placaje", "Placaje"),
    "esquiva": ("Esquiva", "Esquiva"),
    "voluntad": ("Voluntad", "Voluntad"),
    "res_elem": ("Resistencia elemental", "Res. elem."),
    "res_fuego": ("Resistencia al fuego", "Res. fuego"),
    "res_agua": ("Resistencia al agua", "Res. agua"),
    "res_tierra": ("Resistencia a la tierra", "Res. tierra"),
    "res_aire": ("Resistencia al aire", "Res. aire"),
    "res_critica": ("Resistencia crítica", "Res. crít."),
    "res_espalda": ("Resistencia espalda", "Res. espalda"),
    "armadura_dada": ("% Armadura dada", "% arm. dada"),
    "armadura_recibida": ("% Armadura recibida", "% arm. recib."),
    "prospeccion": ("Prospección", "Prosp."),
    "sabiduria": ("Sabiduría", "Sabid."),
    # Solo vienen de características y sublimaciones, nunca de objetos:
    "pv_pct": ("% Puntos de vida", "% PV"),
    "di": ("% Daños infligidos", "% DI"),
    "di_melee": ("% Daños infligidos en melé", "% DI melé"),
    "di_distancia": ("% Daños infligidos a distancia", "% DI dist."),
    "di_critico": ("% Daños infligidos en crítico", "% DI crít."),
    "curas": ("% Curas realizadas", "% curas"),
    "curas_recibidas": ("% Curas recibidas", "% curas recib."),
    "indirecto": ("% Daño indirecto", "% indirecto"),
}

ELEMENTOS = ("fuego", "agua", "tierra", "aire")
NOMBRE_ELEMENTO = {"fuego": "Fuego", "agua": "Agua", "tierra": "Tierra", "aire": "Aire"}

# Dominios secundarios (para condiciones "si los dominios secundarios <= 0")
SECUNDARIOS = ("dom_melee", "dom_distancia", "dom_berserker", "dom_critico", "dom_espalda", "dom_cura")

# ---------------------------------------------------------------------------
# actionId del JSON oficial -> (clave, signo). Ver actions.json.
# ---------------------------------------------------------------------------
ACCIONES: dict[int, tuple[str, int]] = {
    20: ("pv", 1), 21: ("pv", -1),
    26: ("dom_cura", 1),
    31: ("pa", 1), 56: ("pa", -1),
    41: ("pm", 1), 57: ("pm", -1),
    71: ("res_espalda", 1), 1063: ("res_espalda", -1),
    80: ("res_elem", 1), 90: ("res_elem", -1), 100: ("res_elem", -1),
    82: ("res_fuego", 1), 83: ("res_agua", 1), 84: ("res_tierra", 1), 85: ("res_aire", 1),
    96: ("res_tierra", -1), 97: ("res_fuego", -1), 98: ("res_agua", -1),
    120: ("dom_elem", 1), 130: ("dom_elem", -1),
    122: ("dom_fuego", 1), 123: ("dom_tierra", 1), 124: ("dom_agua", 1), 125: ("dom_aire", 1),
    132: ("dom_fuego", -1),
    149: ("dom_critico", 1), 1056: ("dom_critico", -1),
    150: ("critico", 1), 168: ("critico", -1),
    160: ("alcance", 1), 161: ("alcance", -1),
    162: ("prospeccion", 1), 166: ("sabiduria", 1),
    171: ("iniciativa", 1), 172: ("iniciativa", -1),
    173: ("placaje", 1), 174: ("placaje", -1),
    175: ("esquiva", 1), 176: ("esquiva", -1),
    177: ("voluntad", 1),
    180: ("dom_espalda", 1), 181: ("dom_espalda", -1),
    183: ("armadura_dada", 1), 185: ("armadura_recibida", 1),
    191: ("pw", 1), 192: ("pw", -1),
    875: ("anticipacion", 1), 876: ("anticipacion", -1),
    988: ("res_critica", 1), 1062: ("res_critica", -1),
    1052: ("dom_melee", 1), 1059: ("dom_melee", -1),
    1053: ("dom_distancia", 1), 1060: ("dom_distancia", -1),
    1055: ("dom_berserker", 1), 1061: ("dom_berserker", -1),
}
ACCION_MULTI_DOMINIO = 1068   # params: [valor, incremento, nElementos]
ACCION_MULTI_RES = 1069
ACCION_CARAC_PARAM = 39       # params[4]: 120 = % armadura dada, 121 = % armadura recibida (verificado en Wakfuli)
ACCION_CARAC_PARAM_NEG = 40
CARAC_PARAM = {120: "armadura_dada", 121: "armadura_recibida"}
ACCION_ESTADO = 304
ACCIONES_IGNORADAS = {400, 999, 1020, 2001}  # efecto vacío, reglas internas, oficios

# ---------------------------------------------------------------------------
# Huecos
# ---------------------------------------------------------------------------
# Grupo de hueco a partir de la primera posición de equipmentItemTypes
GRUPO_POR_POSICION = {
    "HEAD": "casco", "NECK": "amuleto", "CHEST": "coraza", "SHOULDERS": "hombreras",
    "BACK": "capa", "BELT": "cinturon", "LEGS": "botas", "LEFT_HAND": "anillo",
    "RIGHT_HAND": "anillo", "FIRST_WEAPON": "arma", "SECOND_WEAPON": "segunda_mano",
    "ACCESSORY": "accesorio", "PET": "mascota", "MOUNT": "montura", "COSTUME": "traje",
}
HUECOS = [  # (clave de hueco, grupo, etiqueta)
    ("casco", "casco", "Casco"),
    ("amuleto", "amuleto", "Amuleto"),
    ("coraza", "coraza", "Coraza"),
    ("hombreras", "hombreras", "Hombreras"),
    ("capa", "capa", "Capa"),
    ("cinturon", "cinturon", "Cinturón"),
    ("botas", "botas", "Botas"),
    ("anillo1", "anillo", "Anillo 1"),
    ("anillo2", "anillo", "Anillo 2"),
    ("arma", "arma", "Arma"),
    ("segunda_mano", "segunda_mano", "Segunda mano"),
    ("accesorio", "accesorio", "Emblema / accesorio"),
    ("mascota", "mascota", "Mascota"),
    ("montura", "montura", "Montura"),
]
GRUPOS_EQUIPABLES = {"casco", "amuleto", "coraza", "hombreras", "capa", "cinturon", "botas",
                     "anillo", "arma", "segunda_mano", "accesorio", "mascota", "montura"}

# Índices de EquipmentPosition usados en doubleBonusPosition de las runas
# (verificado cruzando el JSON con la Wiki: elemental x2 en coraza(5) y capa(13), etc.)
POSICION_RUNA = {"casco": 0, "hombreras": 3, "amuleto": 4, "coraza": 5, "anillo": 7,
                 "cinturon": 10, "botas": 12, "capa": 13, "arma": 15}
POSICION_RUNA_EXTRA = {8: "anillo"}  # RIGHT_HAND también es anillo
GRUPOS_CON_ENGARCES = set(POSICION_RUNA)  # segunda mano, emblemas, mascotas y monturas no tienen

ESCUDOS_Y_DAGAS = {112, 189}   # tipos de segunda mano: daga, escudo
TIPO_ESCUDO = 189
TIPO_DAGA = 112

# ---------------------------------------------------------------------------
# Rarezas
# ---------------------------------------------------------------------------
RAREZAS = {0: "Común", 1: "Inusual", 2: "Raro", 3: "Mítico", 4: "Legendario",
           5: "Reliquia", 6: "Recuerdo", 7: "Épico"}
RAREZA_RELIQUIA = 5
RAREZA_EPICA = 7
PROP_RELIQUIA = 8
PROP_EPICA = 12
PROPS_OCULTOS = {23, 24}  # excluido de listas / de la enciclopedia
PROP_TIENDA = 7

# ---------------------------------------------------------------------------
# Personaje
# ---------------------------------------------------------------------------
BASE = {"pa": 6, "pm": 3, "pw": 6}
TOPE_FUERA_COMBATE = {"pa": 16, "pm": 8, "pw": 20}
TOPE_RES = 1032            # 90 %
NIVEL_MASCOTA = 50         # mascotas y monturas se evalúan a su nivel máximo
NIVEL_MAX = 245
NIVELES_RAPIDOS = [20, 35, 50, 65, 80, 95, 110, 125, 140, 155, 170, 185, 200, 215, 230, 245]

CLASES = {  # verificado en wakfu.com (pestañas de hechizos elementales)
    "feca": ("Feca", ("fuego", "agua", "tierra")),
    "osamodas": ("Osamodas", ("fuego", "tierra", "aire")),
    "anutrof": ("Anutrof", ("fuego", "agua", "tierra")),
    "sram": ("Sram", ("fuego", "agua", "aire")),
    "xelor": ("Xelor", ("fuego", "agua", "aire")),
    "zurcarak": ("Zurcarák", ("fuego", "agua", "tierra")),
    "aniripsa": ("Aniripsa", ("fuego", "agua", "aire")),
    "yopuka": ("Yopuka", ("fuego", "tierra", "aire")),
    "ocra": ("Ocra", ("fuego", "tierra", "aire")),
    "sadida": ("Sadida", ("agua", "tierra", "aire")),
    "sacrogrito": ("Sacrógrito", ("fuego", "tierra", "aire")),
    "pandawa": ("Pandawa", ("fuego", "agua", "tierra")),
    "tymador": ("Tymador", ("fuego", "tierra", "aire")),
    "zobal": ("Zobal", ("fuego", "agua", "aire")),
    "uginak": ("Uginak", ("agua", "tierra", "aire")),
    "steamer": ("Steamer", ("fuego", "agua", "tierra")),
    "selotrop": ("Selotrop", ("agua", "tierra", "aire")),
    "hipermago": ("Hipermago", ("fuego", "agua", "tierra", "aire")),
    "beliade": ("Belíade", ("fuego", "agua", "tierra", "aire")),
}
# Perfil de juego por clase: no a todas les conviene lo mismo. Campos (todos opcionales):
#   usa_pw          gasta mucho PW y lo regenera -> "si no usaste PW" casi nunca se cumple
#   pw_min          mínimo de PW que se sugiere
#   estilo          estilo que se propone al elegir la clase
#   uso_berserker   fracción del daño que hace con PV < 50 %, por rol (por defecto, 0.1)
#   uso_espalda     fracción de golpes por la espalda, por modo (por defecto, 0.3 / 0.2)
#   elemental       False: en automático no se prueba «elemental puro» (nadie lo juega en la muestra)
#   uso_indirecto   fracción de su daño que es indirecto: bombas, venenos, torretas… (por defecto, 0)
#   voluntad        True: su kit retira PA/PM, así que la voluntad vale más
#   suma_estilos    True: su kit convierte melé en distancia y al revés, así que cuentan enteros los dos
#   mono            su kit copia el dominio elemental MÁS ALTO a cualquier elemento:
#                   {"factor": multiplicador, "di": % daños, "curas": % curas} mientras está activo
# Fuentes: consejos de jugadores, pasivas de wakfu.com y 439 builds públicas de Wakfuli de nivel
# 200-245 (muestra del 17/12/2026, hasta 24 por clase). Ver docs/REGLAS.md §9.
PERFIL_CLASE = {
    "anutrof": {"estilo": "melee", "voluntad": True,
                "nota": "suele ir a melé y retira PM y alcance: la voluntad le sirve"},
    "sram": {"estilo": "melee", "elemental": False, "uso_espalda": {"pve": 0.8, "pvp": 0.6},
             "nota": "pega a melé y casi siempre por la espalda: se valora mucho el dominio espalda"},
    "xelor": {"estilo": "distancia", "voluntad": True,
              "nota": "suele ir a distancia y retira PA: la voluntad le sirve"},
    "aniripsa": {"estilo": "distancia", "uso_espalda": {"pve": 0.1, "pvp": 0.1},
                 "nota": "cura y pega a distancia: el dominio espalda apenas le aporta"},
    "yopuka": {"estilo": "melee", "elemental": False, "nota": "pega a melé: va con dominio de melé, no elemental puro"},
    "ocra": {"estilo": "distancia", "nota": "pega a distancia"},
    "sadida": {"estilo": "distancia", "uso_indirecto": 0.4, "voluntad": True,
               "nota": "suele ir a distancia, retira PM (la voluntad le sirve) y parte de su daño son venenos, que es indirecto"},
    "sacrogrito": {"estilo": "melee",
                   "uso_berserker": {"dano": 0.9, "hibrido": 0.9, "tanque": 0.3},
                   "nota": "para hacer daño juega por debajo del 50 % de vida: el dominio berserker cuenta casi "
                           "entero, nunca se acepta en negativo y los bonus de «vida alta» casi no cuentan. Si prefieres un set sin "
                           "secundarios, elige el arquetipo «Elemental puro»"},
    "tymador": {"estilo": "ambos", "uso_indirecto": 0.7, "suma_estilos": True, "elemental": False, "uso_espalda": {"pve": 0.4, "pvp": 0.3},
                "nota": "la mayor parte de su daño son bombas, que es daño indirecto (Ruina, Valor añadido…). Además Huidizo "
                        "convierte el melé en distancia y Ruin al revés: se suman los dos dominios"},
    "uginak": {"estilo": "melee", "uso_indirecto": 0.4, "elemental": False, "voluntad": True,
               "nota": "pega a melé, retira PM (la voluntad le sirve) y parte de su daño es indirecto"},
    "steamer": {"estilo": "distancia", "uso_indirecto": 0.5,
                "nota": "suele ir a distancia y el daño de su torreta es indirecto"},
    "selotrop": {"estilo": "distancia", "nota": "suele ir a distancia"},
    "hipermago": {"mono": {"factor": 1.2, "di": 30, "curas": 15},
                  "nota": "Corazón de Luz copia tu dominio elemental más alto (+20 %) al elemento que quieras: se "
                          "maximiza un solo elemento, no la media de los cuatro"},
    "beliade": {"estilo": "melee", "usa_pw": True, "pw_min": 6,
                "nota": "gasta mucho PW pero lo regenera con facilidad: conviene 5-6 PW como mínimo; también "
                        "puede ir elemental puro (en Set opti se prueban las dos opciones)"},
}

ICONO_CLASE = {"feca": 1, "osamodas": 2, "anutrof": 3, "sram": 4, "xelor": 5, "zurcarak": 6,
               "aniripsa": 7, "yopuka": 8, "ocra": 9, "sadida": 10, "sacrogrito": 11, "pandawa": 12,
               "tymador": 13, "zobal": 14, "uginak": 15, "steamer": 16, "selotrop": 18,
               "hipermago": 19, "beliade": 20}

# ---------------------------------------------------------------------------
# Características (Wiki "Characteristics", actualización 1.91)
# clave -> (rama, etiqueta, {stat: valor por punto}, máximo o None)
# ---------------------------------------------------------------------------
CARACTERISTICAS: dict[str, tuple[str, str, dict[str, float], int | None, str]] = {
    "int_pv_pct": ("inteligencia", "% Puntos de vida", {"pv_pct": 4}, None, "4 % de PV por punto; escala con todo tu PV"),
    "int_res": ("inteligencia", "Resistencia elemental", {"res_elem": 10}, 10, "10 de resistencia a los 4 elementos por punto"),
    "int_barrera": ("inteligencia", "Barrera", {}, 10, "reduce golpes en la mitad de tu nivel (no se puntúa)"),
    "int_curas_rec": ("inteligencia", "% Curas recibidas", {"curas_recibidas": 6}, 5, "6 % de curas recibidas de aliados"),
    "int_armadura": ("inteligencia", "% PV en armadura", {}, 10, "armadura al empezar el combate (no se puntúa)"),
    "fue_dom": ("fuerza", "Dominio elemental", {"dom_elem": 5}, None, "5 de dominio en los 4 elementos"),
    "fue_melee": ("fuerza", "Dominio de melé", {"dom_melee": 8}, 20, "8 de dominio de melé por punto"),
    "fue_dist": ("fuerza", "Dominio de distancia", {"dom_distancia": 8}, 20, "8 de dominio a distancia por punto"),
    "fue_pv": ("fuerza", "Puntos de vida", {"pv": 20}, None, "20 PV por punto"),
    "agi_placaje": ("agilidad", "Placaje", {"placaje": 6}, None, "6 de placaje por punto"),
    "agi_esquiva": ("agilidad", "Esquiva", {"esquiva": 6}, None, "6 de esquiva por punto"),
    "agi_inic": ("agilidad", "Iniciativa", {"iniciativa": 4}, 20, "4 de iniciativa por punto"),
    "agi_ambos": ("agilidad", "Placaje y esquiva", {"placaje": 4, "esquiva": 4}, None, "4 de placaje y 4 de esquiva"),
    "agi_voluntad": ("agilidad", "Voluntad", {"voluntad": 1}, 20, "1 de voluntad por punto"),
    "sue_critico": ("suerte", "% Golpe crítico", {"critico": 1}, 20, "1 % de golpe crítico por punto"),
    "sue_antic": ("suerte", "% Anticipación", {"anticipacion": 1}, 20, "1 % de anticipación por punto"),
    "sue_dom_crit": ("suerte", "Dominio crítico", {"dom_critico": 4}, None, "4 de dominio crítico"),
    "sue_dom_espalda": ("suerte", "Dominio espalda", {"dom_espalda": 6}, None, "6 de dominio espalda"),
    "sue_dom_bers": ("suerte", "Dominio berserker", {"dom_berserker": 8}, None, "8 de dominio berserker"),
    "sue_dom_cura": ("suerte", "Dominio de cura", {"dom_cura": 6}, None, "6 de dominio de cura"),
    "sue_res_espalda": ("suerte", "Resistencia espalda", {"res_espalda": 4}, 20, "4 de resistencia espalda"),
    "sue_res_crit": ("suerte", "Resistencia crítica", {"res_critica": 4}, 20, "4 de resistencia crítica"),
    "may_pa": ("mayor", "Puntos de acción", {"pa": 1}, 1, "+1 PA: lo que más daño aporta"),
    "may_pm": ("mayor", "Puntos de movimiento y daño", {"pm": 1, "dom_elem": 20}, 1, "+1 PM y 20 de dominio"),
    "may_alcance": ("mayor", "Alcance y daño", {"alcance": 1, "dom_elem": 40}, 1, "+1 alcance y 40 de dominio"),
    "may_pw": ("mayor", "Puntos de wakfu", {"pw": 2}, 1, "+2 PW"),
    "may_armadura": ("mayor", "% Armadura dada", {"armadura_dada": 20}, 1, "+20 % de armadura dada"),
    "may_di": ("mayor", "% Daños infligidos", {"di": 10}, 1, "+10 % de daños infligidos"),
    "may_res": ("mayor", "Resistencia elemental", {"res_elem": 50}, 1, "+50 de resistencia elemental"),
    "may_curas": ("mayor", "% Curas realizadas", {"curas": 10}, 1, "+10 % de curas realizadas"),
    "may_indirecto": ("mayor", "% Daño indirecto y dominio", {"indirecto": 10, "dom_elem": 40}, 1, "+10 % daño indirecto y 40 de dominio"),
}
RAMAS = {"inteligencia": "Inteligencia", "fuerza": "Fuerza", "agilidad": "Agilidad",
         "suerte": "Suerte", "mayor": "Mayor"}
NIVELES_MAYOR = (25, 75, 125, 175, 225)
PRIMER_NIVEL_RAMA = {"inteligencia": 2, "fuerza": 3, "agilidad": 4, "suerte": 5}


def puntos_por_rama(nivel: int, extra: int = 0) -> dict[str, int]:
    """Puntos de característica disponibles a un nivel (ver docs/REGLAS.md §5)."""
    res = {}
    for rama, primero in PRIMER_NIVEL_RAMA.items():
        res[rama] = (max(0, (nivel - primero) // 4 + 1) if nivel >= primero else 0) + extra
    res["mayor"] = sum(1 for n in NIVELES_MAYOR if nivel >= n)
    return res


def res_plana_para_pct(pct: float) -> int:
    """Resistencia plana necesaria para un % de reducción: %res = 1 − 0,8^(res/100)."""
    import math
    pct = min(max(pct, 0.0), 90.0)
    return math.ceil(100 * math.log(1 - pct / 100) / math.log(0.8) - 1e-9)


def pv_base(nivel: int) -> int:
    return 50 + 10 * nivel


# ---------------------------------------------------------------------------
# Runas
# ---------------------------------------------------------------------------
COLORES = {0: "blanco", 1: "rojo", 2: "verde", 3: "azul"}
NIVEL_RUNA_REQ = [0, 36, 51, 66, 81, 96, 126, 141, 171, 186, 216]  # se relee del JSON


def nivel_runa_max(nivel_objeto: int, req: list[int] | None = None) -> int:
    req = req or NIVEL_RUNA_REQ
    n = 0
    for i, r in enumerate(req):
        if nivel_objeto >= r:
            n = i + 1
    return n
