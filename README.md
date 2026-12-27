# Minero de estrategias

Sistema propio inspirado en StrategyQuant X: **genera, valida y (pronto) evoluciona** estrategias de
trading intradía en futuros de índices (NQ/MNQ, ES/MES, YM/MYM). Todo corre en la nube.

## Cómo funciona

1. **Datos** (`minero/data/build.py`): barras de 1 minuto 2017-2026 armadas con datos públicos, con
   cambio de contrato según el calendario de CME y ajuste por proporción. De ahí salen M5, M15, M30 y H1
   (anclados a las 9:30 NY). Cada sesión sale de la mejor fuente que la tenga (columna `seg`: 0 contratos
   2017-2024, 1 serie 2024-2026, 2 Yahoo 5 min, 3 Yahoo 1 min, 4 TradingView 3 min, 5 importado por ti) y
   se quitan las velas sueltas con el mercado cerrado. Los huecos se rellenan con lo que exportes de
   NinjaTrader o TradingView: ver `docs/importar-datos.md` (`python -m minero.data.importar`).
2. **Estrategia en JSON** (`minero/strategy.py`): condiciones de entrada con bloques (VWAP, rango de
   apertura, zona de ruido, máximos/mínimos previos, EMA, RSI, Bollinger, Donchian…), tipo de orden,
   stop, objetivo, trailing y horario. El lado corto es el espejo del largo.
3. **Motor** (`minero/engine.py`): la señal sale de la temporalidad elegida (M5 o mayor) pero la ejecución
   se simula **minuto a minuto**, con deslizamiento, comisión y la regla conservadora de "stop primero".
   Resultados en USD con 1 micro **a precio de hoy**, para comparar 2017 con 2026.
4. **Validador** (`minero/validate.py`): IS 2017-2021, OOS 2022-2023 y CIEGO 2024-hoy, Monte Carlo de
   precios, de días y de operaciones saltadas, costos dobles, multi-mercado, parámetros vecinos, temporalidades vecinas
   (la misma lógica en velas más cortas y más largas: si solo funciona en una, se descarta),
   walk-forward y Sharpe deflactado.
5. **Generador genético** (`minero/generator.py`): islas, cruce, mutación, sangre nueva y castigo por
   complejidad. El puntaje solo mira 2017-2021.
6. **Embudo** (`minero/pipeline.py`): genera → filtra → examina → veredicto en el periodo ciego.
7. **Perfiles** (`profiles/`): `dinero_real` y `fondeo_lucid_25k`. Cada uno define costos, tamaño,
   reglas y los umbrales de aprobación.

8. **Reglas de prop firms** (`reglas/`, `minero/prop/`): reglas oficiales de cada firma con fuente y fecha, y un simulador que adapta
   cada estrategia (micros, stop y meta diarios) a la evaluación y a la cuenta fondeada de cada firma. Ver `reglas/README.md`.

## Uso

```
pip install -r requirements.lock   # versiones exactas probadas
python -m minero.data.build NQ ES YM          # una vez (necesita los datos crudos en MINERO_DATA/raw)
python -m minero.pipeline --perfil dinero_real --islas 4 --poblacion 50 --generaciones 20
```

## El trabajador nocturno

Cada ciclo (`python -m minero.trabajador`):
1. Agrega los datos nuevos (NQ desde el repositorio público mihaixc/nq-data; NQ, ES y YM desde Yahoo con
   yfinance donde haya acceso). Los datos nuevos se guardan en `estado/datos/` para que cualquier equipo se ponga al día.
2. Sigue en papel cada candidata desde su alta (ver "Papel y confirmación" más abajo). Como recalcula todo
   desde el alta, si un día no corre, al día siguiente se pone al día solo.
3. Busca estrategias nuevas (poca búsqueda cada noche y una grande el domingo), sembrando la evolución con
   las activas. Solo entran las aprobadas que no se parecen (correlación < 0,6) a las que ya hay.
4. Escribe `estado/resultados/diario/ULTIMO.md`.

Todo el estado (registro `estado/registro.db`, datos nuevos y resúmenes) vive en el repo: GitHub Actions
lo actualiza cada noche y tu PC lo comparte con `git pull` / `git push`.

