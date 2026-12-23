# Auditoría de código y seguridad: minero-estrategias

Fecha: 2026-12-23. Commit revisado: 608be8b (main, clon superficial). Modo: solo lectura. No se cambió nada en el repo, GitHub ni Vercel.
Método: lectura completa de minero/, scripts/, workflows y panel/; pruebas con datos sintéticos fuera del repo; repo git de juguete para el caso del rebase; copia de estado/registro.db; npm audit y pip-audit en copias.

## Resumen ejecutivo

- No hay P0: cero secretos versionados, SQL siempre parametrizado, sin XSS, SSRF, pickle/eval, shell=True ni TLS apagado. npm audit y pip-audit: 0 vulnerabilidades.
- El riesgo más serio es de integridad del estado: `git pull --rebase -X theirs` hace que la última corrida que sube pise entero registro.db y los demás binarios de la otra. Ya hay rastro de que pasó (afinado de ruptura, 23-12).
- Validación: la etapa "confirmada" (lista para 1 micro) se alcanza casi sin aporte del papel, porque el previo pesa unas 1.100 sesiones ya usadas para elegir.
- Búsqueda: las estrategias que no operan reciben puntaje NaN y la evolución las trata como las mejores.
- Robustez: varios pasos sin try (papel, búsqueda, prueba "base" con estrategias de solo cortos) pueden tumbar la corrida entera; en Windows los archivos se leen sin UTF-8.
- Rendimiento: muchos backtests repetidos y cálculo de historia completa para usar una parte; el panel mete 1,8 MB de JSON dentro del bundle.

## Hallazgos (orden de prioridad)

### P1

**A1. Estado pisado entre corridas.** `.github/workflows/trabajador.yml:113`, `scripts/windows/correr_trabajador.bat:13`.
- Problema: en un rebase, "theirs" es el commit local que se reaplica. En binarios (registro.db, ensayos.csv.gz, *_extra.parquet, datos.json) git no marca conflicto y deja la versión local completa. El grupo `concurrency: trabajador` solo ordena las corridas de Actions, no el PC ni las sesiones de Claude que también commitean.
- Impacto: se pierden filas de papel, eventos, biblioteca y ensayos sin aviso.
- Verificación: reproducido en un repo de prueba ("Successfully rebased", quedó solo la versión local). En el estado real, `estado/afinar/ruptura_gap_ruido_M15/estado.json` registra mejor_is 6,9761 y 7,0099, pero el ensayos.csv.gz versionado tiene máximo 6,9102, aunque `guardar()` siempre conserva el mejor (afinar.py:313).
- Fix: quitar `-X theirs`; si el pull trae cambios en estado/, `git rebase --abort` y volver a correr sobre el main nuevo (o fallar sin push). Candado de escritor único (estado/LOCK con dueño y hora) o rama propia para el PC. A largo plazo, estado fuera de git (Supabase/D1) o tablas solo-agregar exportadas como texto.

**A2. Calificación "confirmada" casi sin evidencia del papel.** `minero/papel.py:119-134` (previo), `papel.py:84-91` (mu_fuera/n_fuera), `validate.py:428-429`, `biblioteca.py:141,182`.
- Problema: previo N(mu_fuera, sd²/N0) con N0 ≈ 1.100 sesiones desde 2022, periodo que además se usó para aprobar (media inflada por selección). p_pos supera el listón antes de cualquier operación en papel.
- Verificación (copia de registro.db): p_pos sin papel: zona_de_ruido_A 0,99732; VWAP_Dual_M5 0,99965; ruptura 0,99709; gen_7c9cb6aeed 0,99885; listón 0,99687. En la práctica confirmar = "30 operaciones y no rota".
- Impacto: el paso a dinero real afirma una evidencia que el papel no dio.
- Fix: N0 efectivo de 30-60 sesiones o media recortada; exigir evidencia del papel solo (p. ej. `secuencial()`, que existe y no se usa); previo solo con periodos no usados para elegir.

