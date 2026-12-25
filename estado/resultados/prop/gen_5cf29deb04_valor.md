# Estrategia gen_5cf29deb04_valor por tipo de cuenta (2026-12-25)

Tamaño estándar 50K. Manejo elegido en 2017-2023; las cifras 'ciego' son de 2024-hoy, nunca usadas para elegir.

| Cuenta | Manejo eval (micros / stop / meta) | Pasa % (ciego) | Sesiones para pasar | Quema eval % | Manejo fondeada | Cobra % si pasa (ciego) | Cobrado medio por cuenta comprada (ciego) | Valor esperado con precio (ciego) |
|---|---|---|---|---|---|---|---|---|
| MyFundedPerps 1-Step Elite 3% DLL 50K (perpetuos cripto) | 6 / 0 / 0 | 20.9 | 52 | 65.1 | no simulada | s/d | s/d | -435 |
| Tradeify Tradeify Perps 50K (perpetuos cripto) | 8 / 0 / 0 | 26.8 | 40 | 65.5 | no simulada | s/d | s/d | -387 |

Dinero real: 1 micro gana ~1,326 USD/año esperados y el peor drawdown del 95% de los años es ~1,525 USD. Para que ese drawdown no pase del 20% del capital hacen falta ~7,625 USD por micro (con 10,000: 1 micros).

## Lo que no está verificado en cada regla

**MyFundedPerps 1-Step Elite 3% DLL 50K (perpetuos cripto)**
- fondeada: Drawdown y reparto exactos de la fondeada no estaban en lo leído ('hasta 90%').
- perdida_diaria.tipo: No dice si tocarla rompe la cuenta; se asume que sí (lo más estricto).

**Tradeify Tradeify Perps 50K (perpetuos cripto)**
- fondeada: Las reglas de la cuenta fondeada no estaban en lo leído; no se simula la fase fondeada.
- perdida_diaria.tipo: Dice 'soft breach'; se interpreta como pausa del día.