**No usa IA.** La capa de IA es opcional (`minero.json` -> `ia`): `ninguno`, `ollama` (modelo local en tu PC),
`openai` o `anthropic`. Solo comenta el resumen; nunca aprueba ni retira estrategias.

### En GitHub (automático), dos veces al día
El flujo `.github/workflows/trabajador.yml` corre con 2 núcleos:
- **Completa**, 01:30 UTC (20:30 NY en invierno): datos, papel, fondeo, búsqueda, afinado, biblioteca, carteras y panel.
- **Mediodía**, 17:00 UTC (12:00 NY en invierno), `--modo mediodia`: busca en el mercado siguiente de la rotación
  (con otra semilla) y sigue afinando; puntúa la biblioteca y actualiza el panel, pero no toca el papel ni el fondeo.

GitHub suele arrancar las corridas programadas con retraso (a veces horas). También se lanzan a mano en Actions ->
Trabajador nocturno, eligiendo el modo.

## Papel y escalera de confianza

- **Candidatas:** la biblioteca manda al papel la mejor de cada familia para cada uso (capital propio, evaluación,
  fondeada), por turnos, hasta 25, saltando las que se parecen (correlación > 0,6) a una que ya está en papel o
  pierden de 2024 en adelante. Hoy entra una por familia.
- **La pregunta del papel** (`papel.consistencia`): no intenta demostrar desde cero que la estrategia gana (eso lo
  dicen el examen y el periodo ciego, y desde cero tomaría años). Pregunta si lo que hace en papel cabe en lo que
  prometía su historial de 2022 en adelante, la parte que no usó para crearse. Compara la media por sesión en papel
  con la esperada, con la incertidumbre de ambas (rota si p < 1 %, alerta si p < 5 %), y actualiza la probabilidad
  de que la ventaja siga siendo positiva (el listón sube con las candidatas que corren a la vez).
- **Escalera** (recomendación; el minero no opera dinero real): 1 examen y ciego, 2 papel, 3 lista para 1 micro o
  una evaluación barata (30 operaciones consistentes), 4 escalar tamaño (90 operaciones consistentes rindiendo al
  menos la mitad de lo esperado). Una estrategia en alerta por caída no sube de etapa; si deja de ser consistente,
  baja. La banda de Monte Carlo sigue retirando rápido a la que se rompe.
- **Camino corto a la etapa 3** (`minero/demo.py`): si la estrategia pasó los años que el minero nunca usó con
  confianza alta (`estado/validacion_limpia/`, ene 2014 a jul 2016) y no está en alerta, en vez de 30 operaciones en
  papel se pide una **demo**: 10 sesiones y 5 operaciones hechas a mano que cuadren con las del minero esos mismos días
  (tomar el 80 % y que los precios reales no se coman más de la mitad de la ganancia esperada). Las que quedaron en
  duda, o sin esa prueba, siguen el camino largo. Escalar y retirar no cambian. Las operaciones se anotan en
  `estado/demo/operaciones.csv` con `python -m minero.demo anotar | importar | al_dia | ver` (sin número de cuenta).
- **Examen de los años guardados** (`minero/examen_limpio.py`): una sola vez por estrategia, para las aprobadas de NQ y ES,
  en enero de 2014 a julio de 2016. Los precios de esos años no están en el repositorio: se corre donde estén los archivos, con
  `MINERO_EXAMEN=carpeta python -m minero.examen_limpio`, y aquí solo quedan los resultados. `--ver` dice cuántas faltan.
  Cuantas más lo dan, menos vale cada aprobado; las muy parecidas entre sí cuentan casi como una sola prueba.
- **Lo que tarda:** depende de cuántas opera. Con 1 por día, 30 operaciones son unas 6 semanas; con 1 cada 4 o 5
  días, entre 5 y 9 meses. Lo que la prueba no da es certeza: una estrategia que perdió la ventaja sin romperse se
  nota recién con el tiempo, por eso el tamaño sube por etapas.
- **Carteras:** la misma prueba con todas sus estrategias juntas, que suman operaciones. Para subir de etapa, cada
  pieza tiene que tener al menos 5 operaciones en papel y ninguna puede estar en alerta (las que están en alerta no
  entran a ninguna cartera).
