# Validar sin esperar meses en papel (26-dic-2026)

**En una línea:** en dos años y medio que el minero nunca usó (ene 2014 a jul 2016), 13 de las 25 estrategias de papel pasan, 12 quedan en duda y ninguna falla. Zona de ruido A pasa. Con eso se puede llegar a 1 micro en cerca de un mes, no en seis.

Reglas escritas antes de mirar: `criterio.md` y `lista-congelada.json`. Una sola pasada, sin ajustar nada.

## Qué dice el conjunto
- Si ninguna tuviera ventaja, 13 o más pasarían el 0,3 % de las veces. Si conservaran toda la de hoy, el 86 %; si conservaran la mitad, el 19 %.
- La ganancia por riesgo mediana fue 0,76, contra 1,08 desde 2022: conservan cerca del 70 %. Espera algo menos que lo que muestra el panel.
- Las 25 se mueven como unas 3 apuestas independientes. Que pasen 13 no son 13 pruebas separadas.

## Zona de ruido A
508 operaciones, factor 1,28 (entre 1,02 y 1,57), +$9.228, peor caída $3.166, 8 pérdidas seguidas como máximo, 3 años de 3 en positivo. En el S&P sin cambiar nada: 1,09. Con los costos de entonces: 1,13.
- **Ojo:** es sensible a entrar tarde. Desde 2022 su factor baja de 1,42 a 1,28 con 2 minutos de retraso y a 1,12 con 5.
- La idea viene de un estudio que ya incluía esos años, así que no es ciega del todo.

## Cerrar la mitad a 1,5 veces el riesgo (Zona A)
| Evaluaciones de 50K, 2014 a jul 2016 | Original | Con la mitad |
|---|---|---|
| En unas 46 sesiones | 45 de 100 | 52 de 100 |
| En unas 20 sesiones | 26 de 100 | 40 de 100 |

Mejora media de 10 puntos (entre 4 y 18; 32 de 32 remuestreos a favor). A cambio gana menos: $7.419 contra $9.228. Mi criterio pedía mejora en 3 de 4 tamaños y solo 2 se pueden comparar a igual velocidad. En los otros dos la versión con la mitad es más rápida que cualquier tamaño de la original y aprueba más, así que la doy por confirmada, con esa salvedad. De las otras 25 versiones, 10 pasan los años nuevos; son secundarias.

## Todas las estrategias
Factor = factor de beneficio, con 1 micro a precio de hoy. "x" = no pasa esa prueba.

