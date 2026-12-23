# Estrategia del reel de nq_james ("Asia/London Strategy, 84 % win rate"), 23-dic-2026

## Reglas leídas del video (sin audio; subtítulos y pantalla)
- NQ, velas de 5 minutos, hora de Nueva York. Indicadores: FX4Model (toodegrees x fx4_living) y Killzones (Asia 20:00-00:00, Londres 02:00-05:00).
- Ventanas para operar: 18:00-21:00, 00:00-01:00 y 02:00-05:00.
- Niveles del día anterior (máximo, mínimo y 50 %). Sobre el 50 % se buscan cortos; debajo, largos.
- Corto: el precio sube y barre un máximo previo (atrapa compradores), vela bajista de desplazamiento, retroceso que no
  supera el máximo ("failure swing") y entrada a la baja. Stop arriba del máximo barrido; objetivo en la liquidez de abajo
  (mínimo del día anterior). En su ejemplo hizo 2 entradas; la primera no funcionó.
- Ambiguo en el video: tamaño del desplazamiento, cuántas velas mira para el "máximo previo", cuánto vive la señal.

## Programación (bloque `fx4`, ver `_fx4` en minero/indicators.py)
`fx4` (n velas para el barrido, disp x ATR para el desplazamiento, exp velas de vida, zona 1 = exigir premium/descuento),
`fx4_lo` / `fx4_hi` (nivel barrido, para el stop) y `pd_hi` / `pd_lo` / `pd_eq` (día CME completo anterior).
Stop y objetivo aceptan `{"nivel": expresión}` (y `r_min` en el objetivo).

## Resultados (perfil dinero_real, 1 micro, costos incluidos)
| | 2017-21 | 2022-23 | 2024-hoy |
|---|---|---|---|
| Tal cual (n 12, disp 1, exp 24) | PF 1,11 (1.562 ops) | PF 1,06 (700) | PF 1,17 (1.062, +$11.324) |
| Afinada (n 36, elegida con 2017-23) | PF 1,23 (1.052) | PF 1,17 (474) | PF 0,99 (736, -$371) |
| Zona de ruido A, mismos datos | PF 1,44 | PF 1,39 | PF 1,42 |
- Acierto real: 26-31 %, no 84 %.
- Examen: ninguna aprueba (tal cual: PF 2017-21 < 1,2, ganancia anual/caída 0,38, PF 2022-23 < 1,1; afinada: ganancia anual/caída 0,92 y pierde en el ciego).
- 6.672 variantes probadas. De las 100 mejores en 2017-23, 9 de las 10 primeras pierden desde 2024. En ES pierde en 2017-21 y 2022-23 (PF 0,8).
- Correlación diaria con Zona A: ~0.
