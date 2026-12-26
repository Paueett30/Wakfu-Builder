"""Efectos de sublimaciones curados a mano (tienen prioridad sobre los derivados automáticamente de la wiki).

El JSON oficial solo publica el NOMBRE del estado de cada sublimación, no su efecto. Esta tabla se
ha construido con la guía de encantamiento de MethodWakfu
(https://methodwakfu.com/optimisation/enchantement) y la Wiki
(https://wakfu.wiki.gg/wiki/Sublimation). Las claves son los nombres franceses del JSON (campo
`title.fr`), que es como aparecen en esas fuentes.

Campos de cada efecto:
- por_nivel:  {stat: valor por nivel de sublimación}  (se multiplica por min(nivel acumulado, nivel máx.))
- pct_nivel:  {stat: % del nivel del personaje por nivel de sublimación}
- fijo:       {stat: valor}  (se aplica una vez si la sublimación está activa)
- uptime:     fracción del combate en que se cumple la condición situacional (⚠️ estimación de
              Fragua, visible en la interfaz). Los efectos con uptime < 1 solo cuentan para la
              puntuación, nunca para cumplir mínimos de PA/PM/alcance/PW.
- estilo:     multiplicador de uptime según estilo de combate (melee / distancia / ambos)
- cond:       condiciones sobre las estadísticas finales que el optimizador hace cumplir:
              ("secundarios", "<=", 0), ("critico", "<=", 10), ("anticipacion", ">=", 40),
              ("pa", "<=", 10), ("alcance", "<=", 1), ("pw", ">=", 6), ...
- arma:       "dos_manos" | "escudo" | "daga" | "una_mano_sola"  (condición de armas)
- elementos:  ("min", n) número mínimo de elementos elegidos, ("max", n) máximo
- elemento:   la bonificación de DI solo vale para ese elemento
- convertir:  ("dom_critico", "dom_elem")  convierte el 100 % de un dominio en otro
- texto:      resumen en español
"""
from __future__ import annotations

# "si los PV son > 90 %": en combates cortos (matar en el turno 1-2) casi siempre se cumple -> cuenta
# como permanente (también para los mínimos de PA/PM); en combates largos, 60 % del tiempo.
UP_HP90 = "hp90"