| | Estrategia | Años nuevos | Ops | Factor (rango 90 %) | Con costos de entonces | Neto $ | Caída $ | Racha | Prob. de ganar % | Factor 2022+ | Mercado hermano | Entrar 2 min tarde | Reloj corrido | Ruido, peor de 20 | Confianza |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pap | Maximo nocturno DIX M30 (`Maximo_nocturno_DIX_M30`) | pasa | 154 | 2.20 (1.59-3.01) | 2.06 | 10197 | -1183 | 5.0 | 100 | 1.99 | 1.67 | 1.72 | 1.799 | 1.926 | alto |
| pap | Zona de ruido ES M15 · compras de mediodía (`gen_342cbc3720`) | pasa | 179 | 1.86 (1.39-2.56) | 1.66 | 5147 | -762 | 5.0 | 100 | 1.36 | 1.38 | 1.43 | 1.146 | 1.314 | alto |
| pap | Rango nocturno M30 · compras de media mañana (`gen_7c9cb6aeed`) | pasa | 146 | 1.82 (1.28-2.58) | 1.68 | 8072 | -1255 | 6.0 | 100 | 1.62 | 1.39 | 1.63 | 1.569 | 1.572 | alto |
| pap | Zona de ruido M5 · compras de mediodía (`gen_03bdda1a93`) | pasa | 129 | 1.75 (1.23-2.56) | 1.59 | 7111 | -1354 | 4.0 | 100 | 1.64 | 1.28 | 1.65 | 1.525 | 1.521 | alto |
| pap | Continuacion apertura M5 (`Continuacion_apertura_M5`) | pasa | 147 | 1.56 (1.12-2.12) | 1.43 | 4516 | -781 | 9.0 | 98 | 1.75 | 1.04 | 1.60 | n/a | 1.689 | alto |
| pap | Rango de apertura M30 · compras de media mañana (`gen_b834892497`) | pasa | 101 | 1.55 (1.04-2.21) | 1.46 | 3327 | -817 | 6.0 | 97 | 1.51 | 1.66 | 1.22 | 1.316 | 1.354 | alto |
| pap | Barrido H1 cierre dentro M30 (`Barrido_H1_cierre_dentro_M30`) | pasa | 152 | 1.53 (1.05-2.21) | 1.35 | 3518 | -1071 | 6.0 | 97 | 1.59 | 1.42 | 1.20 | 1.132 | 1.421 | alto |
| pap | VWAP Dual M5 (`VWAP_Dual_M5`) | pasa | 507 | 1.47 (1.16-1.83) | 1.33 | 14343 | -1968 | 20.0 | 100 | 1.45 | 1.14 | 1.31 | n/a | 1.382 | alto |
| pap | EMA VWAP cruce M15 (`EMA_VWAP_cruce_M15`) | pasa | 267 | 1.39 (1.08-1.76) | 1.28 | 9222 | -2482 | 7.0 | 98 | 1.41 | 1.44 | 1.41 | 1.26 | 1.308 | alto |
| pap | Máximo de ayer M15 · compras de media mañana (`gen_6601edd69c`) | pasa | 163 | 1.35 (0.96-1.89) | 1.22 | 3360 | -1856 | 6.0 | 92 | 1.34 | 1.17 | 1.21 | 1.279 | 1.268 | alto |
| pap | Rango nocturno ES M15 · compras de media mañana (`gen_ff8e8f18c4`) | pasa | 181 | 1.28 (0.90-1.77) | 1.06 | 1585 | -1004 | 10.0 | 90 | 1.41 | 1.72 | 1.43 | 1.349 | 1.344 | alto |
| pap | Zona de ruido A (`zona_de_ruido_A`) | pasa | 508 | 1.28 (1.02-1.57) | 1.13 | 9228 | -3166 | 8.0 | 98 | 1.42 | 1.09 | 1.28 | 1.148 | 1.36 | alto |
| pap | VWAP Dual M15 (`VWAP_Dual_M15`) | pasa | 634 | 1.28 (1.03-1.54) | 1.10 | 10293 | -3614 | 26.0 | 97 | 1.23 | 1.17 | 1.11 x | n/a | 1.137 | medio |
| pap | Máximo de ayer ES M15 · compras de apertura (`gen_44351388a3`) | duda | 92 | 1.24 (0.79-1.87) | 1.06 | 854 | -531 | 5.0 | 80 | 1.42 | 1.24 | 1.44 | 1.109 | 1.349 | medio |
| pap | VWAP Wave retesteo M15 (`VWAP_Wave_retesteo_M15`) | duda | 207 | 1.21 (0.86-1.68) | 1.08 | 3019 | -2319 | 4.0 | 85 | 1.51 | 1.04 | 1.39 | 1.14 | 1.259 | medio |
| pap | Ruptura de canal M30 · compras de media mañana (`gen_a0dca348b4`) | duda | 183 | 1.13 (0.82-1.57) | 1.06 | 2203 | -3540 | 4.0 | 75 | 1.20 | 1.11 | 1.21 | 1.316 | 1.171 | medio |
| pap | Rango 1h y VWAP M15 (`Rango_1h_y_VWAP_M15`) | duda | 366 | 1.12 (0.90-1.38) | 1.05 | 3856 | -2756 | 7.0 | 82 | 1.41 | 1.14 | 1.46 | 1.243 | 1.334 | medio |
| pap | Máximo de ayer ES M30 · compras de media mañana (`gen_e463d7b7b4`) | duda | 133 | 1.09 (0.77-1.54) | 0.91 | 537 | -1548 | 5.0 | 66 | 1.42 | 1.17 | 1.23 | 1.189 | 1.347 | medio |
| pap | Ruptura gap ruido M15 (`ruptura_gap_ruido_M15`) | duda | 98 | 1.06 (0.69-1.58) | 0.97 | 473 | -2247 | 6.0 | 59 | 1.54 | 1.39 | 1.32 | 1.096 | 1.457 | medio |
| pap | Tendencia tras gap M30 (`tendencia_tras_gap_M30`) | duda | 161 | 1.26 (0.90-1.81) | 1.05 | 2009 | -2078 | 4.0 | 86 | 1.47 | 1.10 | 1.13 x | 1.081 | 1.378 | bajo |
| pap | Gap y zona de ruido ES M15 · compras de media mañana (`gen_4dfa6856be`) | duda | 137 | 1.18 (0.82-1.69) | 1.05 | 1448 | -1358 | 4.0 | 79 | 1.36 | 1.12 | 1.19 | 0.921 x | 1.262 | bajo |
| pap | Caja previa apertura M5 (`Caja_previa_apertura_M5`) | duda | 330 | 1.13 (0.89-1.40) | 1.07 | 5397 | -4011 | 8.0 | 83 | 1.28 | 0.90 | 1.29 | 1.175 | 1.217 | bajo |
| pap | Rango nocturno M15 · compras y ventas de media mañana (`gen_33492ca588`) | duda | 365 | 1.09 (0.87-1.37) | 1.00 | 3723 | -5241 | 8.0 | 77 | 1.20 | 0.98 | 1.21 | 1.135 | 1.178 | bajo |
| pap | Zona de ruido ES M15 · compras de media mañana (`gen_7902e53c78`) | duda | 98 | 0.97 (0.67-1.44) | 0.87 | -129 | -980 | 5.0 | 45 | 1.23 | 1.33 | 1.08 x | 1.078 | 1.198 | bajo |
| pap | Máximo de ayer ES M30 · compras de media mañana, al cierre (`gen_68e258765c`) | duda | 146 | 0.88 (0.61-1.26) | 0.78 | -1021 | -2278 | 8.0 | 26 | 1.15 | 0.99 | 1.05 x | 1.029 x | 1.053 | bajo |
| bib | Zona de ruido M5 · compras de mediodía, objetivo 2R y salida por señal (`gen_1d04c2bfed`) | pasa | 129 | 1.75 (1.25-2.52) | 1.59 | 6929 | -1354 | 4.0 | 100 | 1.51 | 1.27 | 1.47 | 1.371 | 1.402 | alto |
| bib | Rango nocturno M15 · compras de media mañana (`gen_423527d082`) | pasa | 203 | 1.72 (1.27-2.32) | 1.55 | 7455 | -1010 | 8.0 | 100 | 1.56 | 1.28 | 1.47 | 1.633 | 1.492 | alto |
| bib | Zona de ruido M5 · compras de media mañana (`gen_3cc5a2093c`) | pasa | 171 | 1.62 (1.18-2.17) | 1.36 | 6902 | -1507 | 5.0 | 100 | 1.45 | 1.34 | 1.53 | 1.341 | 1.39 | alto |
| bib | Zona de ruido M5 · compras de media mañana, al cierre II (`gen_ac3c95019c`) | pasa | 168 | 1.58 (1.15-2.12) | 1.45 | 6591 | -1332 | 5.0 | 100 | 1.47 | 1.33 | 1.52 | 1.36 | 1.395 | alto |
| bib | Zona de ruido M5 · compras de media mañana, al cierre (`gen_908272755e`) | pasa | 171 | 1.58 (1.16-2.12) | 1.48 | 6774 | -1605 | 5.0 | 100 | 1.41 | 1.33 | 1.51 | 1.321 | 1.337 | alto |
| bib | Gap y zona de ruido M15 · compras de media mañana, salida en VWAP (`gen_49a0153e69`) | pasa | 91 | 1.45 (0.92-2.20) | 1.35 | 3519 | -1092 | 6.0 | 93 | 1.73 | 1.85 | 1.61 | 1.229 | 1.627 | alto |
| bib | Apertura M30 · compras de media mañana, salida en VWAP (`gen_423fdf74ae`) | pasa | 204 | 1.38 (1.02-1.86) | 1.26 | 5586 | -2054 | 7.0 | 97 | 1.39 | 1.67 | 1.25 | 1.32 | 1.346 | alto |
| bib | Zona de ruido M30 · compras y ventas de mediodía (`gen_71c8316412`) | pasa | 508 | 1.28 (1.02-1.57) | 1.13 | 9228 | -3166 | 8.0 | 98 | 1.42 | 1.09 | 1.28 | 1.148 | 1.36 | alto |
| bib | Gap y zona de ruido M15 · compras de media mañana, objetivo 2,7R y salida en VWAP II (`gen_b07b389597`) | duda | 125 | 1.28 (0.88-1.80) | 1.18 | 2941 | -1536 | 6.0 | 86 | 1.71 | 1.55 | 1.52 | 1.209 | 1.595 | medio |
| bib | Máximo de ayer ES M30 · compras de media mañana, stop móvil y salida en VWAP (`gen_71ada7a440`) | duda | 133 | 1.10 (0.77-1.56) | 0.90 | 579 | -1459 | 5.0 | 68 | 1.41 | 1.11 | 1.15 | 1.203 | 1.334 | medio |
- La de ETH no tiene datos de esos años.
- En la biblioteca, "Zona de ruido M30 mediodía" (`gen_71c8316412`) es Zona A con otro nombre. No cuenta como prueba aparte.
- Las dos que perdieron, `gen_68e258765c` y `gen_7902e53c78`, son las más débiles. No se retiran por esto.
- "Reloj corrido" no aplica (n/a) a las que dependen de que la vela empiece justo a las 9:30.

