# Reglas de Wakfu que usa el motor

Resumen de la investigación previa (noviembre de 2026, juego en versión **1.94.3.64**).
Cada regla indica su fuente. Las marcadas con ⚠️ no se han podido verificar en una fuente
oficial o son decisiones de diseño de Fragua; las marcadas con ✅ se han comprobado contra datos.

Fuentes:
[WakfuCalc – Fórmulas](https://sites.google.com/view/wakfucalc/en/guides/formulas) ·
[MethodWakfu – Información general](https://methodwakfu.com/en/getting-started/general-information/) ·
[MethodWakfu – Encantamiento y sublimaciones](https://methodwakfu.com/optimisation/enchantement) ·
[Wakfu Wiki – Damage](https://wakfu.wiki.gg/wiki/Damage) ·
[Wakfu Wiki – Characteristics](https://wakfu.wiki.gg/wiki/Characteristics) ·
[Wakfu Wiki – Enchantment](https://wakfu.wiki.gg/wiki/Enchantment) ·
[Wakfu Wiki – Equipment](https://wakfu.wiki.gg/wiki/Equipment) ·
[Wakfu Wiki – List of Sublimations](https://wakfu.wiki.gg/wiki/Sublimation) ·
[wakfu.com – Clases](https://www.wakfu.com/es/mmorpg/enciclopedia/clases) ·
datos oficiales `https://wakfu.cdn.ankama.com/gamedata/1.94.3.64/*.json`.

---

## 1. Daño, curas y resistencias

**Daño directo** (WakfuCalc, Wiki):

```
((base × (1 + Σdominios/100) × orientación × crítico × (1 + Σ%DI/100) × (1 − %res/100)) + fijo − barrera) × anticipación
```

- **Σdominios** = dominio del elemento del hechizo + dominio de melé (objetivo a 1‑2 casillas) **o**
  de distancia (3+ casillas) + berserker (PV ≤ 50 %) + espalda (si golpeas por la espalda) +
  crítico (si es golpe crítico).
- **Orientación**: ×1 de frente, ×1,1 de lado, ×1,25 de espalda.
- **Golpe crítico**: ×1,25 sobre la base. Por encima de 100 % no aporta (salvo Zurcarák).
- **%DI (daños infligidos)**: todas las fuentes se suman y forman un multiplicador; mínimo −50 %.
  Los "% daños recibidos" del objetivo se suman a tu %DI.
- **Curas**: misma estructura con dominio de cura (sin dominio de espalda), `% curas realizadas`
  y la resistencia a curas del objetivo (+1 % por cada 5 % de PV máx. curados).
- **Resistencia**: `%res = ⌊1 − 0,8^(res/100)⌋`. Tope del 90 % para jugadores (1032 de res).
  La resistencia crítica se suma si el golpe es crítico y la de espalda si te golpean por detrás.
  Los jugadores no pueden quitar más de 200 de resistencia a un enemigo.
- **Anticipación (parada)**: probabilidad de reducir un golpe un 20 % (32 % con *Experto en paradas*).
- **PV** = `(50 + 10 × nivel + PV planos) × (1 + %PV/100)` (WakfuCalc). Todos los %PV se suman.
- **Armadura**: tope 50 % de los PV máx.; `% armadura dada` solo para aliados, `% recibida` para todo.
- **Placaje / esquiva**: pérdidas de PM/PA al salir del contacto; sin pérdida si tu esquiva ≥ ~1,95 ×
  el placaje rival; pérdida máxima con placaje ≥ 2,5 × esquiva (MethodWakfu).
- **Voluntad**: factor `1 + (voluntad lanzador − voluntad objetivo)/100`, limitado a [0, 2]; a igual
  voluntad se retira la mitad (WakfuCalc, MethodWakfu).
- **Iniciativa**: decide qué equipo empieza (media) y el orden dentro de cada equipo.
- **Topes fuera de combate**: 16 PA, 8 PM, 20 PW (MethodWakfu).

## 2. Puntuación de Fragua (decisión de diseño ⚠️, explicable)

"1 punto ≈ 1 de dominio útil". Se usa el **dominio efectivo** (EM) de WakfuCalc:

```
EM_normal  = (D + 100) × (1 + DI/100) − 100
EM_crítico = (D + Dcrit + 100) × (1 + (DI + DIcrit)/100) × 1,25 − 100
EM         = EM_normal + %crítico × (EM_crítico − EM_normal)
```

- `D` = media del dominio de los elementos elegidos + dominio del estilo (melé, distancia o la media
  si "ambos") + espalda × uso de espalda + berserker × uso de berserker.
- La cura usa lo mismo con dominio de cura y `% curas realizadas`.
- **Supervivencia**: `S = ln(PV efectivos)`, con
  `PV efectivos = PV / ((1 − %res) × (1 − 0,2 × %anticipación))`. Como
  `−ln(1 − %res) = res × ln 1,25 / 100`, cada punto de resistencia vale lo mismo hasta el tope.
  La puntuación suma `λ × R × (S − S₀)`, donde **R** es el daño efectivo de referencia de la petición: se fija con el
  primer set encontrado y se ajusta (media geométrica amortiguada) hasta coincidir con el del set final. Así la puntuación
  es aditiva y estable, y con λ = 0,6 un 1 % más de PV efectivos vale lo mismo que un 0,6 % más de daño.
  (λ: Daño 0,25 · Equilibrado 0,6 · Aguante 1,2; ×2 en rol tanque, ×1,2 soporte, ×1,6 en PvP,
  ×1,25 en estilo melé y ×1,1 en "ambos", porque en melé se reciben más golpes.)
- **Combates cortos** (automático desde nivel 200, configurable): la idea es matar desde el turno 1, así que los
  bonus "para el turno siguiente" o que se acumulan por turno (Juicio, Temporización, Adrezo secundario,
  Stasificación, Energía ancestral, Calibrado) valen un 20 % de su uso normal.
- **Perfil de clase** (`PERFIL_CLASE` en `constantes.py`, consejos de jugadores): el Belíade gasta mucho PW y lo
  regenera fácil → Temporización ("si no usaste PW") no puntúa, Fuerza bruta ("por cada PW gastado") sí, y se
  sugiere un mínimo de 6 PW.
- **Puntuación total** = `pesoDaño × EM_daño + pesoCura × EM_cura + λ × R × (S − S₀) + utilidades`.
  Utilidades = fracción de R por unidad: PA/PM/alcance/PW **por encima de tu mínimo** (con los topes de 16/8/6/20),
  placaje, esquiva, iniciativa, voluntad, armadura dada/recibida. A partir de 1,7 × nivel de placaje y 3,4 × nivel de
  esquiva (4,5 y 6,3 × nivel en tanque y PvP) cada punto vale solo un 10 %: es la mediana (y el 10 % superior) de 439 builds públicas de nivel
  200‑245. Sin tope, un set de daño de nivel 200 sacrificaba un 25 % de daño por 2.600 de placaje.
  Pesos por rol (daño, cura): Daño (1, 0) · Curación (0,15, 1) · Híbrido (1, 0,5) · Tanque (0,4, 0) · Soporte (0,4, 0,5).
  Todo está en `fragua/reglas/perfiles.py`.
- Las sublimaciones con condición de «como máximo» (Constancia ≤ 10 % de crítico, Medida III ≤ 50 %, Secreto crítico,
  Brutalidad…) se prueban en cualquier set opti y el modelo hace cumplir la condición. Las de «dominios secundarios
  ≤ 0» solo entran en el arquetipo elemental puro. Si el set no sale con Medida III, se prueba además el camino
  de mucho crítico con ella y se queda el mejor.
- Para comparar dos sets (comparador, alternativas, builds guardados) se usa siempre la misma R.

## 3. PvE frente a PvP y roles (consenso de las guías; los pesos son ⚠️ de Fragua)

- **PvE (mazmorras, ultimate, jefes)**: el daño manda (dominio elemental, %DI, crítico hasta ~40‑60 %
  en builds críticos), resistencia "suficiente" para no morir de un golpe, PA/PM para la rotación.
  Contra jefes, el daño monobjetivo y la espalda tienen más peso; el berserker es situacional.
- **PvP**: mucho más valor a resistencias (incluidas crítica y de espalda), PV, esquiva/placaje,
  iniciativa (empezar), voluntad (retirar y resistir retiradas de PA/PM) y control.
- **Roles**: *Daño* maximiza EM de daño; *Curación* EM de cura (dominio de cura + %curas);
  *Híbrido* daño + ½ cura; *Tanque* resistencias, PV, placaje, anticipación; *Soporte* PA/PW,
  % armadura dada, curas y voluntad.

## 4. Reglas de equipamiento ✅

- Un objeto por hueco: casco, amuleto, coraza, hombreras, capa, cinturón, botas, **2 anillos**,
  arma, segunda mano, accesorio (emblema/herramienta/antorcha), mascota (o amuletejo) y montura.
- **Nivel del objeto ≤ nivel del personaje**.
- **Máximo 1 reliquia y 1 épico** equipados (Wiki "Equipment" y "Rarity"; en los datos, propiedad 8
  = reliquia y 12 = exclusivo épico, que coinciden con las rarezas 5 y 7).
- **No se pueden llevar dos anillos iguales** (Wiki). ⚠️ No está claro si dos *rarezas* distintas del
  mismo anillo cuentan como iguales: Fragua los trata como iguales (lo seguro).
- **Arma a dos manos** bloquea la segunda mano (`equipmentDisabledPositions: SECOND_WEAPON` ✅).
- Mascotas y monturas escalan por nivel (efecto = base + incremento × nivel); se evalúan a nivel 50.
- Rarezas (campo `rarity`): 0 Común · 1 Inusual · 2 Raro · 3 Mítico · 4 Legendario · 5 Reliquia ·
  6 Recuerdo · 7 Épico.

- **Desenlace** convierte el dominio crítico en elemental **al empezar el combate**, antes de que se comprueben
  condiciones "al empezar el primer turno" como "secundarios ≤ 0": con Desenlace se pueden llevar objetos con
  dominio crítico junto a Neutralidad o Ambición (consejo de un jugador veterano). El motor aplica la conversión
  antes de comprobar esas condiciones.
- **"Con PV > 90 %"** (Fuerza Vital, Agilidad Vital, Carnicería, Influjo Vital…): en combates cortos se cumple
  casi siempre, así que cuenta como permanente, también para los mínimos de PA/PM (p. ej. Caparazón II −1 PA
  compensado con Fuerza Vital +1 PA). En combates largos, uso estimado del 60 %.
- **% de resistencia mínima por elemento** (p. ej. 80 % → 722 de resistencia plana en cada elemento): se exige
  sobre la resistencia garantizada (sin efectos situacionales), repartiendo de forma óptima los objetos de
  "resistencia en N elementos".
- **Condiciones de equipo** (p. ej. Botas sombrías: «PW máx. ≤ 4»): el JSON oficial y la enciclopedia de
  wakfu.com no las publican; se leen de la API pública de Wakfuli (expresiones del cliente del juego, como
  `GetCharacMax("WP") <= 4`) y se comprueban sobre la ficha **fuera de combate** (objetos + características +
  runas, sin sublimaciones, que se aplican al empezar el combate). Un objeto con una condición que Fragua no sabe
  interpretar no se propone.

## 5. Características (puntos por rama) ✅ (Wiki, actualización 1.91)

Una rama recibe un punto cada 4 niveles: Inteligencia en 2, 6, 10…; Fuerza en 3, 7…; Agilidad en
4, 8…; Suerte en 5, 9…. Mayor: niveles 25, 75, 125, 175 y 225. (Comprobado a nivel 80 contra la
captura de referencia: 20/20/20/19 + 2 mayor.) ⚠️ Algunos builders muestran 62 puntos por rama a
nivel 245 (cuatro más): puede haber puntos extra de otras fuentes que no he podido verificar; hay un
campo "puntos extra por rama" para ajustarlo.

| Rama | Opción | Valor por punto | Máx. |
|---|---|---|---|
| Inteligencia | % PV | 4 % | — |
| | Resistencia elemental | 10 | 10 |
| | Barrera | ½ nivel de reducción | 10 (no se puntúa) |
| | % Curas recibidas | 6 % | 5 |
| | % PV en armadura | 4 % | 10 (no se puntúa) |
| Fuerza | Dominio elemental | 5 | — |
| | Dominio melé | 8 | 40 |
| | Dominio distancia | 8 | 40 |
| | PV | 20 | — |
| Agilidad | Placaje | 6 | — |
| | Esquiva | 6 | — |
| | Iniciativa | 4 | 20 |
| | Placaje y esquiva | 4 + 4 | — |
| | Voluntad | 1 | 20 |
| Suerte | % Golpe crítico | 1 % | 20 |
| | % Anticipación | 1 % | 20 |
| | Dominio crítico | 4 | — |
| | Dominio espalda | 6 | — |
| | Dominio berserker | 8 | — |
| | Dominio de cura | 6 | — |
| | Resistencia espalda | 4 | 20 |
| | Resistencia crítica | 4 | 20 |
| Mayor (1 cada una) | +1 PA · +1 PM y 20 dominio · +1 alcance y 40 dominio · +2 PW · +20 % armadura dada · +10 % DI · +50 res. elemental · +10 % curas · +10 % daño indirecto y 40 dominio | | |

El máximo de 40 en melé y distancia sale de Wakfuli y de sus builds públicas: a nivel 200+, 134 de 151 builds que
usan melé ponen exactamente 40.

## 6. Engarces (runas) ✅

- Cada objeto identificado tiene de 1 a 4 engarces de color **rojo, verde, azul o blanco** (el blanco
  admite cualquier runa). Segundas manos y emblemas **no tienen engarces**. El número, el color y el
  orden se pueden cambiar sacrificando un objeto igual (el blanco no se puede elegir a propósito).
- Nivel máximo de runa según el nivel del objeto (MethodWakfu y `shardLevelRequirement` del JSON):
  runa 1 → obj. 1, 2 → 36, 3 → 51, 4 → 66, 5 → 81, 6 → 96, 7 → 126, 8 → 141, 9 → 171, 10 → 186, 11 → 216.
- **Valor de la runa** (deducido del JSON y comprobado contra builds reales de Wakfuli a niveles 155 y
  245): `valor = ⌊máx_i(p0_i + p1_i × nivelRuna)⌋`, **×2** si el hueco está en `doubleBonusPosition`.
- Colores y bonus doble (JSON + Wiki; posiciones 0 casco, 3 hombreras, 4 amuleto, 5 coraza, 7/8 anillos,
  10 cinturón, 12 botas, 13 capa, 15 arma):

| Color | Runa | Doble en | Nv. 11 (sin doblar) |
|---|---|---|---|
| Rojo | Dominio melé | casco, capa | 33 |
| Rojo | Dominio distancia | cinturón, arma | 33 |
| Rojo | Dominio berserker | amuleto, capa | 33 |
| Rojo | Resistencia a la tierra | coraza, botas | 27 |
| Rojo | Dominio objetivo único / zona ⚠️ | — | no modelado (efecto vacío en el JSON) |
| Verde | Dominio crítico | hombreras, arma | 33 |
| Verde | Dominio espalda | cinturón, botas | 33 |
| Verde | Esquiva | anillos | 66 |
| Verde | Iniciativa | amuleto, capa | 44 |
| Verde | Resistencia al fuego | coraza, cinturón | 27 |
| Azul | Dominio elemental | coraza, capa | 22 |
| Azul | PV | casco, arma | 88 |
| Azul | Dominio de cura | hombreras, amuleto | 33 |
| Azul | Placaje | anillos | 66 |
| Azul | Resistencia al agua / aire | coraza + hombreras / capa | 27 |

## 7. Sublimaciones ✅/⚠️

- **Clásicas**: un pergamino por objeto; exige **3 engarces seguidos** con el patrón de colores del
  pergamino (el blanco vale por cualquiera). Con 4 engarces y el orden libre basta con que los
  colores de las runas contengan el patrón. Hasta 10 en un equipo completo.
- Niveles: pergamino I (raro) = 1, II (mítico) = 2, III (legendario) = 3. El mismo efecto en varias
  piezas **se acumula** hasta su nivel máximo (leído de la descripción oficial: "se puede acumular
  hasta un nivel de N").
- **Épicas / reliquia**: no dependen de los engarces; una épica solo en un objeto épico y una de
  reliquia solo en uno de reliquia; son compatibles con una clásica en el mismo objeto.
- **"Si los dominios secundarios son ≤ 0"** (Neutralidad, Ambición, Pretensión, Abandono, Inflexibilidad II…):
  se exige que **cada** dominio secundario (melé, distancia, berserker, crítico, espalda y cura) sea ≤ 0 por
  separado. Un dominio negativo no compensa otro positivo (−500 de berserker no anula +500 de melé).
- ⚠️ **El JSON oficial no incluye el efecto de ninguna sublimación** (en `states.json` solo hay
  nombres). Los textos y valores salen del módulo de estados de la Wakfu Wiki y de la tabla curada
  `fragua/reglas/sublimaciones.py` (ver `docs/DATOS.md`).

## 8. Clases y elementos ✅ (wakfu.com, pestañas de hechizos elementales)

Feca (fuego, agua, tierra) · Osamodas (fuego, tierra, aire) · Anutrof (fuego, agua, tierra) ·
Sram (fuego, agua, aire) · Xelor (fuego, agua, aire) · Zurcarák (fuego, agua, tierra) ·
Aniripsa (fuego, agua, aire) · Yopuka (fuego, tierra, aire) · Ocra (fuego, tierra, aire) ·
Sadida (agua, tierra, aire) · Sacrógrito (fuego, tierra, aire) · Pandawa (fuego, agua, tierra) ·
Tymador (fuego, tierra, aire) · Zobal (fuego, agua, aire) · Uginak (agua, tierra, aire) ·
Steamer (fuego, agua, tierra) · Selotrop (agua, tierra, aire) · Hipermago (los 4) · Belíade (los 4).

## 9. Perfiles de clase ⚠️ (pesos de Fragua a partir de datos y consejos)

No a todas las clases les conviene lo mismo. `PERFIL_CLASE` (`fragua/reglas/constantes.py`) ajusta los pesos;
se desactiva con «Adaptar el set a la clase». Base: consejos de jugadores, pasivas de wakfu.com, la Wiki y
una muestra de 439 builds públicas de Wakfuli (17/12/2026, nivel 200/215/230/245, hasta 24 por clase, las
más visitadas). La muestra indica qué se juega, no qué es óptimo.

| Clase | Ajuste | Por qué |
|---|---|---|
| Sacrógrito | berserker al 90 % en daño/híbrido (30 % tanque), nunca negativo, «PV ≥ 90 %» al 10 %, sin probar elemental puro en automático | consejo de jugador; guía de MethodWakfu («capitalizar melé y berserk»); 16 de 24 builds llevan berserker (mediana 1011) y 0 de 24 lo tienen negativo |
| Hipermago | cuenta solo el elemento más alto × 1,2; +30 % daños y +15 % curas | Corazón de Luz: «el dominio elemental más alto aumenta un 20 % y se copia» (Wiki, estados 7768-7771; las pasivas Vuelo del Alma e Iniciativa del Alma de wakfu.com lo corroboran) |
| Sram | espalda al 80 % (PvP 60 %) | las 24 builds de la muestra tienen más de 250 de dominio espalda |
| Tymador | melé y distancia cuentan enteros a la vez, espalda al 40 % | Huidizo convierte melé en distancia y Ruin al revés (Wiki, estados 7916 y 7917; guía de MethodWakfu); 23 y 24 de 24 builds llevan cada dominio |
| Sram, Yopuka, Uginak, Tymador | en automático no se prueba «elemental puro» | ninguna de sus 96 builds va sin secundarios; la puntuación daba a veces un 1-5 % más al elemental puro, pero no modela las pasivas |
| Tymador, Steamer, Sadida, Uginak | 70 %, 50 %, 40 % y 40 % de su daño es indirecto (resto de clases: 0 %) | las bombas y la torreta hacen daño indirecto (guías de MethodWakfu); llevan Ruina el 83 %, 54 %, 52 % y 46 % de sus builds. Los porcentajes exactos son estimación de Fragua |
| Aniripsa | espalda al 10 % | mediana de −430 de dominio espalda |
| Anutrof, Sadida, Uginak, Xelor | la voluntad vale más | su kit retira PM/PA; 92 %, 52 %, 67 % y 42 % de las builds le ponen puntos |
| Belíade | gasta PW, mínimo 6 PW | consejo de jugador |
| Feca, Osamodas, Zurcarák, Pandawa, Zobal | ninguno | sin un patrón claro de melé/distancia en la muestra |

**Voluntad**: antes valía lo mismo para todas las clases y siempre salían 20 puntos. En PvE ahora solo gana a
placaje/esquiva si la clase retira PA/PM. Ojo: 16 de las 24 builds de Sacrógrito de la muestra sí le ponen
puntos; se ha seguido el consejo del jugador.

**Elementalismo** (épica, +20 % de daños y curas con 3 dominios elementales iguales): Fragua la da por activa solo si
ningún objeto da dominio a unos elementos sí y a otros no. 18 de las 21 builds de la muestra que la usan cumplen esa regla.

**Valor añadido**: la Wiki da −2 % directo / +2 % indirecto por nivel y activación (tope 40 %); MethodWakfu dice +4 %.
Se usa la Wiki y se cuenta de media la mitad del tope a nivel 4, así que puede quedar infravalorada.

**Simplificación**: se supone que Corazón de Luz está siempre activo.

## 10. Lo que no está claro o no se modela (dicho, no inventado)

- Puntos de característica extra a nivel alto (ver §5).
- Golpe crítico base del personaje y estadísticas base de placaje/esquiva/iniciativa: no se suman.
- Dominio "objetivo único" y "zona" de las runas nuevas: el JSON las publica con `actionId 400`
  (efecto vacío), así que no se pueden leer.
- Efectos de estados de objetos (acción 304, p. ej. bonus especiales) y bonus de conjuntos: el JSON
  no los describe; se muestran pero no se puntúan.
- Pasivas de clase (salvo lo indicado en §9), comida y bonus de gremio: fuera del alcance.
