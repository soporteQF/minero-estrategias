# Estrategia zona_de_ruido_A_mitad_valor por tipo de cuenta (2026-12-31)

Tamaño estándar 50K. Manejo elegido en 2017-2023; las cifras 'ciego' son de 2024-hoy, nunca usadas para elegir.

| Cuenta | Manejo eval (micros / stop / meta) | Pasa % (ciego) | Sesiones para pasar | Quema eval % | Manejo fondeada | Cobra % si pasa (ciego) | Cobrado medio por cuenta comprada (ciego) | Valor esperado con precio (ciego) |
|---|---|---|---|---|---|---|---|---|
| Alpha Futures Standard 50K | 2.0 / 0 / 1050 | 50.8 | 45 | 46.1 | 2.0 / 0 / 800 | 62.1 | 1,272 | 926 |
| Alpha Futures Zero 50K | 2.0 / 0 / 1050 | 53.0 | 45 | 43.7 | 2.0 / 0 / 800 | 62.1 | 1,084 | 622 |
| Apex Trader Funding 50K EOD (productos 2026) -> Performance Account | 2.0 / 400 / 1050 | 42.1 | 48 | 54.6 | 2.0 / 0 / 500 | 58.2 | 1,190 | s/d |
| FTMO FTMO Challenge 1-Step 50K (CFD) | 4.0 / 1000 / 2375 | 51.9 | 42 | 43.8 | 2.0 / 0 / 0 | 95.4 | 3,084 | s/d |
| FTMO FTMO Challenge 2-Step 50K (CFD) | 4.0 / 1750 / 0 | 60.7 | 72 | 27.6 | 4.0 / 1750 / 0 | 91.8 | 6,251 | s/d |
| Lucid Trading LucidFlex 50K | 2.0 / 0 / 1140 | 49.2 | 45 | 47.6 | 4.0 / 400 / 0 | 40.0 | 558 | s/d |
| NYS Markets The Thunder (futuros) 50K | 2.0 / 875 / 1050 | 58.9 | 49 | 35.3 | 2.0 / 0 / 300 | 76.7 | 1,354 | s/d |
| The5ers High Stakes 2-Step 50K (CFD) | 4.0 / 1750 / 0 | 60.5 | 72 | 27.7 | 4.0 / 1750 / 0 | 91.4 | 6,213 | s/d |
| Topstep Trading Combine 50K -> Express Funded Account (camino Standard) | 2.0 / 0 / 1050 | 48.3 | 44 | 49.8 | 2.0 / 0 / 0 | 71.8 | 676 | 475 |
| Tradeify Select 50K -> Select Flex | 2.0 / 0 / 1140 | 49.2 | 45 | 47.6 | 10.0 / 0 / 0 | 21.3 | 1,341 | s/d |

Dinero real: 1 micro gana ~4,842 USD/año esperados y el peor drawdown del 95% de los años es ~2,903 USD. Para que ese drawdown no pase del 20% del capital hacen falta ~14,514 USD por micro (con 10,000: 0.0 micros).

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