## Qué agrega cada prueba
- **Años nuevos y mercado hermano en esos años:** la única evidencia nueva de que la ventaja es real.
- **Entrar tarde y reloj corrido:** el examen no lo hacía. Dice qué tan exacto hay que ser al operar.
- **Ruido:** todas pasan. Separa poco, el examen ya lo cubría.

## Papel solo y papel en grupo (simulado con los días de 2022 en adelante)
| | Escalera de hoy, en 1 año | Años nuevos + control corto |
|---|---|---|
| Suben, si conservan su ventaja | 43 de 100 | 66 de 100 |
| Suben, si conservan la mitad | 24 de 100 | 32 de 100 |
| Suben, si no tienen ventaja | 11 de 100 | 7 de 100 |
| Sesiones hasta subir (mediana) | 140 | 20 |

- Notar que se perdió toda la ventaja: unas 1.300 sesiones para una estrategia típica, 690 para Zona A y 350 para el grupo. El grupo ayuda, pero sigue siendo más de un año.
- Papel guardado: solo 3 estrategias tienen más de 3 días, así que hoy el grupo todavía no dice nada.
- El papel del minero es una simulación con datos nuevos. No comprueba tus entradas ni tus costos reales: eso solo se ve en una cuenta demo.

## Escalera propuesta
| Etapa | Hoy | Propuesta |
|---|---|---|
| 1 | Examen y periodo ciego | Igual |
| 2 | Papel: 30 operaciones y 95 % de seguridad | Pasar los años nuevos con confianza alta, sin alerta en papel |
| 3. 1 micro o evaluación barata | Al cumplir la 2 | Tras 10 sesiones y 5 operaciones en demo que cuadren con el minero |
| 4. Subir tamaño | 90 operaciones y 99,7 % | Igual |

- Las que quedan en duda siguen el camino largo de hoy.
- **Lo que se arriesga:** si una sube sin tener ventaja, en 60 sesiones con 1 micro el 5 % peor de los casos pierde $1.500 o más en una típica y $3.100 en Zona A. El retiro automático sigue igual.
- **Límite:** supone que 2014-2016 se parece lo bastante a hoy. Aquel mercado era más tranquilo y con menos volumen de noche.
- Las estrategias nuevas también podrán usar estos años una sola vez cada una, sin ajustar con ellos. Cuantas más pasen por ahí, menos vale la prueba. Quedan 2011 a 2013 sin tocar.

## Cambios al criterio
Antes de correr: la ventana termina en julio de 2016, porque los informes ya mostraban de agosto en adelante. Después de correr: "no aplica" en reloj corrido, y la lectura de los tamaños no comparables explicada arriba.

## Datos para el panel
`resultados.json`: una entrada por estrategia con nombre, cada prueba (pasa, duda, falla o no aplica), sus cifras y la confianza.
En la rama `validacion-rapida`, `estado/validacion_limpia/<nombre>.json` usa el formato del panel, que solo admite pasa o no_pasa. El campo `veredicto` distingue la duda.
