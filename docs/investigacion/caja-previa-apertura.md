# Caja previa a la apertura (reel de @fxgerardgarcia)

El video entra en la ruptura del rango anterior a las 9:30, promedia una vez en contra y suma a favor. Tal cual, con costos, queda en cero
(factor de beneficio desde 2024: 0,96 a 1,04 según la caja). Promediar en contra resta en todas las cajas probadas.

## La versión que aprueba: Caja_previa_apertura_M5
- NQ. Máximo y mínimo de 8:00 a 9:30 (hora de Nueva York).
- Solo compras si a las 9:30 el precio está por encima de donde abrió la noche (18:00); solo ventas si está por debajo.
- No opera si la caja mide más de 1,2 veces la mediana de las últimas 20.
- Orden stop en el borde hasta las 11:00, una al día. Stop 0,7 %, objetivo 4 veces el riesgo, cierre 15:55.

| Periodo del examen | Factor de beneficio | Operaciones |
|---|---|---|
| IS | 1,31 | 636 |
| OOS | 1,34 | 257 |
| Ciego | 1,23 | 370 (+$12.750, caída $5.650) |

## Qué tan en serio tomarla
- 52.768 pruebas, solo con 2017-23. Esta es la elegida de 1 + 1 a favor sin la suma, porque el motor no suma posiciones.
- Con la suma a favor mejora (1,32 desde 2024 contra 1,21); esa parte no está en el minero.
- **En contra:** ES y YM pierden (0,93). Sharpe deflactado 0,15, muy por debajo de 0,95.
- Comparada con Zona de ruido A gana cerca de la mitad por la misma caída. Correlación de 0,20 a 0,28. Uso: capital propio, no evaluación.

## Programación
Bloque `previa` (`previa_h`, `previa_l`) en `minero/indicators.py` y pruebas en `tests/test_previa.py`. El traductor a Pine todavía no lo conoce.
