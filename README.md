# Fragua · Optimizador de equipo para Wakfu

Herramienta local (todo en español) que genera el **mejor set de equipo posible** para cualquier clase,
nivel, elementos, rol, estilo, prioridad y enfoque PvE/PvP, y lo **explica pieza a pieza**.

- **Mejor set**: objetos + reparto de características, óptimo demostrado por un solver de programación entera.
- **Set opti**: además elige las **runas exactas por color** de cada pieza y las **sublimaciones** (clásicas, épica y de
  reliquia), respetando patrones de color, niveles de runa por nivel de objeto, acumulación y tope de cada sublimación y
  sus condiciones (p. ej. "dominios secundarios ≤ 0").
- Reglas del juego: 1 reliquia y 1 épico, sin anillos repetidos, dos manos bloquea la segunda mano, nivel máximo,
  mínimos de PA/PM/alcance/PW/crítico/resistencia, objetos fijados o excluidos.
- Interfaz: dominios y resistencias por elemento, desglose de PA/PM/alcance/PW, tarjeta por hueco con
  "Destaca por…", alternativas reales clicables (se recalcula al instante), comparador de ítems con puntos exactos en
  tu set, características recomendadas, guardar builds con notas, exportar/importar JSON, enlace para compartir y copiar resumen.

## Datos

- **Objetos, runas y pergaminos**: JSON oficial de Ankama (`wakfu.cdn.ankama.com/gamedata`, versión **1.94.3.64**):
  8022 equipables (7905 visibles en la enciclopedia oficial + variantes ocultas).
- **Efectos de sublimaciones y efectos especiales de objetos**: el JSON oficial solo trae el nombre del estado, y la
  enciclopedia de wakfu.com tampoco lo muestra. Se importan del módulo de estados de la
  [Wakfu Wiki](https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states) (4655 estados, valores por nivel):
  **234 de 236 sublimaciones** tienen su texto (las 2 que faltan en la wiki, con texto de MethodWakfu) y **98 tienen
  modelo numérico** (92 curadas a mano y verificadas contra la wiki + 6 traducidas automáticamente). Las demás son
  efectos situacionales (al matar, al recibir daño, cada X hechizos…) que se muestran pero no puntúan.
- **81 objetos con efecto especial** (Dofus, emblemas, piezas "atormentadas"…): se muestra su texto y 10 de ellos
  puntúan (los que tienen un efecto de estadística claro).
- **Conjuntos**: la enciclopedia oficial no muestra bonus de conjunto (el bloque está vacío), así que no existen en la
  versión actual y no se modelan.
