# Resumen del minero, 2026-12-23

## Datos
- NQ: 22737 barras nuevas, hasta 2026-12-22 23:11:00 (extra, github_nqdata, yfinance)
- ES: 9876 barras nuevas, hasta 2026-12-22 23:11:00 (extra, yfinance)
- YM: 9734 barras nuevas, hasta 2026-12-22 23:11:00 (extra, yfinance)
- BTC: 1440 barras nuevas, hasta 2026-12-22 18:59:00 (binance)
- ETH: 1440 barras nuevas, hasta 2026-12-22 18:59:00 (binance)
- EURUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- GBPUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- USDJPY: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)

## Estrategias activas y retiradas hoy

| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |
| --- | --- | --- | --- | --- |
| ruptura_gap_ruido_M15 | incubando | 51 | 12 | -1013 |
| tendencia_tras_gap_M30 | incubando | 51 | 12 | 607 |
| zona_de_ruido_A | confirmada | 51 | 47 | 4214 |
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
| gen_4dfa6856be | incubando | 0 | 0 | 0 |
| VWAP_Dual_M5 | incubando | 0 | 0 | 0 |
| VWAP_Dual_M15 | incubando | 0 | 0 | 0 |

- ruptura_gap_ruido_M15: ALERTA, peor de lo esperado: 51 sesiones en papel: acumulado -1013 USD (esperado 668, malo -641); caída -1550 (límite -1142) | 12 operaciones en 51 sesiones, consistencia 3 %; faltan unas 102 sesiones para 30 operaciones
- tendencia_tras_gap_M30: incubación superada: 51 sesiones en papel: acumulado 607 USD (esperado 553, malo -595); caída -375 (límite -1026) | 12 operaciones en 51 sesiones, consistencia 63 %; faltan unas 71 sesiones para 30 operaciones
- zona_de_ruido_A: incubación superada: 51 sesiones en papel: acumulado 4214 USD (esperado 1211, malo -1376); caída -955 (límite -2390) | se comporta como su historial con 47 operaciones: etapa 3, lista para 1 micro o evaluación barata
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
- gen_4dfa6856be: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 128 sesiones para 30 operaciones
- VWAP_Dual_M5: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 37 sesiones para 30 operaciones
- VWAP_Dual_M15: sin sesiones en papel todavía | 0 operaciones en 0 sesiones, consistencia 50 %; faltan unas 31 sesiones para 30 operaciones

## Búsqueda
- Evaluadas 474, aprobadas 14, PBO del lote 0.15714285714285714
- Nuevas en incubación: ninguna

## Afinado
- ruptura_gap_ruido_M15: 14211 ensayos, afinando
- Versión final: 88f5440416
- Cambios: zona de ruido 1,15× con 38 días (antes 1,15× y 24); entradas de 09:45 a 12:00; stop a 2,5 ATR; trailing desde 2,51 ATR a 2,3 ATR

## Biblioteca
- 92 estrategias guardadas, 0 nuevas hoy, 9 puntuadas por uso