- **Frecuencia:** a igual calidad, el generador (hasta +15 % de puntaje con 1 operación por día) y la biblioteca
  (hasta +10 % con 5 por semana) prefieren las que operan más seguido, porque se confirman antes. El examen no cambia.

## Mercados hermanos, aprendizaje y carteras

- **Mercados hermanos:** el examen y la biblioteca prueban la misma estrategia, sin tocarla, en los otros mercados
  de su clase (NQ, ES, YM; BTC y ETH; pares de forex). En el examen es informativo (no bloquea); en la biblioteca
  suma un 10 % al puntaje por cada hermano donde aguanta (PF >= 1,05 en 2017-2023 y no pierde de 2024 en adelante).
- **Aprendizaje del generador** (`minero/aprendizaje.py`): antes de cada búsqueda mira cómo les va en papel a las
  estrategias según sus tipos de bloque y niveles, y ajusta los pesos del generador (x(1 + 0,5 x nota)), con un 25 %
  repartido siempre parejo para seguir explorando. Queda en `estado/aprendizaje.json`.
- **Carteras** (`minero/cartera.py`): combinaciones de hasta 4 estrategias con correlación diaria < 0,5, elegidas
  con 2017-2023 y medidas en 2024 en adelante, una por uso. Usa las confirmadas; mientras haya menos de 3, las que
  están en papel. Queda en `estado/resultados/carteras.json`.
- **Nombres:** cada estrategia generada recibe un nombre en español (idea, temporalidad, dirección, horario y, si
  hace falta, cómo sale). El id `gen_...` sigue siendo la clave interna.

### En tu PC con Windows (corridas grandes a mano)
1. Instala Python 3.11 o más nuevo (marca "Add Python to PATH") y Git.
2. `git clone https://github.com/soporteQF/minero-estrategias` y entra a la carpeta.
3. Doble clic en `scripts\windows\instalar.bat` (descarga unos 800 MB de datos la primera vez).
4. Para correr: `scripts\windows\correr_trabajador.bat --semanal`. Usa todos los núcleos que pongas en
   `minero.json` -> `busqueda` -> `procesos`.
5. Antes de correr toma el **candado del estado** (`scripts/candado.py`): si GitHub u otra corrida está
   escribiendo `estado/`, no corre. Al terminar sube sin pisar a nadie; si aun así hubiera un conflicto en
   `estado/`, no sube nada a main y deja lo de esa corrida en una rama `estado-sin-subir/...`.
   Cualquier corrida a mano (también una sesión de Claude) debe usar el mismo candado:
   `python scripts/candado.py tomar`, correr, y `python scripts/candado.py guardar --mensaje "..."`.
6. Opcional, para programarlo: Programador de tareas de Windows -> Crear tarea básica -> Diaria -> Iniciar un
   programa -> `correr_trabajador.bat`.

## Ajuste a fondo: cualquier estrategia, todas las variables

`minero/ajustar.py` prueba en cualquier estrategia unas 1.400 variantes: parciales, proteger, acercar el objetivo, objetivo
menor que el stop, sumar en contra o a favor (siempre con stop y pérdida total fija), pausas, filtros, horarios, temporalidad
y sus números propios. Las variables se declaran en `minero/variables.py`; agregar una es una sola declaración.

- Busca con 2017-2021, exige que las vecinas también funcionen y que la mejora supere un listón que sube con cada prueba.
  2024 en adelante se mira al final y no cambia la elección.
- Va por turnos (`minero.json` -> `ajustar`, 12 por corrida), primero las de papel. No cambia lo que ya corre: una versión que
  pasa el listón y el examen entra a la biblioteca como estrategia nueva (`_v2`).
- En tu PC: `python -m minero.ajustar strategies/mi_estrategia.json` (solo informa).
- Una estrategia con la misma lógica que otra activa y distinta `gestion` es una versión paralela: corre en papel al lado,
  pero no suma en la cartera ni sube el listón de las demás.

## Modo afinar: una estrategia, miles de variantes, una versión final

`minero/afinar.py` toma una estrategia que ya funciona y prueba miles de variantes a su alrededor
(temporalidad, parámetros de la zona de ruido, margen en ATR, lados, horario, 0 a 3 filtros extra,
salida, stop, objetivo, trailing y límites), con evolución en islas. Para no engañarse:

