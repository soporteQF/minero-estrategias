# Resumen del minero, 2026-12-22

## Datos
- NQ: 22305 barras nuevas, hasta 2026-12-22 14:59:00 (extra, yfinance)
- ES: 9444 barras nuevas, hasta 2026-12-22 14:59:00 (extra, yfinance)
- YM: 9310 barras nuevas, hasta 2026-12-22 14:59:00 (extra, yfinance)
- BTC: 0 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- ETH: 0 barras nuevas, hasta 2026-12-21 18:59:00 (binance)
- EURUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- GBPUSD: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)
- USDJPY: 0 barras nuevas, hasta 2026-11-13 16:58:00 (histdata)

## Estrategias activas y retiradas hoy

| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |
| --- | --- | --- | --- | --- |
| ruptura_gap_ruido_M15 | incubando | 51 | 12 | -1015 |
| tendencia_tras_gap_M30 | incubando | 51 | 12 | 608 |
| zona_de_ruido_A | viva | 51 | 47 | 4228 |
| gen_03bdda1a93 | incubando | 2 | 0 | 0 |

- ruptura_gap_ruido_M15: ALERTA, peor de lo esperado: 51 sesiones en papel: acumulado -1015 USD (esperado 668, malo -641); caída -1553 (límite -1142) | evidencia -0.58 de 4.4 para confirmar (retiro bajo -1.6), 12 operaciones en 51 sesiones; si rinde como prometía, confirmarla toma unas 985 sesiones
- tendencia_tras_gap_M30: incubación superada: 51 sesiones en papel: acumulado 608 USD (esperado 553, malo -595); caída -376 (límite -1026) | evidencia 0.25 de 4.4 para confirmar (retiro bajo -1.6), 12 operaciones en 51 sesiones; si rinde como prometía, confirmarla toma unas 1153 sesiones
- zona_de_ruido_A: incubación superada: 51 sesiones en papel: acumulado 4228 USD (esperado 1211, malo -1376); caída -955 (límite -2390) | evidencia 0.53 de 4.4 para confirmar (retiro bajo -1.6), 47 operaciones en 51 sesiones; si rinde como prometía, confirmarla toma unas 1543 sesiones
- gen_03bdda1a93: 2 sesiones en papel: acumulado 0 USD (esperado 0, malo -293); caída 0 (límite -302) | evidencia -0.00 de 4.4 para confirmar (retiro bajo -1.6), 0 operaciones en 2 sesiones; si rinde como prometía, confirmarla toma unas 2462 sesiones

## Búsqueda
- Evaluadas 474, aprobadas 0, PBO del lote 0.3142857142857143
- Nuevas en incubación: ninguna

## Afinado
- ruptura_gap_ruido_M15: 4018 ensayos, afinando
- Versión final: c31eea65a6
- Cambios: zona de ruido 1,15× con 37 días (antes 1,15× y 24); entra 0,2 ATR más allá del borde; entradas de 09:45 a 12:00; stop a 2,5 ATR; trailing desde 2,5 ATR a 2,3 ATR

## Biblioteca
- 75 estrategias guardadas, 0 nuevas hoy, 40 puntuadas por uso