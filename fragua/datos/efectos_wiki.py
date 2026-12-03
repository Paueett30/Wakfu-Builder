"""Traduce los efectos de estado de la wiki (inglés, wikitexto) al modelo numérico de Fragua.

Solo se modelan líneas que se entienden sin ambigüedad:
- estadística simple ("{{se|base=3|scale=3}}% Critical Hit", "50 Elemental Resistance", "1 max AP"…)
- "X% of level as/in <estadística>"
- bajo una cabecera conocida: "At the start of combat:" (permanente), "if secondary masteries are <= 0",
  "if the state bearer has N AP or less", "N% Critical Hit or less/more", "N% Block or more", "N WP or more",
  "N Range or less/more", "When HP are above 90%", "… less than 50%" (berserker), "starts their turn with 80% or more of their HP".
El resto se conserva como texto y NO puntúa. Valor a nivel L = base + scale × (L − 1).
"""
from __future__ import annotations

import re
from collections import defaultdict

from fragua.datos.wiki import texto_plano

# frase (minúsculas) -> lista de stats
FRASES: dict[str, list[str]] = {
    "critical hit": ["critico"], "critical hits": ["critico"],
    "damage inflicted": ["di"], "damage inflicted and heals performed": ["di", "curas"],
    "heals performed and damage inflicted": ["di", "curas"],
    "damage inflicted in melee": ["di_melee"], "melee damage inflicted": ["di_melee"],
    "damage inflicted on targets in close combat": ["di_melee"],
    "ranged damage inflicted": ["di_distancia"], "damage inflicted at a distance": ["di_distancia"],
    "critical damage inflicted": ["di_critico"], "critical damage": ["di_critico"],
    "heals performed": ["curas"], "heals received": ["curas_recibidas"],
    "elemental resistance": ["res_elem"], "resistance": ["res_elem"],
    "critical resistance": ["res_critica"], "rear resistance": ["res_espalda"],
    "block": ["anticipacion"], "blocks": ["anticipacion"],
    "elemental mastery": ["dom_elem"], "mastery": ["dom_elem"],
    "critical mastery": ["dom_critico"], "rear mastery": ["dom_espalda"], "healing mastery": ["dom_cura"],
    "melee mastery": ["dom_melee"], "distance mastery": ["dom_distancia"], "berserk mastery": ["dom_berserker"],
    "lock": ["placaje"], "dodge": ["esquiva"], "lock and dodge": ["placaje", "esquiva"],
    "force of will": ["voluntad"], "initiative": ["iniciativa"],
    "health points": ["pv_pct"], "hp": ["pv_pct"], "max hp": ["pv_pct"],
    "health points (bonus on hp modifier)": ["pv_pct"],
    "damage inflicted on critical hit": ["di_critico"], "damage inflicted on critical hits": ["di_critico"],
    "all masteries": ["dom_elem", "dom_melee", "dom_distancia", "dom_critico", "dom_espalda", "dom_berserker", "dom_cura"],
    "all resistances": ["res_elem"],
    "armor given": ["armadura_dada"], "armor received": ["armadura_recibida"],
    "armor given and received": ["armadura_dada", "armadura_recibida"],
    "indirect damage": ["indirecto"],
    "ap": ["pa"], "max ap": ["pa"], "mp": ["pm"], "max mp": ["pm"], "range": ["alcance"], "wp": ["pw"], "max wp": ["pw"],
}
PCT_OBLIGATORIO = {"critico", "di", "di_melee", "di_distancia", "di_critico", "curas", "curas_recibidas",
                   "anticipacion", "pv_pct", "armadura_dada", "armadura_recibida", "indirecto"}
SIN_PCT = {"res_elem", "res_critica", "res_espalda", "dom_elem", "dom_critico", "dom_espalda", "dom_cura", "dom_melee",
           "dom_distancia", "dom_berserker", "placaje", "esquiva", "voluntad", "iniciativa", "pa", "pm", "alcance", "pw"}

_SE_MARCA = re.compile(r"§(-?[\d.]+)\|(-?[\d.]*)§")
_VALOR = r"(?P<v>[+-]?\s*(?:§-?[\d.]+\|-?[\d.]*§|-?\d+(?:\.\d+)?))"