- **Condiciones de equipo** (p. ej. «PW máx. ≤ 4», «crítico ≥ −9 %», objetos exclusivos de clase, objetos que
  requieren o excluyen a otro): no están en el JSON oficial; se leen de la
  [API pública de Wakfuli](https://api.wakfuli.com/api/v2/items) (1417 objetos con condición). El optimizador las
  respeta sobre la ficha fuera de combate; los 29 objetos con condiciones no comprobables (barra de Wakfu/Stasis,
  rango de compañía…) no se proponen. La primera descarga tarda ~25 minutos (el servidor responde despacio).
- **Perfil de clase y combates cortos**: consejos de juego (p. ej. el Belíade gasta mucho PW → Temporización no le
  suma, Fuerza bruta sí, mínimo sugerido de 6 PW; desde nivel 200 se busca matar en el turno 1, así que los bonus
  del turno siguiente valen poco). Cada clase tiene sus pesos: Sacrógrito berserker, Hipermago con todo el dominio
  en un solo elemento (Corazón de Luz), Tymador con bombas (daño indirecto) y sumando melé y distancia, Sram por la espalda… Se desactiva con
  «Adaptar el set a la clase». Tabla y fuentes en `docs/REGLAS.md` §9; ampliable en `PERFIL_CLASE`
  (`fragua/reglas/constantes.py`).

## Cómo ejecutarlo

Requisitos: **Python 3.10 o superior** y conexión a internet la primera vez.

```powershell
python iniciar.py
```

La primera vez crea `.venv`, instala las dependencias, descarga los datos oficiales del juego y abre
`http://127.0.0.1:8765`. Las siguientes veces arranca en un par de segundos.
Opciones: `--puerto 9000`, `--sin-navegador`, `--actualizar`.

## Actualizar los datos cuando salga un parche

Cualquiera de estas tres:

- Botón **Datos …** arriba a la derecha de la interfaz → avisa si hay versión nueva en el CDN y la descarga.
- `python iniciar.py --actualizar`
- `.venv\Scripts\python -m fragua.datos.descargar` (añade `--forzar` para volver a bajarla o `--limpiar` para borrar versiones viejas)

El descargador lee la versión de `https://wakfu.cdn.ankama.com/gamedata/config.json`, guarda cada versión en
`datos/cdn/<versión>/` con un `manifest.json` (tamaño y sha256) y regenera `datos/catalogo_<versión>.json`.
Si el parche añade acciones nuevas, aparecen como avisos ("Acción N sin modelar") y hay que añadirlas a
`fragua/reglas/constantes.py`. Si salen sublimaciones nuevas, su efecto hay que añadirlo a mano en
`fragua/reglas/sublimaciones.py` (el JSON no lo trae).

## Tests

```powershell
.venv\Scripts\python -m pytest
```

64 tests: integridad de datos, importación de la wiki (parser Lua, modelos automáticos, coherencia
entre los valores curados y los de la wiki), valores de runas verificados, fórmulas del evaluador, cada regla del juego en el
validador, el optimizador en 7 escenarios (niveles 20‑245, todos los roles, PvE/PvP) sin violar reglas ni mínimos,
el modo opti, que la poda no pierde el óptimo y la API. Tardan ~2 minutos (los de optimización resuelven de verdad).

## Cómo funciona

```
datos/        caché del CDN y catálogos normalizados (se generan solos)
fragua/datos  descargar.py (CDN → caché) · parser.py (JSON oficial → modelo propio) · catalogo.py (índices)
fragua/reglas constantes.py (stats, huecos, clases, características, runas) · sublimaciones.py (efectos curados) · perfiles.py (pesos)
fragua/motor  evaluador.py (cálculo exacto) · optimizador.py (MIP) · validador.py (reglas) · explicador.py
fragua/api    servidor.py (FastAPI)
web/          index.html · estilos.css · app.js (sin dependencias ni compilación)
docs/         PLAN.md · REGLAS.md (reglas y fuentes) · DATOS.md (campos del JSON y su fiabilidad)
```

- **Puntuación** (detalle en `docs/REGLAS.md` y en la pestaña "Cómo puntúa"): daño efectivo (fórmula de WakfuCalc,
  con crítico y %DI), cura efectiva, supervivencia `λ·R·ln(PV efectivos)` y utilidades (PA, PM, placaje, voluntad…).
- **Optimizador**: programación entera mixta con OR-Tools + SCIP. Poda por dominancia exacta, recorte top‑K por valor
  lineal (un test comprueba que da el mismo óptimo que el modelo completo), linealización iterativa del producto
  dominio × %DI × crítico y búsqueda local final con el evaluador exacto. En modo opti prueba dos arquetipos
  (estándar y elemental puro). Tiempos típicos: 3‑5 s el modo normal, 15‑30 s el opti.

## Limitaciones conocidas

- **Efectos de sublimaciones**: texto de 234 de 236 (wiki); modelo numérico de 98. Los textos que el glosario no puede
  pasar enteros al español se muestran en inglés marcados con «EN». Un modelo automático solo puntúa si entiende
  todas las líneas del efecto (para no contar el beneficio e ignorar la penalización).
- Muchas sublimaciones son situacionales: se valoran con un **uso estimado** visible (p. ej. "PV > 90 %: 60 %"). Es una
  estimación mía, no una regla del juego.
- Los pesos de la puntuación (λ, valor de 1 PA, de la esquiva…) son decisiones de diseño documentadas, no datos del juego.
- No se modelan pasivas de clase (salvo las de `docs/REGLAS.md` §9), comida, bonus de gremio ni crítico base. Los efectos especiales situacionales de
  objetos (p. ej. Dofus Turquesa) se muestran pero no puntúan.
- Runas "Dominio objetivo único" y "Dominio zona": su efecto viene vacío en el JSON y no se usan.
- Puntos de característica: fórmula verificada a nivel 80; algunos builders muestran 4 puntos más a nivel 245
  (campo "puntos extra por rama" en opciones avanzadas).
- El modo opti asume que cada pieza puede llevar **4 engarces** con los colores que necesites (se consigue sacrificando
  copias en el taller); con "Permitir blancos" calcula el óptimo teórico con comodines.
- Dos rarezas del mismo anillo se tratan como el mismo anillo (no he podido confirmar la regla exacta).
- Iconos: se descargan de `vertylo.github.io/wakassets` y se guardan en `datos/iconos`; algunos objetos muy nuevos no tienen icono.

## Fuentes

Datos: CDN oficial de Ankama (`wakfu.cdn.ankama.com/gamedata`) y efectos de estados de la
[Wakfu Wiki](https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states) (contenido bajo CC BY-SA 4.0). Reglas y fórmulas:
[WakfuCalc](https://sites.google.com/view/wakfucalc/en/guides/formulas),
[MethodWakfu](https://methodwakfu.com/en/getting-started/general-information/) y su
[guía de encantamiento](https://methodwakfu.com/optimisation/enchantement),
[Wakfu Wiki](https://wakfu.wiki.gg/wiki/Damage), [wakfu.com (clases)](https://www.wakfu.com/es/mmorpg/enciclopedia/clases).
Ideas de UX: [Wakfuli](https://wakfuli.com/es), [Zenith](https://www.zenithwakfu.com/), [Waksim](https://waksim.com/?lang=es).
WAKFU es un juego de Ankama; Fragua es un proyecto no oficial sin relación con Ankama.
