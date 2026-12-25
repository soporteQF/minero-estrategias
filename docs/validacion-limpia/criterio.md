# Criterio escrito antes de mirar 2011-2016 (25-dic-2026)

Nadie ha corrido todavía ninguna estrategia en estos años en el minero. Lista exacta con parámetros y huella: `lista-congelada.json`. Después de la primera corrida no se cambia nada de este archivo; cualquier corrección va al final, con fecha y motivo.

## Años
- **Prueba limpia:** 2-ene-2014 a 28-oct-2016 (unas 710 sesiones).
- **Reserva:** 2011 a 2013. No se calcula ni se mira ningún resultado. Solo se usan sus precios de fines de 2013 para calentar indicadores.
- **Fuera:** noviembre y diciembre de 2016. En otro canal ya se vieron Zona A y los VWAP Dual desde el 31-oct-2016. Se quitan para todas.
- **No del todo ciega:** la zona de ruido viene de un estudio publicado con años que incluyen estos. Nuestros números no se eligieron ahí, pero la idea sí se sabía que funcionaba en el S&P. Se marca en cada estrategia que la usa.
- **Fuera por falta de datos:** la de ETH.

## Datos: se aprueban antes de correr estrategias
1. Hora de Nueva York comprobada con el salto de volumen de las 9:30 en verano e invierno.
2. Velas imposibles (salto mayor de 7 % que se deshace, máximo menor que mínimo) fuera, contadas.
3. Sesiones de al menos 300 minutos. Saltos de cambio de contrato medidos y ajustados.
4. Solape 2017-2018 con los datos actuales: al menos 95 % de los cierres a 2 ticks o menos tras alinear el contrato.
5. **Control:** Zona A y otras dos, en 2017-2018 con el archivo de 15 años contra los datos actuales. El factor de beneficio debe diferir menos de 0,10. Si no, se arregla el dato antes de abrir 2014-2016.

## Costos
- **Principal, "a precio de hoy":** deslizamiento y comisión con el mismo porcentaje que hoy. Responde si la señal tiene ventaja.
- **Secundaria, "de la época":** 1 tick real por lado y 4,50 USD ida y vuelta por contrato grande de entonces (supuesto; los micros salieron en 2019). Si con estos costos el neto es cero o negativo, un "pasa" baja a "duda".

## Pasa, duda o falla (una sola corrida por estrategia)
P(gana) = parte de 10.000 remuestreos por bloques de 5 sesiones con media diaria mayor que cero.
- **Pasa:** 30 operaciones o más, factor de beneficio 1,05 o más y P(gana) de 90 % o más. Las que solo compran deben además ganar más por operación que entrar siempre con sus mismas salidas, porque el Nasdaq subió en esos años.
- **Falla:** factor menor que 1, y además menos de 5 % de probabilidad de verlo si conservara la ganancia por riesgo que tuvo desde 2022.
- **Duda:** todo lo demás, incluidas las de menos de 30 operaciones.
- Falla es una alerta y no retira nada por sí sola: el mercado era más tranquilo y la noche tenía menos volumen.

## Cuántas pasarían por suerte
Simulado con las 25 de papel (NQ y ES) y sus correlaciones desde 2022:
| Si las 25 en realidad… | Pasan en promedio |
|---|---|
| no tienen ventaja | 1,9 (hasta 6 en el 5 % de los casos) |
| conservan la mitad | 8,7 |
| la conservan toda | 17,7 |

Las 25 equivalen a solo unas 3,5 apuestas independientes. Conclusión del conjunto: 7 o más que pasan descarta la suerte; 13 o más apunta a que conservan casi todo; 6 o menos no permite concluir. La simulación no incluye el requisito de factor ni el de entrar siempre, así que por suerte pasarían algo menos.

Las de biblioteca se informan aparte. Zona A se informa aparte: sin ventaja pasaría 6 % de las veces, con media 48 % y con toda 94 %.

## Comparación de la versión que cierra la mitad
- **Principal, una sola:** Zona A cerrando la mitad a 1,5 veces el riesgo contra la original, evaluaciones de 50K de las mismas 6 firmas, a igual número de sesiones (función `evaluacion`, periodo 2014 a oct-2016).
- **Confirma:** mejora promedio de 2 puntos o más y positiva en al menos 3 de los 4 tamaños. **No confirma:** cero o menos. Lo demás, duda. Se acompaña de un intervalo por remuestreo de semanas.
- Las otras 25 versiones son secundarias y no cambian ninguna decisión solas.

## Pruebas extra (qué agregan al examen)
| Prueba | El examen ya hace | Esto agrega | Pasa si |
|---|---|---|---|
| Mercado hermano | NQ, ES e YM en 2017-2023, solo informa | NQ en ES, y al revés, en 2014-oct 2016 | factor 1,00 o más |
| Entrada tarde | nada | entrar 1, 2 y 5 minutos después, desde 2022 | con 2 minutos, factor 1,05 o más y conserva la mitad de la ganancia |
| Reloj corrido | temporalidades vecinas | velas que empiezan minutos después, desde 2022 | factor mediano 1,05 o más |
| Ruido en precios | 8 corridas en 2017-2023 | 20 corridas desde 2022 | 80 % con factor mayor que 1 |
| Bloques remuestreados | caídas y años perdedores | nada nuevo: no se repite | |

Son robustez sobre años ya vistos. No prueban que la ventaja sea real: solo la limpia y el hermano en 2014-2016 aportan evidencia nueva.

## Nivel de confianza
- **Alto:** pasa la limpia y ninguna extra falla.
- **Medio:** pasa la limpia y falla alguna extra, o duda en la limpia y pasa todas las extra.
- **Bajo:** el resto. **Alerta:** falla la limpia.

## Enmiendas, todas antes de correr la primera estrategia en estos años
**25-dic-2026, 1. La ventana limpia termina el 29-jul-2016, no el 28-oct.** Al armar los datos vi que el almacén actual ya tenía desde agosto de 2016, y los informes de muchas estrategias de papel muestran su resultado de "2016". No se usó para elegir, pero se vio. Se quita para todas. Queda del 2-ene-2014 al 29-jul-2016, unas 645 sesiones.

**2. Datos comprobados** (sin mirar estrategias): hora de Nueva York confirmada por el salto de volumen de las 9:30; 0 velas incoherentes y 0 saltos mayores de 2 % en un minuto de 2014 a 2018; 98,5 % (NQ) y 99,9 % (ES) de los cierres de 2017-2018 a 2 ticks o menos de los datos actuales.

**3. Cambio de contrato 2014-2016:** siempre en la sesión del lunes de la semana de vencimiento. Los archivos no traen el contrato siguiente, así que la proporción es una estimación por tasas y dividendos (NQ -0,08 %; ES -0,42 % hasta 2015 y -0,38 % en 2016). El error posible, cerca de 0,1 %, solo toca los niveles del día anterior unos 4 lunes al año.

**4. Motor:** rama ajuste-general para todas (sin gestión calcula lo mismo que main; se comprueba en el control).
