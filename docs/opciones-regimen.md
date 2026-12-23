# Cobertura de opciones de los dealers en el minero (23 dic 2026)

Idea de Miguel: operar futuros a favor de la cobertura que hacen los dealers de opciones.

## Datos
- GEX y DIX de SqueezeMetrics (S&P 500) y VIX, diario del 2 may 2011 al 6 nov 2026: copia pública del DIX.csv en
  GitHub (SheryarTahir/LCTL-SP500-Dataset), guardada en raw/opciones/espejo_lctl_DIX_VIX.csv. Desde esta sesión no
  se pudo bajar el DIX.csv oficial ni los archivos de Cboe (VIX9D, VIX3M, VVIX, SKEW, VXN, put/call, cadenas).
- SqueezeMetrics pasó buena parte de sus datos a su plan pago; falta confirmar que el DIX.csv gratis siga al día.
- Niveles por strike (gamma flip, muros) y efecto 0DTE: no hay historia gratis. Cboe publica la cadena del día con
  griegas e interés abierto; guardando una foto diaria desde ahora (data/opciones.py) se puede armar historia propia.
- Anti-futuro: el dato del día d solo se usa desde la sesión d+1 (regimen.por_sesion). Percentiles con ventana
  móvil de 252 días que termina en d.

## Resultados (NQ, IS 2017-21, OOS 2022-23, ciego 2024 al 6 nov 2026)
1. La gamma sí cambia el mercado: con gamma baja (tercil bajo de su año) el rango del NQ es 12-26 % mayor que su
   propia media de 20 días; con gamma alta, 5-10 % menor. Igual en los tres tramos y en ES.
2. La gamma no decide qué estrategias ganan: en 2017-21 las 92 de la biblioteca rendían más con gamma baja; en el
   ciego solo el 13 %. Filtros de gamma, VIX o DIX sobre las 5 activas: solo 3 mejoran IS y OOS, y 1 de 3 aguanta el
   ciego. Ningún filtro se aplica.
3. Reversión a la media en gamma alta (36 variantes, banda de ruido o VWAP): pierde en todos los tramos.
4. El DIX sí sirve para las compras: con DIX en la mitad alta de su año, el NQ sube en promedio +0,10 % de 9:30 a
   16:00; en la mitad baja baja (-0,04 % a -0,09 %). Pasa en los tres tramos. Las compras de 90-99 % de las 92
   estrategias rinden más esos días (PF mediano ciego 1,75 contra 1,04).
5. Estrategia nueva aprobada: Maximo_nocturno_DIX_M30 (compra sobre el máximo nocturno + 0,84 ATR, solo con DIX
   alto). PF 1,95 / 1,93 / 1,90, Sharpe 1,74 / 2,36 / 1,21, examen 16/16 (Sharpe deflactado 0,83). Sin el filtro de DIX:
   PF 1,54 / 1,49 / 1,33. Umbrales 0,33-0,67 todos mejoran (meseta). Correlación con zona A 0,41 (0,60 desde 2024).
6. Zona A con compras solo en DIX alto: PF sube en los tres tramos (1,53 / 1,41 / 1,52 contra 1,44 / 1,39 / 1,35), pero
   el Sharpe de IS y OOS no sube (opera menos). No se cambia sin el sí de Miguel.

## Búsquedas genéticas (4x40x12, 2 semillas por lado)
Con el bloque de régimen (peso 0,35): 30 aprobadas, 2 usan régimen. Sin él: 28. PF ciego mediano 1,15-1,20 con régimen
contra 1,25-1,32 sin él. El generador casi no elige el bloque; la mejora está en el DIX, no en la gamma.

## Sin mirar el futuro (comprobado)
- La fecha del DIX es el día de mercado: su cambio de precio se mueve con el cierre del NQ del mismo día
  (correlación 0,93; con el día siguiente -0,16).
- Cada sesión usa solo el dato de la sesión anterior; en 2.382 sesiones ninguna usa un dato de su mismo día.
- Si falta el dato de la sesión anterior (archivo sin actualizar), la condición da falso y la estrategia no opera.
- Con el DIX de antes de ayer la ventaja desaparece (PF 1,87 / 1,45 / 1,01): el efecto dura un día. Para operarla
  hace falta el dato de ayer antes de las 10:00 de Nueva York.

## En el trabajador (desde el 23 dic 2026)
- Cada corrida baja el DIX.csv oficial de SqueezeMetrics y los índices de Cboe (VIX, VIX9D, VIX3M, VIX6M, VVIX,
  SKEW, VIX1D, VXN) a estado/datos (DIX.csv y cboe/). Miguel permitió squeezemetrics.com, cdn.cboe.com y
  cdn-api.cboe.com.
- El DIX.csv oficial es idéntico a la copia de GitHub en los 3.904 días comunes y suma 31 días (9 nov a 22 dic).
- SqueezeMetrics publica el dato unas 2 horas después del cierre (el del 22 dic: 17:59 de Nueva York, según
  Last-Modified). La corrida de las 01:30 UTC (20:30 NY) ya lo tiene; los respaldos de 03:17, 05:47 y 08:13 UTC
  también quedan antes de las 10:00 NY. Si falta el dato de la última sesión, el resumen lo avisa y las
  estrategias con DIX no entran al día siguiente.
- Maximo_nocturno_DIX_M30 entra al papel desde la sesión del 24 dic. Del 10 nov al 22 dic (días que la búsqueda
  nunca vio con DIX) hizo 2 operaciones, -146 USD: muestra demasiado chica para decir algo.
- El bloque del régimen en el generador sigue apagado (generator.usar_regimen): en las búsquedas de prueba no
  mejoró los lotes.
