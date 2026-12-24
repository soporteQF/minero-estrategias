# Cruce de la EMA 9 con el VWAP (segundo reel), 24-dic-2026

**Veredicto:** tal cual pierde. Afinada en NQ de 15 minutos aprueba el examen y sirve sobre todo para evaluación.
No conviene juntarla con Zona de ruido A en la misma cuenta.

## Reglas del reel (velas de 3 minutos; subtítulos y pantalla, sin audio)
1. **Cruce:** la EMA 9 pasa por encima del VWAP para largos, por debajo para cortos.
2. **Confirmación:** esperar que una vela completa cierre más allá del VWAP.
3. **Entrada:** no perseguirla; entrar cuando el precio vuelve a la EMA.
4. **Salida:** cuando una vela cierra al otro lado de la EMA.

- **Horario:** 9:30 a 16:00 de Nueva York (sale de la guía del autor).
- **Lo que no dice:** stop, objetivo, mercado (el gráfico es de una acción) ni desde qué hora ancla el VWAP. Usé un stop
  de seguridad de 3 ATR y probé el VWAP desde las 18:00 y desde las 9:30.
- **Lo que promete:** $101.291 en noviembre de 2026 con 299 operaciones. Es una captura de todas sus operaciones, no de
  esta regla, y no se puede comprobar.
- No hubo que reemplazar nada: la EMA y el VWAP están en TradingView gratis.

## Resultados (perfil dinero_real, 1 micro, costos incluidos; factor de beneficio)
| | 2017-21 | 2022-23 | 2024-hoy | Examen |
|---|---|---|---|---|
| Tal cual, NQ 3 min, VWAP 18:00 | 0,81 | 0,55 | 0,99 (-$201) | no |
| Igual, sin costos | 0,95 | 0,59 | 1,08 | |
| Tal cual, NQ 3 min, VWAP 9:30 | 0,86 | 0,81 | 0,94 | no |
| Tal cual, ES 3 min | 0,43 | 0,53 | 0,53 | no |
| Afinada 1: 30 min, EMA 5, retesteo | 2,07 | 1,75 | 1,03 (+$650, caída $4.016) | **no, falla desde 2024** |
| **Afinada 2: 15 min, EMA 9, cruce** | **1,61** (481 ops) | **1,50** (210) | **1,32** (290, +$9.753, caída $2.097) | **sí, las 15 obligatorias** |
| La afinada 2 sin el filtro de ruido | 1,43 | 1,36 | 1,12 (+$6.106, caída $4.064) | sí |
| Zona de ruido A, mismos datos | 1,41 | 1,40 | 1,43 (+$19.183, caída $2.747) | sí |

## La versión que aprueba (EMA_VWAP_cruce_M15)
- NQ, velas de 15 minutos, VWAP anclado a las 9:30, EMA 9.
- La EMA cruza el VWAP después de 4 velas o más al otro lado, y una vela cierra más allá de los dos.
- Esa vela también cierra fuera de una banda de ruido de 0,5 (la misma idea de Zona A, más angosta).
- Entra a mercado en la vela siguiente, máximo una operación al día, última entrada 15:30, cierre 15:58.
- Stop de 2 ATR, objetivo de 3 veces el riesgo, o salida cuando una vela cierra al otro lado de la EMA 30.
- **Cambios contra el reel:** 15 minutos en vez de 3, entra en la confirmación y no en el retesteo, y sale más tarde.

## Cómo se eligió, y qué tan en serio tomarla
- Unas 96.000 pruebas, solo con 2017-23, y la mediana de las vecinas como criterio. Las candidatas y su orden quedaron
  anotados antes de mirar 2024 en adelante.
- **La primera de la lista (30 minutos) falló desde 2024.** La que aprueba era la segunda, la más parecida al reel. Eso le
  quita algo de valor a la prueba.
- A favor: de las 113 finalistas de 15 minutos, 96 % gana desde 2024 (PF mediano 1,34). En 5 y 30 minutos también aguanta
  (1,36 y 1,49 desde 2024). Gana 2024, 2025 y 2026. ES: 1,22 y 1,28 desde 2024.
- En contra: es sensible a sus piezas. Desde 2024, con EMA 13 da 1,12, con EMA 20 da 1,07 y con el VWAP de las 18:00 da
  1,01. YM no gana en 2017-23 (0,97). El Sharpe deflactado queda en 0,46 (informativo, ideal 0,95). La probabilidad de que
  la media real desde 2024 sea <= 0 es 4 %. En 2023 quedó en cero.
- El cruce sí aporta: solo el filtro de ruido, con las mismas salidas, da 1,16 / 1,11 / 1,13.

## Contra lo que ya está en papel
- **Zona A:** correlación diaria 0,44 en 2017-23 y 0,64 desde 2024. Los días en que operan las dos, 99 % va al mismo lado.
  Juntas desde 2024 no mejoran el Sharpe (1,27 contra 1,31 de Zona A sola), con la caída subiendo de $2.747 a $4.094.
- **La más parecida:** gen_33492ca588 (ruptura del máximo nocturno), 0,58 en todo el periodo. El tope para entrar a papel es
  0,60, así que entra por poco.
- **VWAP Dual M5:** 0,30. **VWAP Wave:** 0,29 en 2017-23 y 0,20 desde 2024.

## Por uso (medido desde 2024)
| | Esta | Zona A | VWAP Wave |
|---|---|---|---|
| Evaluación, puntaje de la mejor firma | 44,7 (NYS Thunder: pasa 49 % en 22 sesiones) | 40,4 | 41,6 |
| Fondeada, cobrado medio | $6.106 | $10.283 | $5.000 |
| Capital propio, puntaje | 17,9 | 32,7 | 16,9 |

- Quedaría cerca del puesto 4 de 94 de la biblioteca para evaluación y del 24 en los otros dos usos.
- Pasar 49 % quiere decir que la mitad de las evaluaciones se quema.
- Opera unas 2 veces por semana: juntar 30 operaciones en papel toma unas 78 sesiones.

## Programación
Bloque `emv` (`emv_st` para el stop) en `minero/indicators.py`, velas M3 en `minero/config.py`, pruebas en
`tests/test_ema_vwap.py`. En papel desde el 25-dic-2026 como EMA_VWAP_cruce_M15. El traductor a Pine todavía no conoce el bloque.
