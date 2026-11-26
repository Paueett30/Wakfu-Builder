# Fragua · Plan técnico

## Arquitectura

```
iniciar.py  ──►  crea .venv, instala dependencias, descarga datos si faltan, arranca el servidor y abre el navegador
                                   │
          ┌────────────────────────┴─────────────────────────┐
  fragua/datos                                   fragua/api/servidor.py (FastAPI, localhost:8765)
   descargar.py  CDN Ankama → datos/cdn/<versión>/   │  /api/catalogo, /api/optimizar, /api/evaluar,
   parser.py     JSON oficial → catalogo_<v>.json      │  /api/comparar, /api/builds, /icono/<gfx>
   catalogo.py   carga en memoria + índices            │
          │                                            ▼
  fragua/reglas   constantes (stats, huecos, clases,   web/ (HTML + JS sin build, tema oscuro, todo en español)
                  ramas de características, runas),
                  sublimaciones.py (efectos curados)
          │
  fragua/motor
   evaluador.py    cálculo EXACTO de un build (totales, dominios, resistencias, puntuación y desglose)
   optimizador.py  MIP (OR-Tools / SCIP) con linealización iterativa
   validador.py    reglas del juego (se aplica a todo set generado)
   explicador.py   "Destaca por…", alternativas por intercambio real, comparador
```

**Backend en Python** (no Node): OR-Tools trae solvers MIP de verdad (SCIP, CP-SAT, CBC) y el
problema es claramente de programación entera; en Node no hay nada equivalente y maduro.

## Por qué MIP y no búsqueda con poda

- El problema es una *mochila multiple con elección* (un objeto por hueco) con restricciones
  acopladas (1 reliquia, 1 épico, anillos distintos, 2 manos bloquea la segunda mano, mínimos de
  PA/PM/alcance/PW, resistencias mínimas) **y además** variables enteras de reparto
  (puntos de característica, runas por hueco, sublimaciones que se acumulan por nivel con tope).
  Una búsqueda con poda explota combinatoriamente al meter runas y sublimaciones; un MIP lo
  resuelve de forma **óptima y demostrable** (gap 0) en segundos.
- Lo no lineal se trata así:
  - `% resistencia = 1 − 0,8^(res/100)`: la supervivencia se mide con `ln(PV efectivos)`, y
    `−ln(1 − %res) = res · ln(1,25)/100` es **lineal** en la resistencia plana (con tope 1032 = 90 %).
  - `ln(PV)`, `ln(1+%PV)` y la anticipación son cóncavas → cortes tangentes (exactos al maximizar).
  - Tope de 100 % de crítico, tope de nivel de sublimación → `min` lineal.
  - Daño = (dominio+100)·(1+%DI)·(crítico): bilineal → **linealización iterativa** (3‑5 rondas,
    se queda el mejor build evaluado con la fórmula exacta).
  - Condiciones de sublimaciones (p. ej. "si los dominios secundarios ≤ 0") → restricciones
    activables (big‑M), así el optimizador sabe cuándo compensa cumplirlas.
- Antes del MIP se poda por **dominancia exacta** (un objeto peor o igual en todo que otro del mismo
  hueco y rareza no puede estar en el óptimo), lo que no cambia la solución óptima.

## Modelo de datos (normalizado, `datos/catalogo_<versión>.json`)

- `objetos[]`: id, nombre (es/fr), nivel, rareza, tipo, hueco, dosManos, gfx (icono), set,
  engarces máx., `stats{clave: valor}`, `multiDom[[valor, nElementos]]`, `multiRes[[valor, n]]`,
  `estados[[idEstado, nivel]]` (efectos especiales no cuantificables), banderas (oculto, tienda…).
- `sublimaciones[]`: pergamino, estado, nivel (I/II/III), patrón de colores, épica/reliquia,
  nivel máximo de acumulación (leído de la descripción oficial).
- `runas[]`: estadística, color, huecos con bonus doble, curva de valor por nivel, niveles mínimos.
- `tipos`, `estados`, `avisos` (acciones desconocidas, campos raros).

## Fases

1. Descarga reproducible + parser + tests de datos.
2. Evaluador exacto + validador + optimizador "Mejor set enfocado" + tests.
3. "Set opti": runas + sublimaciones conjuntas + tests.
4. Interfaz web (equipo recomendado, comparador, exportar/compartir, guardar builds).
5. README y verificación end‑to‑end.

## Riesgos

| Riesgo | Mitigación |
|---|---|
| El JSON oficial **no** describe los efectos de las sublimaciones (solo el nombre del estado). | Tabla curada `fragua/reglas/sublimaciones.py` con fuente (MethodWakfu / wiki). Las no curadas se muestran como "efecto no modelado" y nunca se puntúan. |
| Muchas sublimaciones son condicionales (PV > 90 %, en melé, turno par…). | Factor de "uptime" visible por sublimación; las condiciones sobre estadísticas finales se modelan como restricciones exactas. |
| Pesos de la puntuación (cuánto vale 1 % de resistencia frente a 1 de dominio) son una decisión de diseño, no una regla del juego. | Fórmulas documentadas en `docs/REGLAS.md`, desglose visible en la UI, presets por rol/prioridad/PvE‑PvP. |
| Datos que no están en el JSON: puntos de característica por nivel, PV base, clases y sus elementos. | Constantes verificadas a mano (wakfu.com, wiki, MethodWakfu) y marcadas como tales. |
| Parches que cambien el formato. | El parser registra acciones desconocidas en `avisos` y los tests de datos fallan si desaparecen campos clave. |
