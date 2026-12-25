# Rango de apertura y retroceso al VWAP (TikTok de @keywap_), 25-dic-2026

**Veredicto:** tal cual no sirve: desde 2017 queda en cero o pierde. Una versión reforzada sí aprueba el examen, pero se parece
mucho a Zona de ruido A. Está en papel desde el 25-dic-2026; todavía no dinero, y no como reemplazo ni como suma de Zona A.

## Qué dice (dos videos, leídos por los subtítulos y los gráficos; sin audio)
**"Deja de perder con estrategias complicadas", ejemplos del 22-dic-2026, NQ en 1 minuto:**
1. Esperar los primeros 15 minutos (rango de 9:30 a 9:45) y poner el VWAP anclado a las 9:30.
2. El precio retrocede al VWAP y reacciona: se entra a favor. Objetivo, el extremo del rango; si ya se tocó, el del rango de las 10:00.
3. Si una vela cierra con todo su cuerpo al otro lado del VWAP, se entra hacia ese lado, con objetivo en un máximo anterior.

- **Comprobado:** nuestras velas dan las mismas tres operaciones (27.750 a 27.707,5; 27.723 a 27.691,25; 27.764 a 27.834,25).
- **No explica el stop.** Lo dibuja a cerca de la mitad del rango. Arriesga unos 75, 68 y 89 puntos (medidos en pantalla) para ganar 42, 32 y 70:
  no es el "muy buen riesgo beneficio" que dice.
- **"100 % de efectividad esta semana" (9 al 13-nov, 5 operaciones).** Dice "mismas reglas todos los días", pero cambian: lunes y viernes entra en un
  imbalance, martes y miércoles antes de que pasen los 15 minutos, y el objetivo es distinto casi cada día. Una cuenta marca $0 el lunes.
- Con sus reglas, tomando la primera operación de cada día, 22 de 356 semanas salieron todas ganadoras. Una semana perfecta no prueba nada.
- **TradingView gratis:** el rango y el VWAP anclado se pueden dibujar sin pagar. La zona de ruido de la versión reforzada no viene incluida: hay que
  usar un indicador propio.

## Tal cual (1 micro, costos incluidos; factor de beneficio)
Lectura: 5 cierres de un lado antes de tocar el VWAP, vela a favor, stop de medio rango, hasta las 11:00, 3 al día.

| | 2017-21 | 2022-23 | 2024-hoy |
|---|---|---|---|
| NQ, 1 minuto | 1,04 | 0,89 | 0,94 (1.200 ops, acierto 51 %, -$3.969) |
| Igual, sin costos | 1,13 | 0,93 | 0,98 |
| Solo rebotes / solo cruces | 0,97 / 1,11 | 0,96 / 0,89 | 0,90 / 0,98 |
| Stop de 0,35 / 0,75 / 1 rango | 1,02 / 0,99 / 0,96 | 0,85 / 0,92 / 0,89 | 0,96 / 0,95 / 0,94 |
| Solo si gana al menos lo que arriesga | 1,16 | 0,97 | 0,83 |
| Velas de 5 minutos | 0,94 | 1,04 | 0,95 |
| ES / YM | 0,80 / 0,75 | 0,72 / 0,80 | 0,84 / 0,90 (YM, 79 ops) |

De 22 lecturas en NQ, ninguna gana en los tres periodos. En 2026 hay 41 sesiones (parte de ellas, la semana del video) con velas de 5 minutos en vez de 1.

## La versión que aprueba: Rango_1h_y_VWAP_M15
- NQ, velas de 15 minutos. El rango es la primera hora (9:30 a 10:30). Entradas de 10:30 a 15:30, máximo 2 al día.
- El precio está de un lado del VWAP de las 9:30, vuelve a acercarse (0,5 ATR o menos) sin cerrar al otro lado y, en esa vela o las 8 siguientes, una vela a
  favor cierra más allá del extremo de la anterior. También acepta el cruce con todo el cuerpo.
- Solo si la vela cierra fuera de la zona de ruido (0,7 veces). Es la pieza que falta en el video.
- Stop de medio rango, objetivo 2 veces el riesgo, trailing 2/2 ATR, cierre 15:58.

| | 2017-21 | 2022-23 | 2024-hoy |
|---|---|---|---|
| **Rango_1h_y_VWAP_M15** | 1,51 (703 ops) | 1,46 (295) | **1,37** (417, +$15.090, caída $2.185) |
| Zona de ruido A, mismos días | | | +$18.645, caída $2.747 |

Gana en cada año completo de 2017 a 2025 y en 2026. Pasa las 15 pruebas obligatorias.

## Qué tan en serio tomarla
- 14.750 pruebas y 1.701 vecinas, solo con 2017-23. Las tres elegidas quedaron anotadas antes de mirar 2024.
- **La primera de la lista falló:** cruce del VWAP en 1 minuto, 1,56 / 1,58 / 0,94. La que aprueba era la segunda; la tercera (solo rebotes) da 1,31 / 1,28 / 1,12.
- **A favor:** de las 25 finalistas de su familia, 24 ganan desde 2024. Todas las vecinas ganan y también M5 y M30. Quitando los 5 mejores días le
  quedan $8.551. Probabilidad de que la media real desde 2024 sea cero o menos: 0,5 % (sin descontar que se eligió entre muchas).
- **El retroceso aporta:** mismo filtro y stop de 3 ATR, sin esperar el retroceso, 1,11 desde 2024; con él, 1,38.
- **En contra:** ES casi en cero (1,03) y YM pierde (0,93). Sharpe deflactado 0,73 (informativo, ideal 0,95). Sin la zona de ruido pierde desde 2024 (0,98).

## Contra Zona de ruido A
- El 98 % de los días en que operan las dos van al mismo lado. Correlación 0,43 en 2017-23 y 0,60 desde 2024. Con EMA_VWAP_cruce_M15, 0,51 y 0,68.
- Puesto 5 de 100 para evaluación, 11 de 100 para capital propio, 74 de 97 para fondeada.
- **Evaluación, 7 firmas de futuros de 50K, desde 2024 (media de % que pasa / sesiones):**

| | 1 micro de cada una | 2 micros | 3 micros |
|---|---|---|---|
| Zona A | | 49 / 30 | 41 / 18 |
| Rango 1h y VWAP | | 41 / 32 | 37 / 17 |
| Las dos juntas | 54 / 39 | 35 / 16 (2 de cada una) | |

Zona A sola pasa más con el mismo tamaño en las 7 firmas. Con 1 micro de cada una pasa más, pero tarda 9 sesiones más: es sobre todo ir más despacio.
Con 2 de cada una sale peor que Zona A sola con 3.

## Programación
Bloque `orv` (`orv_st`, `orv_tg`) en `minero/indicators.py`, explicación en el panel y pruebas en `tests/test_orv.py`.
Juntar 30 operaciones en papel toma unas 53 sesiones. El traductor a Pine todavía no conoce el bloque.
