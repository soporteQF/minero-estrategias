# Resumen del minero, 2026-12-22

## Datos
- NQ: 22365 barras nuevas, hasta 2026-12-22 15:59:00 (extra, yfinance)
- ES: 9504 barras nuevas, hasta 2026-12-22 15:59:00 (extra, yfinance)
- YM: 9370 barras nuevas, hasta 2026-12-22 15:59:00 (extra, yfinance)
- BTC: 0 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- ETH: 0 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- EURUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- GBPUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- USDJPY: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)

## Estrategias activas y retiradas hoy

| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |
| --- | --- | --- | --- | --- |
| ruptura_gap_ruido_M15 | incubando | 51 | 12 | -1018 |
| tendencia_tras_gap_M30 | incubando | 51 | 12 | 610 |
| zona_de_ruido_A | confirmada | 51 | 48 | 4054 |
| gen_03bdda1a93 | incubando | 2 | 0 | 0 |
| gen_7c9cb6aeed | incubando | 0 | 0 | 0 |
| gen_6601edd69c | incubando | 0 | 0 | 0 |
| gen_b834892497 | incubando | 0 | 0 | 0 |
| gen_33492ca588 | incubando | 0 | 0 | 0 |
| gen_a0dca348b4 | incubando | 0 | 0 | 0 |
| gen_e463d7b7b4 | incubando | 0 | 0 | 0 |
| gen_68e258765c | incubando | 0 | 0 | 0 |
| gen_44351388a3 | incubando | 0 | 0 | 0 |
| gen_ff8e8f18c4 | incubando | 0 | 0 | 0 |

- ruptura_gap_ruido_M15: ALERTA, peor de lo esperado: 51 sesiones en papel: acumulado -1018 USD (esperado 668, malo -641); caída -1557 (límite -1142) | 12 operaciones en 51 sesiones, consistencia 3 %; faltan unas 102 sesiones para 30 operaciones
- tendencia_tras_gap_M30: incubación superada: 51 sesiones en papel: acumulado 610 USD (esperado 553, malo -595); caída -377 (límite -1026) | 12 operaciones en 51 sesiones, consistencia 63 %; faltan unas 71 sesiones para 30 operaciones
- zona_de_ruido_A: incubación superada: 51 sesiones en papel: acumulado 4054 USD (esperado 1211, malo -1376); caída -1148 (límite -2390) | se comporta como su historial con 48 operaciones: etapa 3, lista para 1 micro o evaluación barata
- gen_03bdda1a93: 2 sesiones en papel: acumulado 0 USD (esperado 0, malo -293); caída 0 (límite -302) | 0 operaciones en 2 sesiones, consistencia 46 %; faltan unas 139 sesiones para 30 operaciones
- gen_7c9cb6aeed: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 132 sesiones para 30 operaciones
- gen_6601edd69c: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 122 sesiones para 30 operaciones
- gen_b834892497: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 180 sesiones para 30 operaciones
- gen_33492ca588: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 53 sesiones para 30 operaciones
- gen_a0dca348b4: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 101 sesiones para 30 operaciones
- gen_e463d7b7b4: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 146 sesiones para 30 operaciones
- gen_68e258765c: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 138 sesiones para 30 operaciones
- gen_44351388a3: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 185 sesiones para 30 operaciones
- gen_ff8e8f18c4: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 97 sesiones para 30 operaciones

## Búsqueda
- Evaluadas 467, aprobadas 6, PBO del lote 0.5571428571428572
- Nuevas en incubación: gen_68e258765c, gen_44351388a3, gen_ff8e8f18c4

## Afinado
- ruptura_gap_ruido_M15: 10090 ensayos, afinando
- Versión final: d8bed932d6
- Cambios: zona de ruido 1,15× con 37 días (antes 1,15× y 24); entra 0,2 ATR más allá del borde; entradas de 09:45 a 12:00; stop a 2,6 ATR; trailing desde 2,9 ATR a 2,3 ATR

## Biblioteca
- 81 estrategias guardadas, 0 nuevas hoy, 5 puntuadas por uso