CLASICAS: dict[str, dict] = {
    # --- Crítico ---
    "Influence": {"por_nivel": {"critico": 3}, "texto": "+3 % de golpe crítico por nivel"},
    "Influence vitale": {"por_nivel": {"critico": 4}, "uptime": UP_HP90, "texto": "+4 % de crítico por nivel con PV > 90 %"},
    "Critique Berserk": {"por_nivel": {"critico": 5}, "uptime": "berserker", "texto": "+5 % de crítico por nivel con PV < 50 %"},
    "Influence du Wakfu": {"fijo": {"critico": 10}, "uptime": 0.3, "texto": "+10 % de crítico si empiezas el turno con todos tus PW"},
    "Influence pourpre": {"por_nivel": {"critico": 5}, "cond": [("critico_base", "<=", 20)], "texto": "+5 % de crítico por nivel si empiezas con ≤ 20 % de crítico"},
    "Ambition": {"por_nivel": {"critico": 5}, "cond": [("secundarios", "<=", 0)], "texto": "+5 % de crítico por nivel si los dominios secundarios son ≤ 0"},
    "Théorie de la matière": {"fijo": {"critico": 50, "di": -50, "curas": -50}, "texto": "+50 % de crítico y −50 % de daños y curas"},
    # --- Dominio ---
    "Carnage": {"pct_nivel": {"dom_elem": 15}, "uptime": UP_HP90, "texto": "dominio elemental = 15 % de tu nivel por nivel, con PV > 90 %"},
    "Ravage": {"pct_nivel": {"dom_elem": 5, "dom_melee": 5, "dom_distancia": 5, "dom_critico": 5, "dom_espalda": 5,
                             "dom_berserker": 5, "dom_cura": 5}, "por_nivel": {"res_elem": 3},
               "texto": "al empezar: todos los dominios (elemental y secundarios) +5 % del nivel y +3 de resistencias por nivel"},
    "Expert des armes légères": {"pct_nivel": {"dom_elem": 25}, "arma": "una_mano_sola", "texto": "dominio elemental = 25 % del nivel por nivel sin escudo, daga ni arma a dos manos"},
    # --- Daños infligidos ---
    "Embuscade": {"por_nivel": {"di_melee": 2}, "texto": "+2 % de daños a objetivos en contacto por nivel"},
    "Embuscade écartée": {"por_nivel": {"di_melee": 4}, "uptime": 0.4, "texto": "+4 % de daños a objetivos a 2 casillas por nivel"},
    "Longueur": {"por_nivel": {"di_distancia": 2}, "uptime": 0.6, "texto": "+2 % de daños a objetivos alineados a 2+ casillas por nivel"},
    "Acribie": {"por_nivel": {"di_distancia": 2}, "uptime": 0.5, "texto": "+2 % de daños a objetivos a 5+ casillas por nivel"},
    "Vision intermédiaire": {"por_nivel": {"di_distancia": 3}, "uptime": 0.35, "texto": "+3 % de daños a objetivos a 3 casillas por nivel"},
    "Courage": {"por_nivel": {"di": 2, "di_critico": -4}, "texto": "+2 % de daños no críticos y −2 % de daños críticos por nivel"},
    "Force légère": {"por_nivel": {"di": 3}, "uptime": 0.6, "texto": "+3 % de daños por nivel mientras no tengas armadura"},
    "Force pourpre": {"por_nivel": {"di": 2}, "uptime": 0.4, "texto": "+2 % de daños por nivel mientras tengas armadura"},
    "Jugement": {"por_nivel": {"di": 3}, "uptime": 0.6, "turno_siguiente": True, "texto": "+3 % de daños al objetivo monobjetivo del turno anterior por nivel"},
    "Apprêt secondaire": {"por_nivel": {"di": 2}, "uptime": 0.7, "turno_siguiente": True, "estilo": {"melee": 1.0, "distancia": 0.15, "ambos": 0.6},
                          "texto": "+2 % de daños el turno siguiente si acabas en contacto con un enemigo"},
    "Neutralité": {"por_nivel": {"di": 8}, "cond": [("secundarios", "<=", 0)], "texto": "+8 % de daños por nivel si los dominios secundarios son ≤ 0"},
    "Loup solitaire": {"por_nivel": {"di": 2}, "uptime": {"pve": 0.3, "pvp": 0.6}, "texto": "+2 % de daños por nivel sin aliados a 1‑4 casillas"},
    "Être sensible": {"por_nivel": {"di": 2}, "uptime": {"pve": 0.5, "pvp": 0.2}, "texto": "+2 % de daños por nivel con 2+ aliados a 1‑4 casillas"},
    "Verrouillage": {"por_nivel": {"di": 4}, "uptime": 0.15, "texto": "+4 % de daños por nivel a objetivos sin línea de visión a 3+ casillas"},
    "Folie": {"por_nivel": {"di": 6}, "uptime": 0.25, "texto": "+6 % de daños en diagonal por nivel"},
    "Tabass'Carapace": {"por_nivel": {"di": 6}, "uptime": {"pve": 0.3, "pvp": 0.6}, "texto": "+6 % de daños por nivel contra objetivos con armadura"},
    "Temporisation": {"por_nivel": {"di": 4, "curas": 4}, "uptime": 0.4, "turno_siguiente": True, "sin_pw": True, "texto": "+4 % de daños y curas por nivel si no usaste PW el turno anterior"},
    "Brûlure": {"por_nivel": {"di": 4}, "elemento": "fuego", "texto": "+4 % de daños de fuego por nivel"},
    "Gel": {"por_nivel": {"di": 4}, "elemento": "agua", "texto": "+4 % de daños de agua por nivel"},
    "Tellurisme": {"por_nivel": {"di": 4}, "elemento": "tierra", "texto": "+4 % de daños de tierra por nivel"},
    "Ventilation": {"por_nivel": {"di": 4}, "elemento": "aire", "texto": "+4 % de daños de aire por nivel"},
    "Ruine": {"por_nivel": {"indirecto": 5}, "texto": "+5 % de daño indirecto por nivel"},
    "Ruine cyclique": {"por_nivel": {"indirecto": 10}, "uptime": 0.5, "texto": "+10 % de daño indirecto por nivel en los turnos pares"},
    # Valor añadido: cada daño indirecto da −2 % directo y +2 % indirecto por nivel (tope 40 %, se pierde al
    # empezar el turno). Fragua supone la mitad de 5 activaciones: −5 % directo / +5 % indirecto por nivel de
    # media. «di» afecta a todo el daño, así que −10 directo / +10 indirecto = di −10 + indirecto +20.
    "Valeur ajoutée": {"por_nivel": {"di": -10, "indirecto": 20}, "uptime": 0.5,
                       "texto": "cada daño indirecto del turno: −2 % de daño directo y +2 % de indirecto por nivel (máx. 40 %). "
                                "Fragua cuenta de media −5 % directo y +5 % indirecto por nivel"},
    # Fuerza bruta: −1 PW máx. por nivel; +2 % de daños por nivel por cada PW gastado en el turno (máx. 16 %).
    # Se supone que se gastan 3 PW por turno (clases que viven del PW) -> +6 % por nivel; a partir de
    # nivel 3 llega al tope de 16 %, así que se limita a nivel 2. Los PW se pierden siempre («permanente»),
    # aunque los daños se cuenten solo en parte.
    "Puissance brute": {"por_nivel": {"pw": -1, "di": 6}, "nivel_max": 2, "gasta_pw": True, "permanente": ("pw",),
                        "texto": "−1 PW máx. por nivel; +2 % de daños por nivel por cada PW gastado en el turno (máx. 16 %). "
                                 "Fragua supone 3 PW por turno y lo limita a nivel 2"},
    # --- PA / PM / alcance / PW ---
    # Vivacidad y Velocidad: la penalización baja con el nivel (valores de la wiki: −150/−75 res, −20/−10 % DI)
    "Vivacité": {"fijo": {"pa": 1, "res_elem": -225}, "por_nivel": {"res_elem": 75}, "texto": "+1 PA y −150 de resistencia elemental (−75 a nivel 2)"},
    "Vélocité": {"fijo": {"pm": 1, "di": -30}, "por_nivel": {"di": 10}, "texto": "+1 PM y −20 % de daños (−10 % a nivel 2)"},
    "Visibilité": {"fijo": {"alcance": 1, "placaje": -300, "esquiva": -300}, "texto": "+1 alcance, −300 placaje y −300 esquiva"},
    "Dévastation": {"fijo": {"pw": 1, "voluntad": -40}, "por_nivel": {"voluntad": 10}, "texto": "+1 PW y −30 voluntad (+10 por nivel)"},
    "Carapace": {"fijo": {"pa": -3, "res_elem": 75}, "por_nivel": {"pa": 1}, "texto": "+75 resistencia elemental, −2 PA (−1 a nivel 2)"},
    "Armure lourde": {"fijo": {"pm": -1}, "por_nivel": {"di": 5}, "texto": "−1 PM y +5 % de daños por nivel"},
    "Abandon": {"fijo": {"pw": 1, "alcance": 1, "armadura_dada": -10, "armadura_recibida": -10}, "cond": [("secundarios", "<=", 0)],
                "texto": "+1 PW y +1 alcance si los dominios secundarios son ≤ 0 (−10 % armadura dada y recibida)"},
    # --- Defensa ---
    "Cicatrisation": {"por_nivel": {"pv_pct": 5}, "texto": "+5 % de PV por nivel"},
    "Dérobade continue": {"por_nivel": {"anticipacion": 3}, "texto": "+3 % de anticipación por nivel"},
    "Prétention": {"por_nivel": {"anticipacion": 5}, "cond": [("secundarios", "<=", 0)], "texto": "+5 % de anticipación por nivel si los dominios secundarios son ≤ 0"},
    "Bouclier critique": {"por_nivel": {"res_critica": 5}, "texto": "+5 de resistencia crítica por nivel"},
    "Bouclier dorsal": {"por_nivel": {"res_espalda": 5}, "texto": "+5 de resistencia por la espalda por nivel"},
    "Ténacité": {"por_nivel": {"res_elem": 25}, "uptime": 0.5, "texto": "+25 de resistencia por nivel si acabas el turno con 2+ PA"},
    "Ecailles de lune": {"por_nivel": {"armadura_recibida": 3}, "texto": "+3 % de armadura recibida por nivel"},
    "Enveloppe rocheuse": {"por_nivel": {"armadura_dada": 3}, "texto": "+3 % de armadura dada por nivel"},
    "Evasion": {"pct_nivel": {"esquiva": 50}, "texto": "esquiva = 50 % del nivel por nivel al empezar el combate"},
    "Interception": {"pct_nivel": {"placaje": 50}, "texto": "placaje = 50 % del nivel por nivel al empezar el combate"},
    "Combat rapproché": {"fijo": {"alcance": -1}, "pct_nivel": {"placaje": 50, "esquiva": 50}, "texto": "−1 alcance y placaje/esquiva = 50 % del nivel por nivel"},
    # --- Curas ---
    "Altruisme": {"por_nivel": {"curas": 2}, "uptime": 0.5, "texto": "+2 % de curas a aliados alineados a distancia por nivel"},
    "Nature": {"por_nivel": {"curas": 2}, "uptime": 0.5, "texto": "+2 % de curas a aliados en contacto con otro aliado por nivel"},
}

