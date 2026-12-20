# Reglas de prop firms

Un archivo por firma, programa y tamaño (estándar: 50K, para que todas se calculen igual y solo cambien las reglas).
Cada archivo guarda:

- `fuentes`: la página oficial de la firma de donde sale cada dato, con la fecha en que se leyó (`leido`) y la fecha de la página si la muestra.
- `fases`: la evaluación (una o dos fases): objetivo, drawdown (`estatico`, `eod_trailing`, `intradia_trailing`) y dónde se bloquea
  (`lock_ganancia`, en USD sobre el saldo inicial), pérdida diaria (`pausa` = se para el día, `falla` = se quema), consistencia
  (mejor día / beneficio total), días mínimos y máximo de micros.
- `fondeada`: las mismas reglas en la cuenta fondeada más las de pago (días ganadores, ganancia mínima por día, mínimo y máximo por
  pago, % del beneficio que se puede retirar, reparto, número máximo de pagos, colchón, qué pasa con el drawdown tras pagar).
- `no_verificado`: todo lo que no se pudo confirmar en la web oficial. El simulador lo copia en cada informe.
- `supuestos`: cómo se interpretó una regla cuando el texto oficial deja lugar a dudas.

Regla de oro: si un dato no está en la web oficial, va en `no_verificado` (o queda en `null`), nunca inventado.
Cuando una firma cambie sus reglas, se edita el archivo, se sube `version` y se actualizan las fechas.

Reglas leídas el 20 de diciembre de 2026: Topstep, Tradeify (Select y Perps), Lucid, Apex, Alpha Futures (Standard y Zero),
NYS Markets (Thunder), FTMO (2-Step y 1-Step), The5ers (High Stakes) y MyFundedPerps (Elite).

## Uso

```
python -m minero.prop.adaptar --estrategia strategies/ruptura_gap_ruido_M15.json
python -m minero.prop.adaptar --estrategia strategies/zona_de_ruido_A.json --reglas lucid_flex_50k --precio lucid_flex_50k=120
python -m minero.prop.adaptar --estrategia strategies/zona_de_ruido_A.json --objetivo rapido --precio lucid_flex_50k=120 tradeify_select_flex_50k=150
```

`--objetivo valor` (por defecto) busca lo que más deja por cuenta comprada; `rapido` busca lo que más deja por sesión de evaluación,
para rotar muchas cuentas (necesita el precio). Los informes quedan en `estado/resultados/prop/`.
Las reglas de perpetuos se guardan pero no se simulan con estrategias de NQ.
