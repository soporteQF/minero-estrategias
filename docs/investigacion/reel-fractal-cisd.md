# Barrido de la vela de 1 hora y CISD (tercer reel, dc_sniperflow), 25-dic-2026

**Veredicto:** tal cual pierde. Leída como "la vela de 1 hora barre, deja mecha y cierra dentro; se entra en la siguiente",
en la mañana de Nueva York y a favor de la tendencia, aprueba el examen. Sola es floja; su valor es que no se parece a
ninguna de las que están en papel.

## Reglas del reel (texto completo y pantalla; ejemplo en MNQ, 5 minutos con velas de 1 hora)
1. **C1:** cierra una vela de 1 hora; se marcan su máximo y su mínimo.
2. **Barrido:** la siguiente (C2) toma el mínimo.
3. **CISD:** una vela de 5 minutos cierra sobre la línea, que es la apertura de la racha bajista que hizo el barrido.
4. **Cierre dentro:** C2 cierra de vuelta dentro del rango de C1.
5. **Expansión:** C3 se expande. Objetivos -1, -2 y -2,5: el tramo del barrido proyectado desde el origen de la racha.

- **Comprobado:** con los datos del minero sale el mismo ejemplo (15-dic-2026, C2 de 20:00 a 21:00 NY, línea 25.889,75, -2 en
  26.141,5; el precio llegó a 26.143,25).
- **Lo que no dice:** entrada exacta, stop, horario, número de operaciones ni acierto. No promete resultados.
- **TradingView gratis:** todo se puede dibujar sin pagar (velas de 1 hora, EMA y VWAP). El reel anuncia el indicador DC
  SniperFlow, que no hizo falta; no se comprobó si es de pago.
- Es la misma idea que CRT (barrido de la vela previa), que en velas de 4 horas ya había salido sin ventaja.

## Resultados (perfil dinero_real, 1 micro, costos incluidos; factor de beneficio)
| | 2017-21 | 2022-23 | 2024-hoy | Examen |
|---|---|---|---|---|
| Tal cual, NQ, todo el día, objetivo -2 | 0,95 | 0,95 | 0,96 (acierto 43 %) | no |
| Igual, sin costos | 1,04 | 1,00 | 1,00 | |
| Tal cual, solo NY | 1,04 | 0,94 | 0,94 | no |
| Tal cual, ES | 0,80 | 0,79 | 0,91 | no |
| **Barrido_H1_cierre_dentro_M30** | **2,07** (293 ops) | **1,92** (108) | **1,34** (164, +$3.619, caída $2.401) | **sí, las obligatorias** |
| Zona de ruido A, mismos datos | 1,40 | 1,40 | 1,43 (+$19.363) | sí |

## Mecha y cierre dentro, por sesión (5 minutos, sin exigir CISD, objetivo -2)
| Entradas (hora NY) | Sin mecha | Con mecha de 50 % o más |
|---|---|---|
| Asia, 20 a 24 | 1,03 / 0,95 / 0,95 | 1,04 / 0,98 / 1,22 |
| Londres, 2 a 5 | 0,99 / 0,93 / 0,95 | 0,99 / 0,96 / 1,04 |
| Nueva York, 9:30 a 11 | 1,27 / 0,82 / 1,01 | 1,38 / 0,98 / 1,28 |

La mecha ayuda en casi todas. Nueva York en la mañana es la mejor sesión, pero sin tendencia no gana en 2022-23.

## La versión que aprueba
- NQ, velas de 30 minutos, velas mayores de 1 hora de reloj.
- C2 barre un lado de C1 y cierra de vuelta dentro, con una mecha de al menos 20 % de su rango. El tramo del barrido mide
  entre 1 y 4 ATR.
- Solo a favor de la EMA de 200 velas de 30 minutos (compra encima, venta debajo).
- Entra a mercado al abrir la hora siguiente: en la práctica a las 11:00 o a las 12:00 NY. Máximo una por día.
- Stop detrás del barrido, objetivo -1, salida si una vela de 30 minutos cierra al otro lado del VWAP, trailing 2/2 ATR.
- **Cambios contra el reel:** no exige el CISD (exigirlo la empeora: 1,53 / 1,15 / 0,98), añade tendencia, mecha y horario.

## Cómo se eligió, y qué tan en serio tomarla
- Unas 77.000 pruebas, solo con 2017-23, y la mediana de las vecinas como criterio. La lista quedó anotada antes de mirar 2024.
- **La primera de la lista (orden límite en la línea CISD) falló desde 2024: 1,78 / 1,70 / 1,03.** Otras: espera el CISD en C3,
  1,96 / 1,81 / 1,10; entra directo en el CISD, 1,56 / 1,48 / 0,93; **Londres, 1,82 / 1,73 / 0,88**. La que aprueba no era la
  primera, y eso le quita valor a la prueba.