def _marcar(linea: str) -> str:
    """Sustituye {{se|base=X|scale=Y}} por §X|Y§ y limpia el resto del wikitexto."""
    def se(m):
        a = {}
        for p in m.group(1).split("|"):
            if "=" in p:
                k, v = p.split("=", 1)
                a[k.strip()] = v.strip()
        return f"§{a.get('base', '0')}|{a.get('scale', '0')}§"
    t = re.sub(r"\{\{\s*se\s*\|([^{}]*)\}\}", se, linea, flags=re.I)
    t = texto_plano(t)
    return t


def _num(v: str) -> tuple[float, float]:
    v = v.replace(" ", "")
    m = _SE_MARCA.search(v)
    signo = -1 if v.startswith("-") and not m else 1
    if m:
        base = float(m.group(1))
        paso = float(m.group(2) or 0)
        if v.startswith("-"):
            base, paso = -base, -paso
        return base, paso
    return signo * abs(float(v.lstrip("+-"))), 0.0


def _cabecera(t: str) -> dict | None:
    """Clasifica una cabecera de condición. None = desconocida (no se modela)."""
    s = t.lower().rstrip(":").strip()
    s = s.replace("≤", "<=").replace("&le;", "<=")
    cond: list = []
    up = 1.0
    if re.fullmatch(r"at (the )?start of (the )?(combat|fight)", s):
        return {"cond": [], "uptime": 1.0}
    if "secondary masteries are" in s and re.search(r"(<=|less than or equal to|are)\s*[0o]$", s):
        return {"cond": [("secundarios", "<=", 0)], "uptime": 1.0}
    m = re.search(r"has (\d+) ap or less", s)
    if m:
        cond.append(("pa", "<=", int(m.group(1))))
    m = re.search(r"(\d+)% critical hits? or (less|more|greater)", s)
    if m:
        cond.append(("critico", "<=" if m.group(2) == "less" else ">=", int(m.group(1))))
    m = re.search(r"(\d+)% block or (?:more|greater)", s)
    if m:
        cond.append(("anticipacion", ">=", int(m.group(1))))
    m = re.search(r"(\d+) wp or more", s)
    if m:
        cond.append(("pw", ">=", int(m.group(1))))
    m = re.search(r"(\d+) range or (less|more)", s)
    if m:
        cond.append(("alcance", "<=" if m.group(2) == "less" else ">=", int(m.group(1))))
    m = re.search(r"exactly (\d+) range", s)
    if m:
        cond += [("alcance", "<=", int(m.group(1))), ("alcance", ">=", int(m.group(1)))]
    if re.search(r"hp are above 90%", s):
        up = "hp90"
    elif re.search(r"80% or more of their hp", s):
        up = 0.7
    elif re.search(r"hp are (at )?less than 50%", s):
        up = "berserker"
    if cond or up != 1.0:
        if cond and not re.search(r"start of (the )?(combat|fight|first turn)|if the state bearer has|if the bearer has", s):
            return None
        return {"cond": cond, "uptime": up}
    return None


def _linea_stat(t: str) -> tuple[list[str], float, float, bool] | None:
    """'3 (+3/nv)% Critical Hit' -> (['critico'], base, paso, es_pct_nivel)."""
    s = t.strip().rstrip(".").strip()
    s = re.sub(r"\s*\((permanent|permanente)\)$", "", s, flags=re.I)
    s = re.sub(r"\s*(for the bearer )?at the start of combat$", "", s, flags=re.I)
    m0 = re.match(r"^(all masteries|all resistances):\s*(.+)$", s, re.I)
    if m0:   # "All Masteries: 5% of level" -> "5% of level in all masteries"
        val = m0.group(2).strip()
        s = (val.replace("of level", "").strip() + " of level in " + m0.group(1)) if "of level" in val else f"{val} {m0.group(1)}"
    m = re.match(rf"^{_VALOR}\s*(?P<pct>%)?\s*(?P<resto>.+)$", s, re.I)
    if not m:
        return None
    base, paso = _num(m.group("v"))
    resto = m.group("resto").strip().lower()
    pct_nivel = False
    m2 = re.match(r"of level (?:as|in) (.+)$", resto)
    if m2 and m.group("pct"):
        resto, pct_nivel = m2.group(1).strip(), True
    stats = FRASES.get(resto)
    if not stats:
        return None
    if not pct_nivel:
        tiene_pct = bool(m.group("pct"))
        if any(st in PCT_OBLIGATORIO for st in stats) and not tiene_pct:
            return None
        if any(st in SIN_PCT for st in stats) and tiene_pct:
            return None
    return stats, base, paso, pct_nivel