- La evolución solo ve 2017-2021. 2022-2023 se usa para elegir. 2024 en adelante y el papel se miran una
  sola vez, al final, para comparar la versión final con la original.
- Se prefiere una meseta y no un pico: cada candidata se juzga por cómo les va a 12 vecinas suyas.
- Los filtros extra pagan un castigo por complejidad.
- La versión final tiene que pasar las 16 pruebas, y el Sharpe deflactado cuenta todos los ensayos.

Se configura en `minero.json` → `afinar` (cola de estrategias, ensayos por noche, total). Cada noche
el trabajador hace una tanda más; cuando llega al total o la versión final deja de cambiar, pasa a la
siguiente de la cola. En tu PC: `python -m minero.afinar --ensayos 20000` y `python -m minero.afinar --estado`.

## Reglas de fondeo cada noche

`minero/prop/nocturno.py` cruza cada estrategia activa con las reglas de `reglas/` (50K) y con dinero
real: busca el manejo (micros, stop y meta diaria) con 2017-2023 y mide el resultado en 2024 en adelante.
Se recalcula si cambia la estrategia o una regla, o cada 6 días (`minero.json` → `prop`). El panel lo
muestra en Estrategias → "Por tipo de cuenta", con lo que no está verificado de cada firma.

## Biblioteca: todo lo aprobado, ordenado por uso

`minero/biblioteca.py` guarda toda estrategia que aprueba el examen, aunque se parezca a una activa (el parecido
solo decide qué entra al papel). Cada noche puntúa las nuevas para tres usos, con el manejo elegido en 2017-2023
y medido en 2024 en adelante:

- **Capital propio:** rendimiento anual sobre el capital que pide cada micro para que el peor año probable (95 %)
  no caiga más del 20 % de la cuenta.
- **Evaluación:** por firma, probabilidad de pasar; baja si la mediana tarda más de 20 sesiones.
- **Fondeada:** por firma, USD cobrados en promedio por cuenta fondeada, sin quemar más de la mitad de las cuentas.

Las muy parecidas (correlación diaria > 0,6) forman familias; la mejor de cada una la representa en cada uso.
`python -m minero.biblioteca --importar --ranking` lo hace a mano. El panel lo muestra en Estrategias, ordenadas por uso.

## El panel web

Un panel privado para ver el minero desde el navegador: https://minero-panel.vercel.app

- **Acceso:** está protegido con Vercel Authentication. Solo entra quien inicia sesión con la cuenta de Vercel dueña del proyecto.
- **Se actualiza solo:** cada ciclo del trabajador escribe `estado/panel/datos.json` (`python -m minero.panel` lo hace a mano). El commit nocturno dispara un nuevo despliegue en Vercel.
- **Vistas:** Hoy (qué puedes operar, qué espera tu demo y qué va mal), Estrategias (todas en una lista, por etapa o por uso; cada una abre su ficha con el script de TradingView, las reglas, los resultados, las cuentas, las pruebas y las operaciones), Carteras (combinaciones por uso y cuáles se parecen demasiado) y Minero (corridas, búsquedas, qué aprende, afinado, datos y ajustes).
- **En tu PC:** `cd panel`, `npm install` y `npm run dev` (necesita Node 20 o más). Abre http://localhost:5173.
- Hecho con React y Vite. El panel no calcula nada de trading: solo dibuja lo que exporta el minero.
- **Diseño:** el panel se llama QuantMiner; su logo está en `panel/src/acero/Marca.jsx`. Fondo verde noche, letra Schibsted Grotesk y cuadros con relieve. Verde es ganar, coral es perder y cada línea que se compara lleva su color. Todo está en `panel/src/acero/`; los colores, al principio de `acero.css`.
- **Datos por partes:** al construir, `panel/scripts/copiar-datos.mjs` reparte `datos.json` en trozos y cada pantalla baja solo el suyo. `npm run comprobar` confirma que los trozos dicen lo mismo que `datos.json`.

## Datos (gratis, de repositorios públicos de GitHub)