- En contra: de las 100 finalistas de esta idea solo 43 % gana desde 2024. Las 9 que entran al cierre de C2 ganan todas, con PF
  mediano 1,12. Pierde en 2024 (-$2.039) y gana en 2025 y 2026. ES no la confirma (0,83) y YM queda en cero (1,01). En M15 da
  1,02 desde 2024 y en H1 0,98. Sharpe deflactado 0,43 (informativo, ideal 0,95). Probabilidad de que la media real desde 2024
  sea <= 0: 12 %.
- A favor: el barrido aporta. La misma tendencia y horario sin barrido da 1,15 / 1,25 / 1,04. Las mechas de 0 a 50 % ganan en
  los tres periodos.
- **Al revés** (C2 cierra fuera y se sigue la ruptura) gana más, 1,53 / 1,44 / 1,14 sobre el máximo nocturno, pero repite lo
  que ya hay: 0,57 con Zona A y 0,50 con la ruptura del máximo nocturno.

## Otras medias, otros VWAP y la vela de las 10 (840 pruebas más, elegidas solo con 2017-23)
Todo lo demás igual a la versión que aprueba, en velas de 30 minutos.

| Hora de la vela que barre (NY) | Entrada | 2017-21 | 2022-23 | 2024-hoy |
|---|---|---|---|---|
| 9 a 10 | 10:00, al abrir la vela de las 10 | 1,25 | 0,96 | 0,89 |
| **10 a 11** | 11:00 | 2,46 | 1,37 | 1,14 (90 ops, +$983) |
| 11 a 12 | 12:00 | 1,40 | 2,80 | 1,69 (81 ops, +$2.927) |
| Las dos últimas (la versión elegida) | 11:00 o 12:00 | 2,07 | 1,92 | 1,34 |

| Filtro de tendencia, entradas 11:00 y 12:00 | 2017-21 | 2022-23 | 2024-hoy |
|---|---|---|---|
| Sin filtro | 1,71 | 1,23 | 1,07 |
| EMA 9 / 20 / 50 | 1,95 / 1,78 / 1,98 | 0,98 / 1,03 / 1,49 | 1,17 / 1,10 / 1,22 |
| EMA 100 / 150 | 2,01 / 2,11 | 1,68 / 1,79 | 1,22 / 1,19 |
| **EMA 200** | **2,07** | **1,92** | **1,34** |
| EMA 250 / 300 / 400 | 2,03 / 2,12 / 2,17 | 1,93 / 1,78 / 1,75 | 1,24 / 1,35 / 1,27 |
| VWAP desde 9:30 / desde 18:00 | 1,81 / 1,76 | 1,18 / 0,87 | 1,30 / 1,13 |
| VWAP desde 9:30 y EMA 200 juntos | 2,13 | 1,88 | 1,46 (90 ops) |

- **Salida:** VWAP de las 9:30, VWAP de las 18:00, EMA 9, 20, 50 o ninguna dan entre 1,73 y 2,07, entre 1,55 y 1,92, y entre
  1,24 y 1,56. La del VWAP de las 9:30 es la mejor en 2017-23.
- **Decisión:** se queda la EMA 200. Por la regla de vecinas la EMA 400 queda empatada (1,44 contra 1,42), sin mejora real.
- Los datos desde 2024 ya se habían visto para esta idea: cambiar ahora a lo que más rindió ahí (solo las 12:00, sin salida
  por VWAP o con los dos filtros) sería elegir mirando el resultado.

## Contra lo que ya está en papel
- Correlación diaria con Zona A: -0,05 en 2017-23 y -0,14 desde 2024. Con ninguna de las 19 pasa de 0,08.
- **Zona A + esta, desde 2024 (sesiones completas):** neto de $18.741 a $22.431, caída de $2.748 a $2.196, Sharpe de 1,32 a 1,54.
- **Sola:** puesto 93 de 99 en evaluación (28,5), 65 de 96 en fondeada, 59 de 99 en capital propio.
- Opera poco: juntar 30 operaciones en papel toma unas 135 sesiones, más de seis meses.

## Programación
Bloque `cisd` (`cisd_st`, `cisd_lv`, `cisd_tg`) en `minero/indicators.py`; pruebas en `tests/test_cisd.py`. En papel desde el
25-dic-2026 como Barrido_H1_cierre_dentro_M30. En las órdenes límite, el
stop y el objetivo por nivel ahora se miden desde el precio de la orden. El traductor a Pine todavía no conoce el bloque.