def modelo_auto(lineas: list[str], max_nivel: int | None) -> dict | None:
    """Convierte las líneas de la wiki en el modelo de efecto de Fragua (o None si nada es modelable)."""
    ef = {"por_nivel": defaultdict(float), "fijo": defaultdict(float), "pct_nivel": defaultdict(float),
          "pct_fijo": defaultdict(float)}
    cond, uptime = [], None
    modeladas, no_modeladas = 0, 0
    cab: dict | None = {"cond": [], "uptime": 1.0}   # sin cabecera = permanente
    en_bloque = False
    for raw in lineas:
        t = _marcar(raw)
        if not t:
            continue
        flecha = t.startswith("→")
        t = t.lstrip("→ ").strip()
        if t.endswith(":"):
            cab = _cabecera(t)
            en_bloque = True
            continue
        if not flecha and en_bloque and not _linea_stat(t):
            cab, en_bloque = {"cond": [], "uptime": 1.0}, False
        contexto = cab if (flecha or en_bloque) else {"cond": [], "uptime": 1.0}
        partes = re.split(r",\s*(?=[+-]?\s*(?:§|\d))", t) if contexto is not None else [t]
        rs = [_linea_stat(p) for p in partes] if contexto is not None else [None]
        if any(x is None for x in rs):
            no_modeladas += 1
            continue
        for extra in rs[1:]:      # "50 Elemental Resistance, -200 Rear Resistance"
            for st in extra[0]:
                ef["pct_fijo" if extra[3] else "fijo"][st] += extra[1]
        r = rs[0]
        if uptime is not None and contexto["uptime"] != uptime:
            no_modeladas += 1          # dos condiciones distintas en el mismo estado: solo la primera
            continue
        uptime = contexto["uptime"]
        for c in contexto["cond"]:
            if c not in cond:
                cond.append(c)
        stats, base, paso, pct = r
        for st in stats:
            if pct:
                if paso:
                    ef["pct_nivel"][st] += paso
                    ef["pct_fijo"][st] += base - paso
                else:
                    ef["pct_fijo"][st] += base
            elif paso:
                ef["por_nivel"][st] += paso
                if base - paso:
                    ef["fijo"][st] += base - paso
            else:
                ef["fijo"][st] += base
        modeladas += 1
    if not modeladas:
        return None
    out = {k: {s: round(v, 4) for s, v in d.items() if v} for k, d in ef.items()}
    out = {k: v for k, v in out.items() if v}
    if cond:
        out["cond"] = cond
    if uptime not in (None, 1.0):
        out["uptime"] = uptime
    out["auto"] = True
    out["parcial"] = no_modeladas > 0
    return out


