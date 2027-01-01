"""Días especiales del calendario: vencimientos de opciones, días de la Fed y fin o inicio de mes.

Todo se conoce antes de abrir la sesión (un calendario publicado), así que no mira el futuro.
Fechas de la Fed: día del comunicado (segundo día de cada reunión programada), tomadas de las páginas de
calendarios de federalreserve.gov (históricas 2011-2020 y la de 2021-2027; las de 2027 son provisionales
hasta que la reunión anterior las confirma). Las reuniones extraordinarias no se cuentan: no se sabían antes.
"""
from functools import lru_cache
import numpy as np
import pandas as pd

FED = [
    20110126, 20110315, 20110427, 20110622, 20110809, 20110921, 20111102, 20111213,
    20120125, 20120313, 20120425, 20120620, 20120801, 20120913, 20121024, 20121212,
    20130130, 20130320, 20130501, 20130619, 20130731, 20130918, 20131030, 20131218,
    20140129, 20140319, 20140430, 20140618, 20140730, 20140917, 20141029, 20141217,
    20150128, 20150318, 20150429, 20150617, 20150729, 20150917, 20151028, 20151216,
    20160127, 20160316, 20160427, 20160615, 20160727, 20160921, 20161102, 20161214,
    20170201, 20170315, 20170503, 20170614, 20170726, 20170920, 20171101, 20171213,
    20180131, 20180321, 20180502, 20180613, 20180801, 20180926, 20181108, 20181219,
    20190130, 20190320, 20190501, 20190619, 20190731, 20190918, 20191030, 20191211,
    20200129, 20200429, 20200610, 20200729, 20200916, 20201105, 20201216,
    20210127, 20210317, 20210428, 20210616, 20210728, 20210922, 20211103, 20211215,
    20220126, 20220316, 20220504, 20220615, 20220727, 20220921, 20221102, 20221214,
    20230201, 20230322, 20230503, 20230614, 20230726, 20230920, 20231101, 20231213,
    20240131, 20240320, 20240501, 20240612, 20240731, 20240918, 20241107, 20241218,
    20250129, 20250319, 20250507, 20250618, 20250730, 20250917, 20251029, 20251210,
    20260128, 20260318, 20260429, 20260617, 20260729, 20260916, 20261028, 20261209,
    20270127, 20270317, 20270428, 20270609, 20270728, 20270915, 20271027, 20271117,
]

TIPOS = ("opex", "opex_trimestral", "semana_opex", "fed", "antes_fed", "despues_fed", "fin_mes", "inicio_mes")


def _tercer_viernes(anio, mes):
    d = pd.Timestamp(anio, mes, 15)
    return d + pd.Timedelta(days=(4 - d.weekday()) % 7)


@lru_cache(maxsize=64)
def _marcas(dias_key):
    """dias_key: tupla de sesiones (AAAAMMDD) del mercado, ordenadas. Devuelve un dict tipo -> arreglo bool."""
    dias = np.array(dias_key, dtype=np.int64)
    fechas = pd.to_datetime(pd.Series(dias).astype(str), format="%Y%m%d")
    n = len(dias)
    out = {t: np.zeros(n, bool) for t in TIPOS}
    if n == 0:
        return out
    ym = (fechas.dt.year * 100 + fechas.dt.month).to_numpy()
    # vencimiento mensual: tercer viernes (o la última sesión antes, si ese día no hubo mercado)
    for y, m in sorted(set(zip(fechas.dt.year, fechas.dt.month))):
        tv = int(_tercer_viernes(y, m).strftime("%Y%m%d"))
        k = int(np.searchsorted(dias, tv, "right")) - 1
        # el mismo viernes, o la sesión anterior si ese viernes no hubo mercado (y ya hay sesiones después)
        if k >= 0 and ym[k] == y * 100 + m and (dias[k] == tv or (k + 1 < n and dias[k + 1] > tv)):
            out["opex"][k] = True
            if m in (3, 6, 9, 12):
                out["opex_trimestral"][k] = True
            sem = fechas.iloc[k] - pd.Timedelta(days=fechas.iloc[k].weekday())   # lunes de esa semana
            j = k
            while j >= 0 and fechas.iloc[j] >= sem:
                out["semana_opex"][j] = True
                j -= 1
    fed = np.isin(dias, np.array(FED, dtype=np.int64))
    out["fed"] = fed
    out["antes_fed"] = np.r_[fed[1:], False]
    out["despues_fed"] = np.r_[False, fed[:-1]]
    # fin / inicio de mes: las 2 últimas y las 2 primeras sesiones de cada mes
    cambio = np.r_[True, ym[1:] != ym[:-1]]
    ini = np.flatnonzero(cambio)
    fin = np.r_[ini[1:] - 1, n - 1]
    for a, z in zip(ini, fin):
        out["inicio_mes"][a:min(a + 2, z + 1)] = True
        if z < n - 1:      # el último mes de la serie todavía no terminó
            out["fin_mes"][max(a, z - 1):z + 1] = True
    return out


def marca_por_barra(tday, tipo):
    """Arreglo bool: la barra pertenece a una sesión del tipo pedido. Las sesiones futuras del último mes no
    se marcan como fin de mes (no se sabe cuál será la última hasta que pasa), salvo que ya sean las dos últimas
    sesiones hábiles del calendario de lunes a viernes."""
    tday = np.asarray(tday, dtype=np.int64)
    dias = np.unique(tday)
    m = _marcas(tuple(int(x) for x in dias))[tipo]
    if tipo == "fin_mes" and len(dias):
        # el mes en curso: sus 2 últimos días hábiles (lunes a viernes) se conocen de antemano
        ult = pd.Timestamp(str(int(dias[-1])))
        fin_mes = ult + pd.offsets.BMonthEnd(0)
        habiles = pd.bdate_range(fin_mes - pd.Timedelta(days=6), fin_mes)[-2:]
        claves = {int(d.strftime("%Y%m%d")) for d in habiles}
        mes = ult.year * 100 + ult.month
        m = m.copy()
        for j in range(len(dias) - 1, -1, -1):
            if dias[j] // 100 != mes:
                break
            m[j] = int(dias[j]) in claves
    idx = np.searchsorted(dias, tday)
    return m[idx]
