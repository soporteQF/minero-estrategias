# Minero de estrategias

Sistema propio inspirado en StrategyQuant X: **genera, valida y (pronto) evoluciona** estrategias de
trading intradía en futuros de índices (NQ/MNQ, ES/MES, YM/MYM). Todo corre en la nube.

## Cómo funciona

1. **Datos** (`minero/data/build.py`): barras de 1 minuto 2017-2026 armadas con datos públicos, con
   cambio de contrato según el calendario de CME y ajuste por proporción. De ahí salen M5, M15, M30 y H1
   (anclados a las 9:30 NY).
2. **Estrategia en JSON** (`minero/strategy.py`): condiciones de entrada con bloques (VWAP, rango de
   apertura, zona de ruido, máximos/mínimos previos, EMA, RSI, Bollinger, Donchian…), tipo de orden,
   stop, objetivo, trailing y horario. El lado corto es el espejo del largo.
3. **Motor** (`minero/engine.py`): la señal sale de la temporalidad elegida (M5 o mayor) pero la ejecución
   se simula **minuto a minuto**, con deslizamiento, comisión y la regla conservadora de "stop primero".
   Resultados en USD con 1 micro **a precio de hoy**, para comparar 2017 con 2026.
4. **Validador** (`minero/validate.py`): IS 2017-2021, OOS 2022-2023 y CIEGO 2024-hoy, Monte Carlo de
   precios, de días y de operaciones saltadas, costos dobles, multi-mercado, parámetros vecinos,
   walk-forward y Sharpe deflactado.
5. **Generador genético** (`minero/generator.py`): islas, cruce, mutación, sangre nueva y castigo por
   complejidad. El puntaje solo mira 2017-2021.
6. **Embudo** (`minero/pipeline.py`): genera → filtra → examina → veredicto en el periodo ciego.
7. **Perfiles** (`profiles/`): `dinero_real` y `fondeo_lucid_25k`. Cada uno define costos, tamaño,
   reglas y los umbrales de aprobación.

## Uso

```
pip install -r requirements.txt
python -m minero.data.build NQ ES YM          # una vez (necesita los datos crudos en MINERO_DATA/raw)
python -m minero.pipeline --perfil dinero_real --islas 4 --poblacion 50 --generaciones 20
```

## Datos (gratis, de repositorios públicos de GitHub)

- 2017 - mar 2024: `yakki-minati/US.Index.Futures.Data` (contratos individuales de NQ, ES y YM, 1 minuto, UTC).
- jun 2024 - oct 2026: `kfccolonel1/BARS` (NQ y ES continuos de 1 minuto, hora NY, varias fuentes unidas).
- Hueco sin datos: 15 mar - 20 jun 2024 (NQ) y mar 2024 - jun 2025 (ES). Para producción conviene Databento.
