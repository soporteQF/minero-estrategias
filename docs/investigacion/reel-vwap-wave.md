# "VWAP Wave System" (reel de traderdrysdale), 24-dic-2026

## Reglas del reel (NQ, velas de 5 minutos; subtítulos y pantalla, sin audio)
1. **Bandas del VWAP:** precio aceptado fuera de las bandas = descubrimiento, solo a favor. Precio rotando dentro = balance, solo contra los extremos.
2. **Nivel:** esperar la banda o el VWAP.
3. **Comportamiento:** ver si el precio acepta o rechaza el nivel.
4. **Flujo de órdenes:** delta y cinta tienen que apuntar al mismo lado.
5. **Entrada:** primera señal de fuerza o debilidad, stop justo pasado el extremo de la vela. Objetivo: el VWAP en balance, nuevos máximos o mínimos en descubrimiento.

No da resultados. No dice el ancho de las bandas, cuánto dura la "aceptación" ni el horario. Supuestos: 1 desviación (el valor de
su indicador en TradingView), VWAP desde las 18:00 (el video ya muestra bandas a las 9:00), 3 cierres fuera = aceptación.

## Reemplazo del flujo de órdenes
- **Delta:** volumen de cada vela de 1 minuto con el signo de la vela, sumado. No es el delta por agresor.
- **Cinta:** volumen de la vela contra su media de 20.
- Se pierde: absorción, órdenes grandes sueltas y lo que pasa dentro del minuto.

## Resultados (perfil dinero_real, 1 micro, costos incluidos)
| | 2017-21 | 2022-23 | 2024-hoy | Examen |
|---|---|---|---|---|
| Solo las dos jugadas del reel | PF 1,02 | 0,94 | 1,07 | no |
| Tal cual con las 4 jugadas de su guía | 0,98 | 0,89 | 0,96 | no |
| Igual, con delta aproximado >= 0,2 | 0,99 | 0,90 | 0,92 | no |
| **Afinada: retesteo a favor, M15** | **1,88** (472 ops) | **1,82** (211) | **1,25** (295, +$5.615, caída $2.476) | **sí, las 15 obligatorias** |
| Zona de ruido A, mismos datos | 1,41 | 1,40 | 1,43 (+$19.183, caída $2.747) | sí |

- Por jugada (2017-21 / 2022-23): continuación 1,06 / 0,97; contra el extremo 0,92 / 0,78; rebote en VWAP 0,87 / 0,78; vuelta al valor 0,84 / 0,88.
- El delta y el volumen aproximados sí suman en la afinada: sin ellos, 1,28 / 1,32 / 1,07.
- La elegida salió de ~18.000 variantes, solo con 2017-23 y por la mediana de sus vecinas. De las 60 finalistas, 95 % gana desde 2024 (PF mediano 1,20).
- Avisos: 2026 va en cero (-$49), Sharpe deflactado 0,89 (informativo, ideal 0,95), y en 2024+ la probabilidad de que la media real sea <= 0 es 8 %.
- ES: 1,20 en 2017-23 y 0,99 desde 2024. YM: 1,13 (sus datos llegan a marzo de 2024).
- Correlación diaria con Zona A: 0,34 (0,20 desde 2024); en los días en que operan las dos, 97 % va para el mismo lado.
- Juntas desde 2024: +$24.798, Sharpe 1,45 (Zona A sola 1,35), pero la caída sube a $4.291.
- Por uso, medido desde 2024: evaluación 41,6 % de pasar en Alpha Zero 50K (Zona A, 41,6 %); fondeada y capital propio, bastante peor que Zona A.
- 30 sesiones (24-jun a 2-ago de 2024) no traen volumen: ahí la afinada no opera.

## Programación
Bloque `vww` (`vww_st` stop, `vww_tg` objetivo), `vwb_up`/`vwb_dn`, `delta`, `vrel`; stop y objetivo aceptan `{"nivel": ...}`. Ver `_vww` en
`minero/indicators.py` y `tests/test_vwap_wave.py`. Para pasarla a la biblioteca falta llevar esto a main; el traductor a Pine todavía no conoce el bloque.