EPICAS: dict[str, dict] = {
    "Inflexibilité": {"fijo": {"di": 15, "voluntad": 10}, "cond": [("pa", "<=", 10)], "texto": "+15 % de daños (+10 voluntad) si tienes ≤ 10 PA al empezar"},
    "Inflexibilité II": {"fijo": {"di": 20, "curas": 20}, "cond": [("secundarios", "<=", 0)], "texto": "+20 % de daños y curas si los dominios secundarios son ≤ 0"},
    "Constance": {"fijo": {"di": 20, "res_critica": 50}, "cond": [("critico", "<=", 10)], "texto": "+20 % de daños y +50 res. crítica con ≤ 10 % de crítico"},
    "Constance II": {"fijo": {"indirecto": 40}, "cond": [("critico", "<=", 10)], "texto": "+40 % de daño indirecto con ≤ 10 % de crítico"},
    "Mesure": {"fijo": {"critico": 10, "di_critico": 10}, "cond": [("anticipacion", ">=", 40)], "texto": "+10 % de crítico y +10 % de daños críticos con ≥ 40 % de anticipación"},
    "Mesure II": {"fijo": {"anticipacion": 20, "voluntad": 10}, "cond": [("critico", ">=", 50)], "texto": "+20 % de anticipación y +10 voluntad con ≥ 50 % de crítico"},
    "Mesure III": {"fijo": {"di_critico": 20}, "cond": [("critico", "<=", 50)], "texto": "+20 % de daños críticos con ≤ 50 % de crítico"},
    "Dénouement": {"convertir": ("dom_critico", "dom_elem"), "cond": [("critico", ">=", 40)], "texto": "convierte el 100 % del dominio crítico en dominio elemental con ≥ 40 % de crítico"},
    "Secret critique": {"fijo": {"critico": 30}, "cond": [("dom_critico", "<=", 0)], "texto": "+30 % de crítico si tu dominio crítico es ≤ 0"},
    "Concentration Elémentaire": {"fijo": {"di": 20, "curas": 20}, "elementos": ("max", 1), "texto": "+20 % de daños y curas (−30 % de dominio en los 3 elementos más bajos: solo sin penalización en monoelemento)"},
    "Elémentalisme": {"fijo": {"di": 20, "curas": 20}, "iguales": True, "texto": "+20 % de daños y curas si empiezas con 3 dominios elementales iguales (Fragua lo exige sin objetos de «dominio en N elementos»)"},
    "Science du placement": {"fijo": {"res_elem": 50, "res_espalda": -200}, "texto": "+50 resistencia elemental y −200 resistencia por la espalda"},
    "Santé de fer": {"fijo": {"pv_pct": -30, "curas_recibidas": 30}, "texto": "−30 % de PV y +30 % de curas y armaduras recibidas"},
    "Maniement : Deux mains": {"fijo": {"pa": 2, "pm": -2}, "arma": "dos_manos", "texto": "+2 PA y −2 PM con arma a dos manos"},
    "Maniement : Bouclier": {"fijo": {"pm": 1}, "arma": "escudo", "cond": [("min_alcance", "<=", 0)], "texto": "+1 PM con escudo (deja tu alcance en 0)"},
    "Maniement : Dague": {"fijo": {"di": 10}, "arma": "daga", "texto": "con daga: +25 % de daños de frente, +15 % de lado y −30 % de espalda (≈ +10 % de media)"},
    "Brutalité": {"fijo": {"di_melee": 20}, "uptime": 0.5, "cond": [("alcance", "<=", 0)], "texto": "+20 % de daños en melé y zona a la vez con alcance 0"},
    "Pilier": {"fijo": {"pv_pct": 30, "armadura_recibida": -50}, "cond": [("anticipacion", ">=", 50)], "texto": "+30 % de PV y −50 % de armadura recibida con ≥ 50 % de anticipación"},
    "Pilier II": {"fijo": {"pv_pct": -30, "armadura_dada": 30}, "cond": [("anticipacion", ">=", 50)], "texto": "−30 % de PV y +30 % de armadura dada con ≥ 50 % de anticipación"},
    "Contrôle de l'espace": {"fijo": {"di": 15, "curas": 15}, "uptime": 0.6, "cond": [("alcance", "<=", 1), ("alcance", ">=", 1)], "texto": "+15 % de daños y curas a 2‑4 casillas con alcance exactamente 1"},
    "Contrôle de l'espace II": {"fijo": {"indirecto": 30}, "cond": [("alcance", ">=", 3)], "texto": "+30 % de daño indirecto con 3+ de alcance"},
    "Pacte Wakfu": {"fijo": {"voluntad": 10, "anticipacion": 15}, "cond": [("pw", ">=", 8)], "texto": "+10 voluntad y +15 % de anticipación con 8+ PW"},
    "Abnégation": {"fijo": {"di": -15, "curas": 30}, "texto": "−15 % de daños y +30 % de curas (si tu dominio elemental supera al de cura)"},
    "Engagement": {"fijo": {"curas": 30}, "cond": [("dom_cura", "<=", 0)], "texto": "+30 % de curas si tu dominio de cura es ≤ 0"},
    "Volonté de fer": {"fijo": {"voluntad": 20}, "cond": [("alcance", "<=", 3)], "texto": "+20 voluntad con ≤ 3 de alcance"},
    "Précision chirurgicale": {"fijo": {"curas": 20, "armadura_dada": 15, "armadura_recibida": 15}, "cond": [("alcance", "<=", 1)], "texto": "+20 % de curas y +15 % de armadura dada y recibida con ≤ 1 de alcance"},
    "Furie II": {"fijo": {"alcance": 1}, "cond": [("alcance_base", ">=", 4)], "texto": "+1 alcance (y +15 % de daños berserker a distancia) con 4+ de alcance"},
}

