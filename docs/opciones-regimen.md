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

## Para que funcione en papel
El DIX tiene que bajarse cada noche. Sin eso, las estrategias con condición de régimen no operan después del último
dato (hoy, 13 nov 2026). Por eso nada de esto entró a main ni a la biblioteca.