# ----------------------------------------------------------------------------
# Texto legible en español (glosario; lo que no esté se deja en inglés)
# ----------------------------------------------------------------------------
GLOSARIO = [
    (r"as long as the bearer has no armor", "mientras el portador no tenga armadura"),
    (r"while the bearer has armor", "mientras el portador tenga armadura"),
    (r"if the bearer has no armor", "si el portador no tiene armadura"),
    (r"(?:,\s*)?if hp are above 90%", ", con PV > 90 %"), (r"when hp are less than (\d+)%", r"con PV < \1 %"),
    (r"when the state bearer starts their turn with (\d+)% or more of their hp", r"si empieza el turno con ≥ \1 % de PV"),
    (r"when the bearer starts their turn below 20% hp", "si empieza el turno con < 20 % de PV"),
    (r"when below 20% of max hp \(1 time per fight\)", "al bajar del 20 % de PV (1 vez por combate)"),
    (r"converts (§?[\d.]+[^%]*)% of current hp into armor", r"convierte el \1 % de los PV actuales en armadura"),
    (r"(\d+) activations? per turn", r"\1 activaciones por turno"), (r"on killing an enemy", "al matar a un enemigo"),
    (r"recovers", "recupera"), (r"regains", "recupera"), (r"of max hp as armor", "de los PV máx. en armadura"),
    (r"of level as armor", "del nivel en armadura"), (r"damage received", "daños recibidos"),
    (r"in line of sight", "en línea de visión"), (r"when the bearer is not", "cuando el portador no está"),
    (r"when the bearer is", "cuando el portador está"), (r"the effect is reapplied every turn", "el efecto se reaplica cada turno"),
    (r"\bstackable up to (\d+)%?", r"acumulable hasta \1"), (r"\bmax\.? (\d+)", r"máx. \1"),
    (r"\bAP\b", "PA"), (r"\bMP\b", "PM"), (r"\bWP\b", "PW"), (r"\bHP\b", "PV"),
    (r"at the start of the first turn", "al empezar el primer turno"), (r"at the start of combat", "al empezar el combate"),
    (r"at (the )?start of (the )?fight", "al empezar el combate"), (r"at start of turn", "al empezar el turno"),
    (r"at end of turn", "al acabar el turno"), (r"if secondary masteries are (<=\s*)?0", "si los dominios secundarios son ≤ 0"),
    (r"if the state bearer has", "si el portador tiene"), (r"if the bearer has", "si el portador tiene"),
    (r"when hp are above 90%", "con PV > 90 %"), (r"when hp are (at )?less than 50%", "con PV < 50 %"),
    (r"damage inflicted and heals performed", "daños infligidos y curas realizadas"),
    (r"critical damage inflicted", "daños críticos infligidos"), (r"ranged damage inflicted", "daños a distancia infligidos"),
    (r"damage inflicted", "daños infligidos"), (r"heals performed", "curas realizadas"), (r"heals received", "curas recibidas"),
    (r"critical hits?", "golpe crítico"), (r"elemental resistance", "resistencia elemental"),
    (r"critical resistance", "resistencia crítica"), (r"rear resistance", "resistencia por la espalda"),
    (r"elemental mastery", "dominio elemental"), (r"critical mastery", "dominio crítico"),
    (r"force of will", "voluntad"), (r"armor given", "armadura dada"), (r"armor received", "armadura recibida"),
    (r"indirect damage", "daño indirecto"), (r"of level as", "del nivel en"), (r"of level in", "del nivel en"),
    (r"\bblock\b", "anticipación"), (r"\block\b", "placaje"), (r"\bdodge\b", "esquiva"), (r"\binitiative\b", "iniciativa"),
    (r"\bmax ap\b", "PA máx."), (r"\bmax mp\b", "PM máx."), (r"\bmax wp\b", "PW máx."), (r"\brange\b", "alcance"),
    (r"\bor less\b", "o menos"), (r"\bor more\b", "o más"), (r"\(1 turn\)", "(1 turno)"), (r"\bturns?\b", "turno"),
    (r"on targets in close combat", "a objetivos en contacto"), (r"\bhealing\b", "curación"), (r"\bdamage\b", "daños"),
    (r"\bwhen\b", "cuando"), (r"\bif\b", "si"), (r"\benemy\b", "enemigo"), (r"\bally\b", "aliado"), (r"\bspell\b", "hechizo"),
]


_INGLES = re.compile(r"\b(the|bearer|their|they|is|of|on|an|in|during|for|with|and|by|to|at|per|each|from|has|have|are|"
                     r"not|state|gains?|loses?|suffers?|inflicts?|received|performed|target|targets|cast|casting|"
                     r"spells?|ally|allies|enemies|turns?|until|after|before|every|other|than|less|more|greater)\b", re.I)


def a_espanol(texto: str) -> str:
    """Traduce con el glosario; si queda alguna palabra en inglés, devuelve el original marcado
    con «(EN)» para no mezclar idiomas."""
    t = texto
    for patron, rep in GLOSARIO:
        t = re.sub(patron, rep, t, flags=re.I)
    if _INGLES.search(t):
        return "(EN) " + texto
    return t[:1].upper() + t[1:] if t else t


def texto_es(lineas: list[str], nombres: dict[int, str], nivel: int | None = None) -> list[str]:
    return [a_espanol(texto_plano(x, nombres, nivel)) for x in lineas if texto_plano(x, nombres, nivel)]
