# Datos oficiales de Ankama: qué se usa y qué no es fiable

Comprobado el 26/11/2026 contra el CDN real (versión **1.94.3.64**).

## Endpoints (verificados)

| URL | Estado |
|---|---|
| `https://wakfu.cdn.ankama.com/gamedata/config.json` | ✅ `{"version": "1.94.3.64"}` |
| `https://wakfu.cdn.ankama.com/gamedata/{version}/{tipo}.json` | ✅ 200 para items (15,8 MB), equipmentItemTypes, itemTypes, actions, states, itemProperties (y también jobsItems, recipes, resources…, que Fragua no usa) |
| Iconos `https://vertylo.github.io/wakassets/items/{gfxId}.png` (repo GitHub Vertylo/wakassets) | ✅ para casi todo; algunos objetos muy nuevos (amuletejos, algunos anillos) dan 404 → la interfaz muestra la inicial |

`fragua/datos/descargar.py` guarda cada versión en `datos/cdn/<versión>/` con un `manifest.json`
(bytes y sha256 de cada archivo) y no vuelve a descargar si ya está completa.

## Mapeo al modelo propio

- `items[].definition.item.baseParameters`: `itemTypeId` → tipo y hueco (vía `equipmentItemTypes.equipmentPositions`),
  `rarity` (0‑7), `itemSetId`, `maximumShardSlotNumber` (engarces).
- `equipEffects[].effect.definition`: `actionId` + `params`. Valor = `params[0] + params[1] × nivel`.
  - Estadísticas simples: tabla `ACCIONES` en `fragua/reglas/constantes.py` (62 acciones mapeadas, 0 desconocidas en esta versión).
  - `1068` / `1069`: dominio / resistencia "en N elementos" → `params[2]` = N (el jugador elige cuáles al identificar).
  - `39` / `40`: característica genérica, `params[4]` = 120 → **% armadura dada**, 121 → **% armadura recibida**
    (no viene traducido en el JSON; lo verifiqué con "Casco de potencia" y "Ojo de horno" en Wakfuli).
  - `304`: aplica un estado (efectos especiales de objetos y sublimaciones).
- `shardsParameters` (17 objetos de tipo 811 "Encantamiento"): color, `doubleBonusPosition`, curva y niveles mínimos.
- `sublimationParameters` (477 pergaminos, tipo 812): `slotColorPattern`, `isEpic`, `isRelic`; el estado y su nivel
  (I/II/III) salen del efecto 304.

## Efectos de estados: Wakfu Wiki

El JSON oficial solo trae el nombre de cada estado, y la enciclopedia de wakfu.com tampoco expone el efecto (el enlace
del estado no carga nada). La fuente completa es el módulo Lua de la wiki
`https://wakfu.wiki.gg/wiki/Module:Wakfu_tooltip/states?action=raw` (≈600 KB, 4655 estados) con los efectos y los
valores por nivel en la forma `{{se|base=X|scale=Y}}` → `valor(nivel) = X + Y × (nivel − 1)`
(comprobado: Emboscada 2 %/nivel, Influjo 3 %/nivel, igual que MethodWakfu).

`fragua/datos/wiki.py` lo descarga (caché de 30 días en `datos/wiki/`, se fuerza con `--forzar`), lo convierte a JSON
y `fragua/datos/efectos_wiki.py` traduce los textos a modelo numérico cuando no hay ambigüedad.

| | Cobertura |
|---|---|
| Sublimaciones con texto de efecto | 234 / 236 (sin texto en la wiki: Exceso y Puro Fuego → texto de MethodWakfu; Buena acción y un estado de prueba) |
| Sublimaciones con modelo numérico | 98 (92 curadas a mano + 6 automáticas) |
| Objetos con efecto especial | 81 (28 estados con texto; los 14 emblemas de clase no tienen descripción porque son cosméticos) |
| Objetos cuyo efecto especial puntúa | 10 |