**A3. Puntaje NaN para estrategias sin operaciones.** `minero/generator.py:308-309`, orden en `generator.py:344,350,371`.
- Causa: con 0 operaciones pf=nan; `nan or 0` → nan; `min(nan,1.0)` → nan. `np.argsort(sc)[::-1]` pone los NaN primero.
- Impacto: estrategias que nunca operan ocupan la élite y los padres; la búsqueda se degrada en silencio (pipeline.py:36 las filtra después).
- Verificación: puntaje 0 ops = nan; argsort desc [2 3 0 1] con el NaN en el índice 2 primero.
- Fix: `pf0 = pf if np.isfinite(pf) else 0.0` en el castigo, y `np.nan_to_num(..., nan=-1e9)` en `evaluar`.

**A4. Prueba "ventaja sobre entrar siempre" rota con solo cortos.** `minero/validate.py:414-419`; llamada sin try en `afinar.py:500`.
- Causa: la base fija `entrada_larga = close > 0` y quita la corta; su espejo `close < 0` nunca ocurre. Con `lados: "corto"` no hay operaciones, `stats` vacío no trae `media_op` → KeyError. Con "ambos", la base solo compra.
- Impacto: una candidata de solo ventas que llegue al examen aborta el afinado; con "ambos" la comparación está sesgada.
- Verificación: trades base (corto) = 0, KeyError 'media_op'; base ambos = solo compras (521).
- Fix: base con entrada larga y corta explícitas iguales a "entrar siempre" en su lado, mismos `lados`; `stb.get("media_op", 0.0)`; que `stats` devuelva todas las claves con 0 operaciones.

**A5. Un fallo puntual tumba la corrida entera.** `minero/trabajador.py:226` (paso_papel), `:237` (paso_busqueda), `:73-74` (sin try por estrategia); `minero/data/mercados.py:91-92,247` (descargas sin try).
- Impacto: no se llama a `marcar_ultima` ni a `exportar`; el step de Actions falla y "Guardar el estado" no corre, se pierde la actualización de datos y papel de esa corrida. Latente para cripto/forex: si cae Binance o HistData, ese mercado queda sin almacén (la caché guarda raw/, no store/) y al entrar una estrategia de ese mercado al papel cae la noche y sus respaldos. Hoy las 16 activas son NQ/ES.
- Fix: try/except por estrategia en paso_papel y alrededor de paso_busqueda con registro claro; en `mercados.actualizar`, try en la descarga y construir siempre con los raw existentes.

