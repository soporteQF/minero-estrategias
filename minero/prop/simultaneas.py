"""Operaciones abiertas a la vez en una cartera: su peor y su mejor punto juntos, minuto a minuto.

El simulador de cuentas (simulador.correr) recorre las operaciones de un día de una en una: antes de sumar cada
una mira su peor punto (MAE) con lo ya cerrado. Si dos operaciones de una cartera están abiertas al mismo tiempo,
la segunda no ve el flotante de la primera, y la caída dentro del día sale menor que la real (las firmas cuentan
el flotante de todo lo abierto). Con esto, cada grupo de operaciones que se pisan pasa al simulador como una
sola operación: su resultado es la suma, y su peor (y mejor) punto es el del flotante de todas juntas en cada
minuto, con el extremo de cada vela en contra (o a favor) de cada una. Las que no se pisan quedan igual.
"""
import numpy as np
import pandas as pd


def _usd(tr):
    """Peor y mejor punto en USD de cada operación, igual que Historial."""
    pnl = tr["pnl"].to_numpy(float)
    mae = np.minimum(tr["mae"].to_numpy(float) * tr["pv_ref"].to_numpy(float) - tr["comm"].to_numpy(float), pnl)
    mfe = np.maximum(tr["mfe"].to_numpy(float) * tr["pv_ref"].to_numpy(float) - tr["comm"].to_numpy(float), pnl)
    return mae, mfe


def grupos(tr):
    """Número de grupo de cada operación (ordenadas por entrada): se pisan si una entra antes de que salga otra."""
    ent = tr["entrada"].to_numpy(); sal = tr["salida"].to_numpy(); td = tr["tday"].to_numpy()
    g = np.zeros(len(tr), np.int64); k = -1; fin = None; dia = None
    for i in range(len(tr)):
        if fin is None or td[i] != dia or ent[i] >= fin:
            k += 1; fin = sal[i]; dia = td[i]
        elif sal[i] > fin:
            fin = sal[i]
        g[i] = k
    return g


def juntar(tr, velas):
    """tr: operaciones de 1 micro con entrada, salida, tday, dir, px_ent, pnl, mae, mfe, comm, pv_ref y sym.
    velas: {sym: DataFrame de 1 minuto con ts, h, l} (los mismos precios con los que el motor midió el MAE).
    Devuelve un DataFrame (tday, entrada, salida, pnl, mae_usd, mfe_usd, n) con un renglón por grupo."""
    tr = tr.sort_values(["tday", "entrada"], kind="stable").reset_index(drop=True)
    mae, mfe = _usd(tr)
    g = grupos(tr)
    arr = {s: (v["ts"].to_numpy(), v["h"].to_numpy(float), v["l"].to_numpy(float)) for s, v in velas.items()}
    out = []
    for k, idx in pd.Series(np.arange(len(tr))).groupby(g):
        idx = idx.to_numpy()
        fila = tr.iloc[idx[0]]
        if len(idx) == 1:
            out.append((fila["tday"], fila["entrada"], fila["salida"], float(tr["pnl"].iat[idx[0]]), mae[idx[0]], mfe[idx[0]], 1))
            continue
        sub = tr.iloc[idx]
        t0 = sub["entrada"].min(); t1 = sub["salida"].max()
        # reloj común: los minutos de todos los mercados del grupo entre la primera entrada y la última salida
        reloj = np.unique(np.concatenate([arr[s][0][np.searchsorted(arr[s][0], np.datetime64(t0)):
                                                     np.searchsorted(arr[s][0], np.datetime64(t1), "right")]
                                          for s in sub["sym"].unique()]))
        peor = np.zeros(len(reloj)); mejor = np.zeros(len(reloj))
        for _, o in sub.iterrows():
            ts, hh, ll = arr[o["sym"]]
            # la vela vigente en cada minuto del reloj (si un mercado no tiene vela ese minuto, la anterior)
            j = np.clip(np.searchsorted(ts, reloj, "right") - 1, 0, len(ts) - 1)
            a, b = np.datetime64(o["entrada"]), np.datetime64(o["salida"])
            dentro = (reloj >= a) & (reloj <= b); despues = reloj > b
            px = float(o["px_ent"]); d = float(o["dir"]); pv = float(o["pv_ref"]); cm = float(o["comm"])
            contra = np.where(d > 0, ll[j], hh[j]); favor = np.where(d > 0, hh[j], ll[j])
            peor += np.where(dentro, d * (contra - px) / px * pv - cm, 0.0) + np.where(despues, o["pnl"], 0.0)
            mejor += np.where(dentro, d * (favor - px) / px * pv - cm, 0.0) + np.where(despues, o["pnl"], 0.0)
        p = float(sub["pnl"].sum())
        # el peor punto no puede quedar por encima del resultado final (ni el mejor por debajo)
        out.append((fila["tday"], t0, t1, p, min(float(peor.min()), p), max(float(mejor.max()), p), len(idx)))
    return pd.DataFrame(out, columns=["tday", "entrada", "salida", "pnl", "mae_usd", "mfe_usd", "n"])
