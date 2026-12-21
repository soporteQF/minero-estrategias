# Resumen del minero, 2026-12-21

## Datos
- NQ: 20206 barras nuevas, hasta 2026-12-21 02:38:00 (extra, yfinance)
- ES: 7345 barras nuevas, hasta 2026-12-21 02:38:00 (extra, yfinance)
- YM: 7232 barras nuevas, hasta 2026-12-21 02:37:00 (extra, yfinance)

## Estrategias activas y retiradas hoy

| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |
| --- | --- | --- | --- | --- |
| ruptura_gap_ruido_M15 | incubando | 49 | 12 | -1035 |
| tendencia_tras_gap_M30 | viva | 49 | 12 | 621 |
| zona_de_ruido_A | viva | 49 | 47 | 4348 |

- ruptura_gap_ruido_M15: ALERTA, peor de lo esperado: 49 sesiones en papel: acumulado -1035 USD (esperado 645, malo -652); caída -1584 (límite -1128)
- tendencia_tras_gap_M30: incubación superada: 49 sesiones en papel: acumulado 621 USD (esperado 527, malo -579); caída -383 (límite -1005)
- zona_de_ruido_A: incubación superada: 49 sesiones en papel: acumulado 4348 USD (esperado 1128, malo -1394); caída -1139 (límite -2339)

## Búsqueda
- Evaluadas 475, aprobadas 15, PBO del lote 0.24285714285714285
- Nuevas en incubación: ninguna

## Afinado
- zona_de_ruido_A: 12164 ensayos, afinando
- Versión final: 569b94c4a4
- Cambios: entradas de 10:00 a 15:29; cierre a las 15:30; objetivo a 4,25 veces el riesgo; sale tras 12 velas