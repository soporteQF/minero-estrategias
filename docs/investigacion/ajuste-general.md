# Ajuste a fondo para todas las estrategias (25-dic-2026)

**En una línea:** el minero ya sabe probar todo lo en cualquier estrategia. Afinar cada una por separado no gana dinero nuevo; cerrar la mitad a 1,5 veces el riesgo sí ayuda a pasar evaluaciones. Activado el 25-dic-2026.

## Qué prueba ahora (antes: solo zona de ruido y sin parciales)
Parciales, proteger, acercar el objetivo con el tiempo, objetivo más chico que el stop, promediar en contra o a favor con pérdida total fija, stop que sigue, pausas tras pérdidas, filtros, horarios, temporalidades, combinación con otros indicadores y los números propios de cada una. Unas 1.400 variantes por estrategia en medio minuto. Agregar otra variable es declarar una línea.

## Qué salió (53 estrategias, unas 94.000 variantes; elegido con datos hasta 2023, medido desde 2024)
| Ganancia por riesgo desde 2024 | 29 sin usar antes | 24 en papel |
|---|---|---|
| Original | 0,25 | 0,87 |
| Mejor versión de cada una, con cuidado | 0,26 | 0,86 |
| La que más ganaba en el pasado | 0,18 | 0,69 |
| Cerrar la mitad a 1,5 veces el riesgo, a todas | 0,18 | 0,87 |

- Afinar una por una: cara o cruz. Quedarse con la mejor del pasado empeora.
- Ninguna de las 53 pasa el listón contra la suerte, que sube con cada prueba.
- Buscar más amplio desde cero (6 búsquedas contra 6): no encontró mejores.
- Reajustar cada cierto tiempo: no gana de forma clara.
- Lo aprendido de una para probar en las parecidas: ni ayuda ni estorba por ahora.
- Promediar: a favor mejora un poco Caja previa apertura (factor 1,23 a 1,30 desde 2024). En contra no destaca.

## Rachas
En Zona A, 10 pérdidas seguidas es normal y 16 un año malo (unos $1.900 con 1 micro). Acortarla siempre cuesta ganancia.

## Lo que sí sirve: Zona A con la mitad fuera a 1,5 veces el riesgo
| Desde 2024, al riesgo de 1 micro | Original | Con la mitad |
|---|---|---|
| Evaluaciones de 50K que pasa en unas 47 sesiones | 37 de 100 | 44 de 100 |
| Lo mismo en unas 19 sesiones | 22 de 100 | 30 de 100 |
| Gana al año | $6.289 | $4.350 |
| Peor caída | $2.747 | $2.055 |
| Racha en un año malo | 15 | 12 |
| Acierto | 36 % | 44 % |

- De 2017 a 2023 la mejora es igual (unos 8 puntos). Promedio de 6 firmas con sus reglas, simulado. Necesita 2 micros.
- También ayuda en los dos periodos a VWAP Dual M5 y M15, EMA VWAP cruce, Máximo nocturno DIX, Caja previa apertura y Máximo de ayer M15. En Continuación apertura resta 7 puntos desde 2024.
- Esa lista se vio con datos de 2024 en adelante, así que el papel y los años guardados son su prueba limpia.

## Qué falta
La validación en los años que nadie usó. En el panel sale "pendiente".

