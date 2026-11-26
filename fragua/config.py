"""Rutas y parámetros globales."""
from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(os.environ.get("FRAGUA_DATOS", RAIZ / "datos"))
CDN_CACHE = DATOS / "cdn"
ICONOS = DATOS / "iconos"
BUILDS = DATOS / "builds"
WEB = RAIZ / "web"

CDN_BASE = "https://wakfu.cdn.ankama.com/gamedata"
CDN_CONFIG = f"{CDN_BASE}/config.json"
TIPOS_NECESARIOS = ["items", "equipmentItemTypes", "itemTypes", "actions", "states", "itemProperties"]
ICONOS_URL = "https://vertylo.github.io/wakassets/items/{gfx}.png"   # repo GitHub Vertylo/wakassets
ICONOS_CLASE_URL = "https://vertylo.github.io/wakassets/breedsIcons/{id}.png"

PUERTO = int(os.environ.get("FRAGUA_PUERTO", "8765"))
USER_AGENT = "Fragua/1.0 (optimizador local de equipo para Wakfu)"
