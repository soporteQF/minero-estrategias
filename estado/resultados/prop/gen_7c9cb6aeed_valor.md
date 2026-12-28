# Estrategia gen_7c9cb6aeed_valor por tipo de cuenta (2026-12-28)

Tamaño estándar 50K. Manejo elegido en 2017-2023; las cifras 'ciego' son de 2024-hoy, nunca usadas para elegir.

| Cuenta | Manejo eval (micros / stop / meta) | Pasa % (ciego) | Sesiones para pasar | Quema eval % | Manejo fondeada | Cobra % si pasa (ciego) | Cobrado medio por cuenta comprada (ciego) | Valor esperado con precio (ciego) |
|---|---|---|---|---|---|---|---|---|
| Alpha Futures Standard 50K | 3 / 0 / 1050 | 39.2 | 48 | 56.8 | 2 / 0 / 800 | 53.7 | 511 | 161 |
| Alpha Futures Zero 50K | 3 / 0 / 1050 | 37.7 | 49 | 58.1 | 2 / 0 / 800 | 52.6 | 431 | -30 |
| Apex Trader Funding 50K EOD (productos 2026) -> Performance Account | 2 / 0 / 1500 | 40.3 | 65 | 42.7 | 3 / 1000 / 1000 | 39.9 | 451 | s/d |
| FTMO FTMO Challenge 1-Step 50K (CFD) | 3 / 0 / 2500 | 30.5 | 73 | 43.3 | 2 / 0 / 0 | 98.0 | 1,458 | s/d |
| FTMO FTMO Challenge 2-Step 50K (CFD) | 3 / 0 / 0 | 27.2 | 120 | 9.0 | 3 / 1750 / 0 | 97.1 | 1,793 | s/d |
| Lucid Trading LucidFlex 50K | 2 / 700 / 1140 | 38.5 | 66 | 39.7 | 4 / 0 / 0 | 41.5 | 708 | s/d |
| NYS Markets The Thunder (futuros) 50K | 2 / 0 / 0 | 42.9 | 68 | 29.5 | 2 / 0 / 300 | 65.5 | 562 | s/d |
| The5ers High Stakes 2-Step 50K (CFD) | 3 / 0 / 0 | 27.2 | 120 | 9.0 | 3 / 1750 / 0 | 97.5 | 1,800 | s/d |
| Topstep Trading Combine 50K -> Express Funded Account (camino Standard) | 2 / 700 / 1500 | 40.4 | 64 | 41.2 | 2 / 700 / 0 | 74.3 | 600 | 348 |
| Tradeify Select 50K -> Select Flex | 2 / 700 / 1140 | 38.5 | 66 | 39.7 | 6 / 0 / 0 | 28.0 | 756 | s/d |

Dinero real: 1 micro gana ~4,002 USD/año esperados y el peor drawdown del 95% de los años es ~2,137 USD. Para que ese drawdown no pase del 20% del capital hacen falta ~10,685 USD por micro (con 10,000: 0 micros).

## Lo que no está verificado en cada regla

**Alpha Futures Standard 50K**
- fondeada.pago.pct_beneficio: La página Standard no dice qué parte del beneficio se puede retirar; se usa 50% como en Zero.
- precio.activacion: No se leyó la cuota de activación del plan Standard.
- fondeada.escalado: Hay escalado en fondeada pero sus pasos no están en lo leído.

**Alpha Futures Zero 50K**
- fases[0].perdida_diaria: La página dice Daily Loss Guard 1,000 sin aclarar si aplica en evaluación; se aplica (lo más estricto).

**Apex Trader Funding 50K EOD (productos 2026) -> Performance Account**
- fases[0].objetivo: La página de evaluaciones EOD no se pudo leer; 3,000 sale del ejemplo oficial del drawdown (bloqueo en 53,000).
- fases[0].contratos_max_micro: Se usa el de la evaluación intradía 50K (6 minis); el de EOD no se pudo leer.
- fondeada.contratos_max_micro: Límites y niveles de la PA no publicados en lo leído.
- fondeada.perdida_diaria.niveles: Niveles 1-2: 1,000; nivel 3: 2,000; nivel 4 (6,000+): 3,000. No se leyó dónde empieza el nivel 3; se usa 1,000 hasta 6,000.
- fondeada.pago.max: 1,500 es el tope del primer pago; los siguientes no se leyeron y se usa el mismo.
- precio: El selector de precios carga con JavaScript.

**FTMO FTMO Challenge 1-Step 50K (CFD)**
- precio: No se pudo leer.
- fondeada: Se asume que la cuenta FTMO 1-Step mantiene las reglas del challenge.
- drawdown.lock_ganancia: No se describe bloqueo del trailing.

**FTMO FTMO Challenge 2-Step 50K (CFD)**
- precio: La página de precios no se pudo leer.
- fondeada.drawdown: Se asume que la cuenta FTMO mantiene 5%/10% como en el challenge.
- fondeada.pago.ciclo_sesiones: Primer retiro desde el día 14 tras el primer trade, luego a pedido; se simula un retiro cada 10 sesiones.
- tamano_contrato: Se mide en micros de NQ equivalentes; el tamaño real del lote del US100 en FTMO no se leyó.

**Lucid Trading LucidFlex 50K**
- precio: La tienda carga el precio con JavaScript; no se pudo leer.
- fases[0].dias_min: No hay mínimo escrito; con 40% de consistencia hacen falta al menos 3 días con ganancia.

**NYS Markets The Thunder (futuros) 50K**
- firma: Se asume que 'NYS' es NYS Markets; confirmar.
- precio: Solo se muestra al pagar.
- fondeada.pago.objetivo_primer_pago: Dice 'objetivo 3% en fondeada'; se interpreta como beneficio mínimo de 1,500 antes del primer pago.
- fondeada.drawdown.lock_ganancia: No describe bloqueo; se asume que sigue subiendo.

**The5ers High Stakes 2-Step 50K (CFD)**
- precio: La página solo muestra el precio de 2.5K.
- fondeada.pago.ciclo_sesiones: Frecuencia de pago no publicada en lo leído; se simula cada 10 sesiones.
- fondeada.drawdown: La FAQ no distingue evaluación y fondeada; se asumen las mismas.

**Topstep Trading Combine 50K -> Express Funded Account (camino Standard)**
- fondeada.escalado: La tabla de escalado de la XFA 50K solo está en una imagen; se usa el máximo de 50 micros. Revisar antes de operar.
- fondeada.drawdown.lock_ganancia: No dice dónde deja de subir el MLL antes del primer pago; se asume que sigue subiendo (lo más estricto).

**Tradeify Select 50K -> Select Flex**
- precio: Los artículos de ayuda no muestran precio.
- fondeada.contratos_max_micro: Lo leído no da el límite de la fondeada; se usa el de la evaluación (40 micros).
- fondeada.pago.min: No se leyó un retiro mínimo.