- 2017 - mar 2024: `yakki-minati/US.Index.Futures.Data` (contratos individuales de NQ, ES y YM, 1 minuto, UTC).
- jun 2024 - oct 2026: `kfccolonel1/BARS` (NQ y ES continuos de 1 minuto, hora NY, varias fuentes unidas).
- Desde el 9 oct 2026: mihaixc/nq-data (NQ de Yahoo; 5 minutos de los últimos 60 días y 1 minuto de la última semana).
  Se limpian picos falsos. Las sesiones que solo tienen 5 minutos se ejecutan a 5 minutos.
- Hueco sin datos: 15 mar - 20 jun 2024 (NQ) y mar 2024 - jun 2025 (ES). Para producción conviene Databento.

### Cripto y forex

- **Cripto (BTC, ETH):** velas de 1 minuto de Binance spot (`data.binance.vision`, archivos mensuales y diarios), desde ago 2017.
- **Forex (EURUSD, GBPUSD, USDJPY):** velas de 1 minuto de HistData (archivos por año y por mes), desde 2017.
  Dukascopy queda como opción (`MINERO_FOREX=dukascopy`), pero no responde desde GitHub Actions.
- Se bajan y arman en GitHub Actions (`python -m minero.data.mercados BTC ETH EURUSD GBPUSD USDJPY`), porque esas
  fuentes no siempre abren desde cualquier máquina. Los archivos crudos quedan en la caché de Actions y el almacén
  armado (`store/{SYM}_M1.parquet`) se publica en la release `datos-mercados`. El flujo "Probar mercados nuevos" lo hace a mano.
- **Tamaño y costos:** en cripto y forex una unidad es una posición fija de $10.000. Comisión por unidad: $8 en cripto
  (0,04 % por lado) y $0,70 en forex; deslizamiento de 1-3 ticks en cripto y 3-4 en forex (`minero/config.py`).
- **Sesiones:** se cortan a las 18:00 de Nueva York, igual que los índices. Cripto opera los 7 días; las
  estadísticas se anualizan con el calendario real. Señales en M5 o más, ejecución en M1, como siempre.
- **Validación:** la prueba multi-mercado compara con los mercados de la misma clase (BTC con ETH, EURUSD con GBPUSD y USDJPY).
- **Búsqueda:** cada noche usa un mercado de `minero.json` → `busqueda` → `simbolos`, en rotación.
- **Fondeo:** índices se cruzan con cuentas de futuros y CFD, forex con CFD y cripto con perpetuos.

## Pine Script para TradingView

Toda estrategia que aprueba el examen (las de papel y las de la biblioteca) tiene dos scripts en Pine Script v6, que genera
el ciclo nocturno (`minero/pine.py` y `minero/pine_bloques.py`) en `estado/pine/`:

- `<estrategia>_indicador.pine`: para operar. Marca la señal, la entrada (o la orden pendiente), el stop, el objetivo, los
  cierres parciales y la salida por regla o por hora, con tabla de estado y alertas;
- `<estrategia>.pine`: para el Probador de estrategias;
- `<estrategia>.json`: avisos, comprobación y, en las que están en papel, la lista de control de las últimas operaciones.

**Comprobación.** `minero/pine_emulador.py` corre el texto de cada script vela a vela con nuestras velas y las reglas de
llenado de TradingView. Las señales, las salidas y las distancias de stop, objetivo y trailing tienen que ser idénticas a las
del motor, y al menos el 95 % de las entradas también. Si no, el script no se entrega y el resumen de la corrida lo dice.

**Datos que TradingView no tiene.** El DIX: el script lleva escritas las sesiones a favor y el panel dice cada noche si la
siguiente lo está. Las probabilidades de 250 días: el script lleva escrito su resumen por hora y sigue contando desde ahí. El
delta: se aproxima con velas de 1 minuto, igual que en el minero, y solo hay unas 70 sesiones hacia atrás.

**Bloques nuevos.** `tests/test_pine.py` falla si el minero gana un indicador o una gestión sin traducción, o si la
traducción no da los mismos valores. Lo que falta hoy: gestión distinta de los parciales, y velas de 1 hora.

Un script no es permiso para operar con dinero real: el panel pone siempre al lado la etapa de la estrategia.