RELIQUIAS: dict[str, dict] = {
    "Alternance": {"fijo": {"di": 20, "curas": 20}, "uptime": 0.5, "elementos": ("min", 2), "texto": "+20 % de daños y curas en otros elementos si usaste uno solo en el turno"},
    "Alternance II": {"fijo": {"di": 15, "curas": 15}, "uptime": 0.6, "elementos": ("min", 2), "texto": "+15 % de daños y curas en otro elemento para el siguiente hechizo"},
    "Confiance": {"fijo": {"anticipacion": 30}, "uptime": 0.6, "texto": "+30 % de anticipación al empezar (se pierde hasta tu turno si te curan)"},
    "Brasero": {"fijo": {"di": 10}, "uptime": 0.7, "texto": "+10 % de daños si cumples la condición rotativa del turno (melé/distancia/monobjetivo/zona)"},
    "Sang de la Déchirure": {"fijo": {"di": 25}, "uptime": 0.5, "texto": "+25 % de daños en rondas impares (recibes un 15 % de lo que infliges)"},
    "Directives": {"fijo": {"di": 15}, "uptime": 0.3, "texto": "+15 % de daños de zona a objetivos alineados contigo"},
    "Stasification": {"fijo": {"di": 20}, "uptime": 0.45, "turno_siguiente": True, "texto": "+2 % de daños por turno (máx. 20 %)"},
    # Reliquias de 2025-2026: valores exactos del módulo de estados de la wiki; el uso es estimación de Fragua
    "Sentinelle": {"fijo": {"alcance": 3, "di_distancia": 15, "curas": 15}, "uptime": 0.5,
                   "estilo": {"distancia": 1.0, "ambos": 0.6, "melee": 0.2},
                   "texto": "al empezar el turno: +3 alcance, +15 % daños a distancia y +15 % curas; se pierde al moverte"},
    "Hypermétrope": {"fijo": {"di_distancia": 3, "di_melee": -15},
                     "texto": "+30 % de daños a 7+ casillas y −15 % al resto (≈ +3 % de media a distancia, −15 % en melé)"},
    "Calibrage": {"fijo": {"di_distancia": 25}, "uptime": 0.5, "turno_siguiente": True, "estilo": {"ambos": 1.0, "distancia": 0.3, "melee": 0.0},
                  "texto": "si hiciste daño en melé en tu turno: +25 % daños a distancia el turno siguiente"},
    "Calibrage II": {"fijo": {"di_distancia": 20}, "uptime": 0.5, "turno_siguiente": True, "estilo": {"ambos": 1.0, "distancia": 0.3, "melee": 0.0},
                     "texto": "si hiciste daño en melé: +10 % daños a distancia el turno siguiente (acumulable 5 veces)"},
    "Pétillance": {"fijo": {"di": 13.3}, "uptime": 0.6,
                   "texto": "al empezar el turno sin armadura: +20 % de daños; con armadura: −10 % (≈ +8 % de media)"},
    "Sceau de Wakfu": {"fijo": {"curas": 20}, "uptime": 0.5, "texto": "+2 % de curas realizadas por turno (máx. 20 %)"},
    "Energie ancestrale": {"fijo": {"di": 12, "res_elem": 45}, "uptime": 0.6, "turno_siguiente": True, "cond": [("pw", ">=", 6)], "texto": "+4 % de daños y +15 res por turno con 6+ PW (máx. 12 % y 45)"},
}

FUENTES = ["https://methodwakfu.com/optimisation/enchantement", "https://wakfu.wiki.gg/wiki/Sublimation",
           "https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states"]

# Estados que la wiki no describe (texto de MethodWakfu)
TEXTOS_SIN_WIKI = {
    "Excès": "−10 % de daños infligidos; cada 10 hechizos lanzados (de 1 PA o más), +100 % de daños infligidos en el siguiente hechizo.",
    "Tout feu tout flamme": "Al recibir daños directos en melé: +1 PM (1 activación por turno).",
}


def efecto(nombre_fr: str, epica: bool, reliquia: bool) -> dict | None:
    tabla = EPICAS if epica else RELIQUIAS if reliquia else CLASICAS
    return tabla.get(nombre_fr)