Discrepancias encontradas al cruzar fuentes (un test las comprueba en cada actualización):
- **Vivacidad** y **Velocidad**: la penalización baja con el nivel (−150/−75 de resistencia, −20/−10 % de daños). Corregido.
- **Devastación** (voluntad) y **Caparazón** (PA a nivel 2): el módulo de la wiki contradice a la tabla de la propia wiki
  y a MethodWakfu. Se mantienen los valores de MethodWakfu.

Conjuntos: el bloque de bonus de las páginas de conjunto de wakfu.com está vacío; no hay bonus de conjunto en 1.94.

## Condiciones de equipo: API de Wakfuli

El JSON de Ankama no incluye las condiciones para equipar un objeto (comprobado: `items.json` no tiene ningún
campo de criterios), y la enciclopedia de wakfu.com ni la wiki las muestran. Wakfuli las publica en su API pública
con la expresión original del cliente del juego:

```
GET https://api.wakfuli.com/api/v2/items?page=N&limit=100   (50 objetos por página, ~210 páginas)
  data[].conditions.criteria = [{"expr": "GetCharacMax(\"WP\") <= 4", "context": "EQUIP"}]
```

`fragua/datos/condiciones.py` descarga solo los criterios de contexto `EQUIP` (con pausa entre páginas, guardado
incremental y reanudación) a `datos/wakfuli/condiciones.json`, y traduce `GetCharac[Max]("STAT") op N` a
restricciones. `not HasAnotherSameEquipment()` ya lo cubre la regla de anillos. La descarga tarda ~25 minutos por
la velocidad del servidor de Wakfuli; se hace al actualizar datos y se reutiliza 30 días.

## Campos que faltan o no son fiables

1. **Efectos de las sublimaciones**: `states.json` solo trae el *nombre*. Se completan con la wiki (ver arriba).
   Muchas son situacionales (al matar, al recibir daño, por turno…) y solo se muestran como texto.
2. **Nivel máximo de acumulación** de una sublimación: solo aparece en el texto de la descripción ("se puede acumular hasta
   un nivel de N"); se extrae con una expresión regular sobre el texto en español. 81 pergaminos (épicos, reliquias y algunos
   antiguos) no lo indican.
3. **Runas "Dominio objetivo único" y "Dominio zona"**: su efecto es `actionId 400` ("efecto vacío"), así que su valor no se
   puede leer. No se modelan.
4. **Curva de valor de las runas**: cada runa trae 3‑4 efectos. El primero es el texto "X por nivel"; los tramos útiles son el
   2.º y el 3.º (`valor = ⌊máx(p0 + p1·nivel)⌋`), comprobado contra builds reales a niveles de runa 8 y 11. El 4.º efecto
   (`[0, 3.0]` en las de dominio) no encaja con ningún valor observado y se ignora. Para niveles de runa ≤ 5 no he podido
   verificar los valores.
5. **No hay datos de clases**: ni elementos, ni puntos de característica por nivel, ni PV base, ni crítico base. Todo eso está
   en constantes verificadas a mano (wakfu.com, Wiki, WakfuCalc).
6. **Bonus de conjuntos**: `itemSetId` existe, pero el JSON no trae los bonus de los conjuntos.
7. **Efectos especiales de objetos** (acción 304 en equipo): solo el id del estado en el JSON; el texto sale de la wiki.
8. **14 objetos sin título** (ids 33582‑33595): se ignoran.
9. **2 objetos** con rareza y propiedad reliquia/épica que no coinciden: se trata como reliquia/épico si lo dice cualquiera de las dos.
10. **632 objetos** con las propiedades 23/24 (excluidos de listas / de la enciclopedia): se excluyen por defecto (opción para incluirlos).
11. **Mascotas y monturas**: sus efectos escalan por nivel (`params[1]`); el JSON no dice el nivel máximo. Se evalúan a nivel 50.
12. **Variantes con el mismo nombre**: muchos objetos existen con varios ids (rarezas, versiones antiguas). Para la regla de
    "no dos anillos iguales" Fragua compara por nombre (lo más seguro).
13. Los títulos de tipos usan plantillas de plural (`Hacha{[~1]?s:} (Dos manos)`); el parser las limpia.
