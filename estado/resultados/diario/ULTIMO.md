# Resumen del minero, 2026-12-22

## Datos
- NQ: 21569 barras nuevas, hasta 2026-12-22 02:43:00 (extra, github_nqdata, yfinance)
- ES: 8708 barras nuevas, hasta 2026-12-22 02:43:00 (extra, yfinance)
- YM: 8576 barras nuevas, hasta 2026-12-22 02:43:00 (extra, yfinance)
- BTC: 4906759 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- ETH: 4906758 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- EURUSD: 3621704 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- GBPUSD: 3620261 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- USDJPY: 3620038 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)

## Estrategias activas y retiradas hoy

| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |
| --- | --- | --- | --- | --- |
| ruptura_gap_ruido_M15 | incubando | 50 | 12 | -1022 |
| tendencia_tras_gap_M30 | viva | 50 | 12 | 612 |
| zona_de_ruido_A | viva | 50 | 47 | 4242 |

- ruptura_gap_ruido_M15: ALERTA, peor de lo esperado: 50 sesiones en papel: acumulado -1022 USD (esperado 660, malo -652); caída -1564 (límite -1139)
- tendencia_tras_gap_M30: incubación superada: 50 sesiones en papel: acumulado 612 USD (esperado 542, malo -566); caída -378 (límite -1015)
- zona_de_ruido_A: incubación superada: 50 sesiones en papel: acumulado 4242 USD (esperado 1166, malo -1390); caída -1146 (límite -2364)

## Búsqueda
- Evaluadas 477, aprobadas 0, PBO del lote 0.5571428571428572
- Nuevas en incubación: ninguna

## Afinado
- ruptura_gap_ruido_M15: 2017 ensayos, afinando
- Versión final: 9f24e23633
- Cambios: zona de ruido 1,15× con 37 días (antes 1,15× y 24); entradas de 09:45 a 12:00; stop a 2,5 ATR; trailing desde 2,5 ATR a 2,3 ATR

## Biblioteca
- 33 estrategias guardadas, 0 nuevas hoy, 0 puntuadas por uso