**A6. Codificación en Windows.** `minero/trabajador.py:40` y todos los `read_text()/write_text()/open()` sin `encoding` (afinar.py:299,312; aprendizaje.py:116; cartera.py:205; prop/nocturno.py:224,242; mercados.py:324,344).
- Problema: en Windows Python usa cp1252; minero.json tiene "Í" y la lectura falla ('charmap' codec can't decode byte 0x8d). Lo que escriba el PC quedará en cp1252.
- Estado: falla real en su PC NO VERIFICADO (depende de si tiene el modo UTF-8 activo).
- Fix: `encoding="utf-8"` en todos; mínimo `set PYTHONUTF8=1` en los .bat.

### P2

**B1. correr_trabajador.bat sin control de errores.** `scripts/windows/correr_trabajador.bat:8-14`. Si falla el pull, el build o el trabajador, igual commitea y sube con -X theirs (agrava A1). No pasa `--origen manual`, así que sus corridas figuran como "programada". Fix: `if errorlevel 1 exit /b 1` tras cada paso y `--origen manual`.

**B2. Respaldo de Dukascopy nunca funciona.** `minero/data/mercados.py:139`. `float(os.environ.get("MINERO_MIN_DUKAS", "0") or 1e9)` da 0 sin la variable → límite = ahora → todo "sin_tiempo" → RuntimeError (línea 164). Fix: `float(os.environ.get("MINERO_MIN_DUKAS") or 1e9)`.

**B3. Afinado que no converge o termina sin final.** `minero/afinar.py:436` cuenta "estable" cuando final no tiene huella (None == None); `afinar.py:479` usa vecinas aleatorias por tanda, la final de ruptura cambió en 8 tandas seguidas (9f24, c31e, 9f24, 68f9, d8be, c31e, 88f5, d8be). Fix: estable solo si `final.get("huella")`; vecinas deterministas por huella.

**B4. Corridas marcadas como hechas sin hacer el trabajo.** `minero/trabajador.py:240-241` + `:299` (marca_ultima aunque fallen todos los datos, y los respaldos no reintentan); `minero/data/actualizar.py:134-136` (solo print, no va al log); `minero/biblioteca.py:186-190` y `minero/prop/nocturno.py:233-242` (se sella la firma aunque haya errores: no se recalcula hasta que cambie una regla o pasen 6 días); `biblioteca.py:273-277` (reintento sin tope). Fix: no sellar con errores, contar fallos y saltar tras N, no marcar la corrida si NQ no trajo datos.

**B5. Serie diaria que ignora operaciones.** `minero/metrics.py:8-9` con `validate.py:26-36`. `diario()` reindexa a sesiones válidas (≥300 min RTH); las operaciones de medias sesiones o días con huecos cuentan en neto/PF pero no en caída máxima, Sharpe, Monte Carlo de días ni simulación de fondeo. Verificado: neto -300, suma diaria 200, dd 0. Fix: unir los días con operaciones al índice antes del reindex.

**B6. Papel reescrito cada noche.** `minero/papel.py:42-50`, `minero/registro.py:88-92` (INSERT OR REPLACE), `minero/data/actualizar.py:170-178` (reescala la historia en cada roll). Un roll o un cambio de motor cambia el P&L "en papel" pasado y las decisiones de retiro/confirmación. Fix: guardar las operaciones de papel una vez por sesión nueva y versionar el motor.

**B7. Periodo ciego usado como filtro en cada corrida.** `minero/validate.py:428-429`, `minero/pipeline.py:35,69`; `panel.py:220` usa `n_pruebas=1`. Dos búsquedas diarias filtran por CIEGO, que deja de ser ciego; el Sharpe deflactado cuenta solo la corrida actual y ni DSR ni PBO entran en `aprobada`. Fix: acumular pruebas en registro.db, exigir DSR ≥ 0,95 y tratar el ciego como examen de pocas consultas.

**B8. Sesgos optimistas latentes del motor.** `minero/engine.py:94-98` el stop diario se llena al nivel exacto aunque el minuto abra más allá (verificado: abre 90, sale 97,5); `engine.py:99-101` límite llenado y objetivo tocado en el mismo minuto cuenta como ganancia. Hoy latentes (stop_dia 0, ninguna estrategia usa "limite"). Fix: llenar al open si hay hueco; no evaluar el objetivo en el minuto de llenado de una límite.

**B9. Cómputo desperdiciado.** `minero/validate.py:26` `sesiones()` sin caché (9,7 ms por llamada contra 4,6 ms del backtest en datos sintéticos); `generator.py:304` corre 2017-2026 para usar solo IS; `validate.py:224-231` Monte Carlo de precios copia el M1 completo 8 veces; `biblioteca.py:288-307` re-backtestea toda la biblioteca (92 filas y creciendo) cada corrida, también a mediodía; backtests repetidos de las activas en trabajador.py:143,244,275, biblioteca.py:412, cartera.py:73; `mercados.py:295-310` reconstruye el parquet desde todos los zips; `actualizar.py:121,183` reescribe el parquet por fuente. Impacto: el tiempo crece hacia el límite de 75 min (tiempos reales NO VERIFICADO). Fix: lru_cache en sesiones, cortar arrays en `searchsorted(tday, 20220101)`, guardar la serie diaria 2017-2023 por huella, un backtest por estrategia por corrida, almacén incremental.

**B10. Cachés de indicadores sin tope.** `minero/strategy.py:93-105` (clave con `id(b)`), `minero/data/store.py:35` (lru 32 < 40 combinaciones), `indicators.py:413-414` (`_c` sin límite). Al expulsar barras, los indicadores viejos siguen vivos. Memoria real NO VERIFICADO. Fix: clave (sym, tf), limpiar junto con `barras.cache_clear()`, LRU en `_c`, `Pool(maxtasksperchild=200)`.

**B11. Panel: 1,8 MB de JSON dentro del bundle.** `panel/scripts/copiar-datos.mjs:7`, `panel/src/App.jsx:3`, `vite.config.js:3` (chunkSizeWarningLimit oculta el aviso). Cada corrida invalida la caché de todo el JS. Fix: copiar a public/ y cargar con fetch; recortar series de equity y campos que el panel no usa.

**B12. Exposición si falla la protección de Vercel.** NO VERIFICADO. `panel/src/App.jsx:3`, `minero/panel.py:491-492`. El bundle lleva el spec completo de cada estrategia, el Pine y la sección `ia` de minero.json (url, nombre de la variable de la clave; no la clave). Fix: confirmar que Vercel Authentication cubre todos los despliegues y dominios; quitar `config.ia` del export.

**B13. Dependencias sin fijar.** `requirements.txt` (todo `>=`), `trabajador.yml:69` y `scripts/windows/instalar.bat` (yfinance sin versión). En este entorno ya resuelve pandas 3.x. Fix: requirements.lock con versiones exactas.

**B14. Historial de git crece en cada corrida.** `trabajador.yml:109` (`git add estado`): ~1,2 MB de registro.db, 1,8 MB de datos.json, ensayos y parquet en cada commit, 2+ veces al día. Crecimiento anual NO VERIFICADO (clon superficial). Fix: sacar datos.json, ensayos crudos y busqueda_* a releases/artefactos; no versionar el binario.

### P3

- C1. `.github/workflows/mercados.yml:42,52,57`: `${{ inputs.simbolos }}` interpolado en `run:` (inyección de shell; solo puede lanzarlo quien tiene escritura). Fix: pasar por `env:` y validar `^[A-Z]+$`.
- C2. `trabajador.yml:99-101,110-111`: salidas del vigilante interpoladas en `run:`; hoy seguro (valores fijos), patrón frágil. Fix: `env:`.
- C3. Acciones sin fijar por SHA: trabajador.yml:49,61,73,79; mercados.yml:24,25,32,45. Fix: SHA + Dependabot.
- C4. `panel/vercel.json`: faltan CSP, X-Content-Type-Options y Permissions-Policy (HSTS NO VERIFICADO). Impacto bajo: no hay punto de inyección HTML.
- C5. `minero/registro.py:30` hora local frente a UTC en trabajador.py:194: el PC (UTC-5) y Actions mezclan horas en Actividad; rotación por `time.localtime()`. Fix: UTC en todo.
- C6. `minero/trabajador.py:136` (y :123,125,253; afinar.py:589): semilla y mercado solo por fecha y modo; corridas manuales del mismo día repiten la búsqueda (4 carpetas `*_s202612220` del 22-12 con los mismos gen_*). Fix: sumar origen, hora o GITHUB_RUN_ID.
- C7. Escrituras no atómicas: trabajador.py:210, afinar.py:312-316, actualizar.py:104,183, mercados.py:88,310. Un estado.json cortado rompe el afinado en cada corrida (afinar.py:299 sin try). Fix: escribir a .tmp y `os.replace`.
- C8. `minero/biblioteca.py:428` y `trabajador.py:156`: `max()` con NaN devuelve NaN y deja pasar correlaciones altas. Fix: `np.nanmax`. Además biblioteca.py:431 aplica el filtro barato (CIEGO neto) después del backtest caro.
- C9. `minero/data/build.py:101,106` y `mercados.py:299-300`: convertir a NY sin zona y `drop_duplicates("ts")` borra 60 velas por año en el cambio de horario de noviembre. Fix: quitar duplicados en UTC.
- C10. `minero/validate.py:388`: "Costos dobles" multiplica por 1,5.
- C11. `minero/engine.py:17,55`: razones 4 (tiempo) y 9 (giro) nunca se asignan; todo queda como 3.
- C12. `minero/generator.py:286`: `mutar` fija M5/M15/M30 e ignora `tfs`.
- C13. Errores tragados sin registro: generator.py:306, validate.py:114 (escala_usd = 1.0 ante cualquier error), mercados.py:325,345, panel.py:493,503, pipeline.py:20 (silencia todos los RuntimeWarning).
- C14. `minero/data/descargar.py:9-25`: fuentes de terceros sin commit ni checksum; `urlretrieve` deja archivos a medias que nunca se vuelven a bajar. Fix: .part + rename y sha256.
- C15. `panel/src/views/Resumen.jsx:82`: sin activas, `Math.min(...[])` → Infinity → fecha "NaN".
- C16. `panel/src/lib/vista.js:92` + `App.jsx:71`: sondeo cada 400 ms y listeners por panel además del IntersectionObserver; `useAhora(30000)` re-renderiza toda la vista cada 30 s.
- C17. `trabajador.yml:85`: caché `cripto-forex-${run_id}` crea una entrada por corrida (límite 10 GB; tamaño NO VERIFICADO). Fix: clave por día o mes.
- C18. `trabajador.yml:29-32,56-57`: `simular` corre un ciclo real y queda como "respaldo" (corrida 15, 04:37 UTC).
- C19. `minero/cartera.py:117` y 69,105-106,121-122: reglas, calendario y comisión de NQ para todos los miembros (latente con cripto/forex).
- C20. `export/pine/ruptura_gap_ruido_M15.pine` huérfano: ningún código escribe en export/.

## Revisado y correcto

- Secretos: búsqueda por patrones (GitHub, OpenAI, Anthropic, AWS, Slack, Google, JWT, Vercel, HF, claves privadas), correos y rutas personales, también con `strings` en .db y .parquet: nada. La clave de IA solo sale de una variable de entorno (ia.py:28) y no se registra.
- Sin zip slip (zips leídos en memoria), sin pickle/eval/yaml.load/allow_pickle/shell=True, TLS sin tocar, URLs con host fijo.
- SQL parametrizado; los procesos de multiprocessing no tocan SQLite.
- Indicadores causales; velas ancladas a 9:30 con ejecución en el minuto siguiente; espejo largo/corto correcto; DSR y PBO bien calculados; ajuste por roll en el sentido correcto; llenados stop/límite con hueco bien.
- vigilante.py: 6 casos de ventanas UTC dan lo esperado.
- Panel sin dangerouslySetInnerHTML ni href dinámicos; Vite sin sourcemaps.

## NO VERIFICADO

- Configuración real de Vercel Authentication, dominios y cabeceras.
- Retrasos y cancelaciones reales de GitHub Actions; tamaño de cachés.
- Codificación del PC de Windows.
- Tiempos y memoria reales con datos completos.
- Historial de git (clon de 1 commit).
- Zona horaria de los CSV de usidx (build.py:99 asume UTC; exports MT5 suelen venir en hora del servidor UTC+2/+3) y de BARS (build.py:174). Comprobación sugerida: pico de volumen a las 9:30 NY.
- Detección de roll en actualizar.py:161-166 y build.py:190-193 (puede confundir un pico de noticias con el roll).
- Formato de `time_et` de mihaixc/nq-data (si trae zona, actualizar.py:134 tragaría el error y no entrarían barras nuevas de NQ).
