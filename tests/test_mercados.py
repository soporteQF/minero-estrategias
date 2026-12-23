"""B2: sin MINERO_MIN_DUKAS la descarga de Dukascopy no tiene límite de tiempo (antes el límite era 'ya')."""
from datetime import date, timedelta
from minero.data import mercados


def test_dukascopy_sin_variable_no_se_queda_sin_tiempo(monkeypatch, tmp_path):
    monkeypatch.delenv("MINERO_MIN_DUKAS", raising=False)
    monkeypatch.setattr(mercados, "RAW_DIR", tmp_path)
    pedidos = []
    monkeypatch.setattr(mercados, "_bajar", lambda url, **k: pedidos.append(url) or b"x")
    hace = date.today() - timedelta(days=5)
    n = mercados.descargar_dukascopy("EURUSD", log=lambda m: None, desde=hace)
    assert n == len(pedidos) > 0


def _zip_binance(p, inicio, minutos, precio):
    import io, zipfile
    import pandas as pd
    t = pd.date_range(inicio, periods=minutos, freq="min", tz="UTC")
    ms = (t - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1ms")
    filas = "\n".join(f"{int(x)},{precio},{precio + 1},{precio - 1},{precio},1" for x in ms)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(p.stem + ".csv", filas + "\n")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b.getvalue())


def test_construir_incremental_igual_que_completo(monkeypatch, tmp_path):
    import pandas as pd
    raw = tmp_path / "raw"; store = tmp_path / "store"
    monkeypatch.setattr(mercados, "RAW_DIR", raw)
    monkeypatch.setattr(mercados, "STORE_DIR", store)
    c = raw / "binance" / "BTCUSDT"
    _zip_binance(c / "BTCUSDT-1m-2024-10.zip", "2024-10-31 20:00", 600, 100.0)
    _zip_binance(c / "BTCUSDT-1m-2024-11.zip", "2024-11-01 00:00", 3 * 1440, 101.0)   # incluye el cambio de horario (3-nov)
    mercados.construir("BTC", log=lambda m: None)
    _zip_binance(c / "dias" / "BTCUSDT-1m-2024-11-04.zip", "2024-11-04 00:00", 1440, 102.0)
    inc = mercados.construir("BTC", log=lambda m: None)
    a = pd.read_parquet(store / "BTC_M1.parquet")
    mercados.construir("BTC", log=lambda m: None, completo=True)
    b = pd.read_parquet(store / "BTC_M1.parquet")
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))
    assert len(b) == b["ts"].size == 6000            # minutos UTC únicos: no se pierde la hora repetida de noviembre (C9)
    assert b["ts"].duplicated().sum() == 60          # 1:00-2:00 del 3-nov aparece dos veces en hora de NY
