# Cómo rellenar los huecos de datos con tus plataformas (gratis)

El minero arma las velas de 1 minuto con datos públicos. Desde el 23 de diciembre de 2026 también usa las
velas de 3 minutos de ES de TradingView para el hueco de ES de marzo de 2024 a junio de 2025. Lo que sigue
faltando, a la fecha de esta guía:

| Mercado | Falta | Contratos a exportar (NinjaTrader) |
|---|---|---|
| NQ | 7 de marzo a 20 de junio de 2024 | NQ 03-24, NQ 06-24, NQ 09-24 (del 1 de marzo al 28 de junio de 2024) |
| YM | desde el 7 de marzo de 2024 hasta el 12 de diciembre de 2026 | YM 03-24 a YM 03-27 (uno por trimestre) |
| ES | 9 de octubre a 12 de diciembre de 2026 (Yahoo rellena con velas de 5 min desde fines de octubre) | ES 12-26, ES 03-27 |
| ES (mejora) | marzo de 2024 a junio de 2025 está en velas de 3 minutos | ES 06-24 a ES 09-25 |

Conviene exportar unos días de más antes y después de cada hueco: el importador usa ese solape para
comprobar la hora y empalmar los precios.

## Opción A: NinjaTrader 8 con la conexión de tu cuenta de fondeo

Las firmas de fondeo dan una conexión de datos (Rithmic o Tradovate) que NinjaTrader puede usar.

1. Abre NinjaTrader 8 y conéctate con la conexión de tu cuenta (Conexiones > la de tu firma).
2. En la ventana principal: **Herramientas > Datos históricos** (Tools > Historical Data).
3. En la sección **Cargar** (Load / Download): elige el instrumento con su contrato (por ejemplo `NQ 06-24`),
   tipo **Último** (Last), intervalo **Minuto**, y las fechas. Pulsa **Descargar**. Repite con cada contrato.
   Si la conexión no trae tanto tiempo atrás, la ventana lo dice: anótalo y sigue con lo que sí baje.
4. En la sección **Exportar** (Export): mismo instrumento, Último, Minuto y fechas. Pulsa **Exportar** y guarda
   el archivo (`NQ 06-24.Last.txt`). No cambies el nombre: el contrato sale de ahí.
5. Mándame los archivos por el chat del proyecto, o impórtalos tú (abajo).

La zona horaria de NinjaTrader no importa: el importador la detecta sola.

## Opción B: TradingView (más lento con el plan gratis)

1. Gráfico de `NQ1!` (o `ES1!`, `YM1!`) en 1 minuto, sin ajuste de contratos (back-adjust apagado).
2. Con Repetición de barras (Replay) ve a la fecha del hueco y usa **Exportar datos del gráfico**.
   El plan gratis carga pocas velas, así que salen varios archivos cortos; todos sirven.
3. Mándamelos o impórtalos.

## Importar en tu PC

```
python -m minero.data.importar "C:\exportes\NQ 03-24.Last.txt" "C:\exportes\NQ 06-24.Last.txt" "C:\exportes\NQ 09-24.Last.txt" --simbolo NQ
python -m minero.data.build NQ
python -m minero.data.candado_velas cerrar CARPETA_PRIVADA
git add -f estado/velas && git commit -m "Datos importados NQ 2024" && git push
```

Con `--probar` solo revisa los archivos y muestra el informe de calidad, sin guardar.
El informe dice cuántas sesiones completas hay y, donde se solapa con lo que ya tenemos, cuánto coinciden
las variaciones vela a vela (lo normal es una correlación de 0,99 o más).

Lo importado queda en `importados/` dentro de la carpeta privada (`MINERO_PRIVADO`) y entra al repo solo con candado, en
`estado/velas/`: GitHub Actions lo abre en cada corrida con la clave guardada (ver `docs/velas-limpias.md`).
Para cada sesión el minero usa la mejor fuente que la tenga: los contratos 2017-2024 y la serie de 2024-2026
primero, después lo importado, y al final las velas de 3 minutos de TradingView.
