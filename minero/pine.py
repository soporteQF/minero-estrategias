"""Traductor de estrategias del minero a Pine Script v6 (TradingView).

Cada bloque del generador (indicadores, condiciones, órdenes, salidas, horarios) tiene aquí su
equivalente en Pine, escrito para reproducir el motor lo más fielmente posible:

  * Señales al cierre de la vela de la temporalidad de la estrategia; la orden se llena en la apertura
    de la vela siguiente (igual que el motor, que entra en el minuto siguiente al cierre de la vela).
  * Horarios en hora de Nueva York, sin importar la zona horaria del gráfico.
  * Nada mira el futuro: todos los niveles usan solo velas cerradas o la vela actual al cierre.
  * Stop, objetivo y trailing se fijan al dar la señal, relativos al precio de entrada (en ticks).

Si un bloque no tiene traducción fiel, se anota en 'faltantes' y NO se genera el script.

Diferencias que quedan y que la lista de control ayuda a ver:
  * Datos: TradingView no usa exactamente nuestras velas (volumen, rollos del contrato).
  * Dentro de la vela: el motor revisa stop y objetivo minuto a minuto; TradingView supone un recorrido
    dentro de la vela salvo que se active "Bar Magnifier" (planes de pago).
  * Indicadores con memoria (EMA, ATR) arrancan en otra fecha; convergen en pocas decenas de velas.
"""
import hashlib
import json
import math

from . import pine_bloques as blq
from . import gestion
from .config import SPECS
from .strategy import espejo, hm

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30}
SIMBOLO_TV = {"NQ": "MNQ1!", "ES": "MES1!", "YM": "MYM1!", "BTC": "BINANCE:BTCUSDT", "ETH": "BINANCE:ETHUSDT",
              "EURUSD": "FX:EURUSD", "GBPUSD": "FX:GBPUSD", "USDJPY": "FX:USDJPY"}
TICK_TV = {"BTC": 0.01, "ETH": 0.01, "EURUSD": 0.00001, "GBPUSD": 0.00001, "USDJPY": 0.001}
NOMBRES_REG = {"dix_pct": "DIX", "gex_pct": "GEX", "gex": "GEX", "gex_neg": "GEX", "vix_pct": "VIX", "vix": "VIX", "vix_ts": "VIX"}

def _num(x):
    x = float(x)
    if x == int(x) and abs(x) < 1e15:
        return f"{int(x)}.0"
    return repr(round(x, 10))


def _clave(e):
    return e["i"] + "".join(f"_{k}{str(v).replace('.', 'p').replace('-', 'm')}"
                            for k, v in sorted(e.items()) if k != "i")


NOMBRES_NIVEL = {
    "sma": "SMA", "ema": "EMA", "bb_up": "Bollinger arriba", "bb_dn": "Bollinger abajo",
    "donch_hi": "Máximo del canal", "donch_lo": "Mínimo del canal", "vwap": "VWAP", "vwap_eth": "VWAP 24 h",
    "rth_open": "Apertura 9:30", "pdh": "Máximo de ayer", "pdl": "Mínimo de ayer", "pdc": "Cierre de ayer",
    "onh": "Máximo nocturno", "onl": "Mínimo nocturno", "or_high": "Máximo del rango de apertura",
    "or_low": "Mínimo del rango de apertura", "noise_up": "Zona de ruido arriba", "noise_dn": "Zona de ruido abajo",
    "dia_h": "Máximo del día", "dia_l": "Mínimo del día", "ext_up": "Extremo proyectado arriba",
    "ext_dn": "Extremo proyectado abajo", "vwb_up": "Banda del VWAP arriba", "vwb_dn": "Banda del VWAP abajo", "pwh": "Máximo de la semana pasada", "pwl": "Mínimo de la semana pasada",
}


def _fecha(n):
    n = str(n)
    return f"{int(n[6:])}/{int(n[4:6])}/{n[:4]}"


def _siguiente_sesion(d):
    """Siguiente día en que abren los futuros de índices: salta fines de semana, Navidad, Año Nuevo y Viernes Santo."""
    import pandas as pd
    from pandas.tseries.holiday import GoodFriday
    while True:
        d = d + pd.offsets.BDay(1)
        if (d.month, d.day) not in ((12, 25), (1, 1)) and d not in GoodFriday.dates(d - pd.Timedelta(days=2), d + pd.Timedelta(days=2)):
            return d


def sesiones_regimen(q):
    """(sesiones AAAAMMDD en que se cumple la condición de régimen, última sesión que se conoce)."""
    import numpy as np
    import pandas as pd
    from .regimen import diario, por_sesion
    from .data.store import m1
    d = diario()
    if d is None:
        return [], 0
    ult = pd.Timestamp(str(int(d["fecha"].iloc[-1])))
    prox = int(_siguiente_sesion(ult).strftime("%Y%m%d"))      # el dato de un día sirve para la sesión siguiente
    u = [int(x) for x in np.unique(m1("NQ")["tday"].values) if int(x) <= prox]
    if u and u[-1] < prox:
        u.append(prox)
    v = pd.to_numeric(por_sesion(u)[q["var"]], errors="coerce")
    ok = v.notna() & (v >= q.get("min", -np.inf)) & (v <= q.get("max", np.inf))
    return [int(x) for x in v.index[ok]], prox


class Traductor:
    def __init__(self, s, perfil=None, ref=None):
        self.s = s
        self.perfil = perfil or {}
        self.ref = ref
        self.tf = s.get("tf", "M5")
        self.tfmin = TF_MIN.get(self.tf, 60)
        self.sym = s.get("simbolo", "NQ")
        self.clase = SPECS[self.sym].get("clase", "indices")
        self.avisos = []
        self.ses_visibles = blq.SES_VISIBLES
        self.caduca = False      # el script lleva datos con fecha: hay que volver a generarlo cada tanto
        self.reg_hasta = None
        self.desde = 0           # AAAAMMDD: primera sesión con señal, si el script no las da en todo el gráfico
        self.faltantes = []
        self.bloques = []        # código de indicadores, en orden de dependencia
        self.hechos = set()
        self.conds = []          # variables auxiliares de condiciones (cruces)
        self.n_aux = 0
        self.usa_atr = False
        self.niveles = []        # niveles de precio que usan las reglas (para dibujarlos en el indicador)

    # ------------------------------------------------------------------ indicadores
    def _bloque(self, clave, codigo):
        if clave not in self.hechos:
            self.hechos.add(clave)
            self.bloques.append(codigo)

    def avisar(self, texto):
        if texto not in self.avisos:
            self.avisos.append(texto)

    def _ta(self, codigo):
        """Una función ta.* en su propia variable global. Pine v6 no evalúa el lado derecho de 'and' y 'or' si no hace
        falta; ahí dentro, ta.* se saltaría velas y daría otro valor."""
        v = "ta" + hashlib.sha1(codigo.encode()).hexdigest()[:5]
        self._bloque(v, f"float {v} = {codigo}")
        return v

    def atr14(self):
        self.usa_atr = True
        self._bloque("atr_n14", (
            "// ATR(14) de Wilder, igual que el motor\n"
            "float atrTr = math.max(high - low, math.max(math.abs(high - nz(close[1], close)), math.abs(low - nz(close[1], close))))\n"
            "float atr_n14 = fEma(atrTr, 27)"))
        return "atr_n14"

    def sesion(self, or_min=15):
        sfx = f"_{int(or_min)}"
        self._bloque("ses" + sfx, f"""// Niveles del día: apertura 9:30, sesión regular previa, rango de apertura ({int(or_min)} min) y nocturno
var float sHoyH{sfx} = na
var float sHoyL{sfx} = na
var float sHoyC{sfx} = na
var float sAntH{sfx} = na
var float sAntL{sfx} = na
var float sAntC{sfx} = na
var float sAp{sfx} = na
var float sOh{sfx} = na
var float sOl{sfx} = na
var float sNh{sfx} = na
var float sNl{sfx} = na
var bool sOrOk{sfx} = false
if nuevoDia
    if not na(sHoyH{sfx})
        sAntH{sfx} := sHoyH{sfx}
        sAntL{sfx} := sHoyL{sfx}
        sAntC{sfx} := sHoyC{sfx}
    sHoyH{sfx} := na
    sHoyL{sfx} := na
    sHoyC{sfx} := na
    sAp{sfx} := na
    sOh{sfx} := na
    sOl{sfx} := na
    sNh{sfx} := na
    sNl{sfx} := na
    sOrOk{sfx} := false
if mIni >= 570 and mIni < 960
    if na(sAp{sfx})
        sAp{sfx} := open
    sHoyH{sfx} := na(sHoyH{sfx}) ? high : math.max(sHoyH{sfx}, high)
    sHoyL{sfx} := na(sHoyL{sfx}) ? low : math.min(sHoyL{sfx}, low)
    sHoyC{sfx} := close
    if mIni < 570 + {int(or_min)}
        sOh{sfx} := na(sOh{sfx}) ? high : math.max(sOh{sfx}, high)
        sOl{sfx} := na(sOl{sfx}) ? low : math.min(sOl{sfx}, low)
        if mIni + TF >= 570 + {int(or_min)}
            sOrOk{sfx} := true
else if mIni >= 1080 or mIni < 570
    sNh{sfx} := na(sNh{sfx}) ? high : math.max(sNh{sfx}, high)
    sNl{sfx} := na(sNl{sfx}) ? low : math.min(sNl{sfx}, low)
float rth_open{sfx} = sAp{sfx}
float pdh{sfx} = sAntH{sfx}
float pdl{sfx} = sAntL{sfx}
float pdc{sfx} = sAntC{sfx}
float or_high{sfx} = sOrOk{sfx} ? sOh{sfx} : na
float or_low{sfx} = sOrOk{sfx} ? sOl{sfx} : na
float onh{sfx} = mIni >= 570 ? sNh{sfx} : na
float onl{sfx} = mIni >= 570 ? sNl{sfx} : na""")
        return sfx

    def ruido(self, k, look):
        self.sesion(15)
        n = _clave({"i": "nz", "k": k, "look": look})
        slots = 390 // TF_MIN[self.tf] + 1
        self._bloque(n, f"""// Zona de ruido (Zarattini, Aziz y Barbon): k={k}, {look} días
var matrix<float> {n}Hist = matrix.new<float>({int(look)}, {slots}, na)
var array<float> {n}Hoy = array.new<float>({slots}, na)
var int {n}Pos = 0
var int {n}Lleno = 0
if nuevoDia and bar_index > 0
    bool {n}Algo = false
    for j = 0 to {slots - 1}
        if not na(array.get({n}Hoy, j))
            {n}Algo := true
    if {n}Algo
        int {n}Fila = {n}Pos % {int(look)}
        for j = 0 to {slots - 1}
            matrix.set({n}Hist, {n}Fila, j, array.get({n}Hoy, j))
        {n}Pos += 1
        {n}Lleno := math.min({n}Lleno + 1, {int(look)})
    array.fill({n}Hoy, na)
float {n}Up = na
float {n}Dn = na
if mIni >= 570 and mIni < 960 and not na(rth_open_15)
    int {n}S = int((mIni - 570) / TF)
    array.set({n}Hoy, {n}S, math.abs(close / rth_open_15 - 1.0))
    if {n}Lleno >= {int(look)} and not na(pdc_15)
        float {n}Tot = 0.0
        int {n}Cnt = 0
        for j = 0 to {int(look) - 1}
            float {n}V = matrix.get({n}Hist, j, {n}S)
            if not na({n}V)
                {n}Tot += {n}V
                {n}Cnt += 1
        if {n}Cnt > {int(look) // 2}
            float {n}Sg = {n}Tot / {n}Cnt
            {n}Up := math.max(rth_open_15, pdc_15) * (1 + {_num(k)} * {n}Sg)
            {n}Dn := math.min(rth_open_15, pdc_15) * (1 - {_num(k)} * {n}Sg)""")
        return n

    def dia_rango(self, look):
        n = f"dr_look{int(look)}"
        self._bloque(n, f"""// Máximo y mínimo del día (desde las 18:00) y rango típico: mediana de los últimos {int(look)} días
var array<float> {n}Hist = array.new<float>()
var float {n}Hh = na
var float {n}Ll = na
var float {n}Tip = na
if nuevoDia and bar_index > 0
    if not na({n}Hh)
        array.push({n}Hist, {n}Hh - {n}Ll)
        if array.size({n}Hist) > {int(look)}
            array.shift({n}Hist)
        if array.size({n}Hist) >= {int(look) // 2}
            {n}Tip := array.median({n}Hist)
    {n}Hh := na
    {n}Ll := na
{n}Hh := na({n}Hh) ? high : math.max({n}Hh, high)
{n}Ll := na({n}Ll) ? low : math.min({n}Ll, low)""")
        return n

    def vwap(self, solo_rth):
        n = "vwap_rth" if solo_rth else "vwap_eth"
        filtro = "mIni >= 570 and mIni < 960" if solo_rth else "true"
        self._bloque(n, f"""// VWAP {'de la sesión regular (9:30 a 16:00)' if solo_rth else 'desde las 18:00'}
var float {n}Pv = 0.0
var float {n}V = 0.0
if nuevoDia
    {n}Pv := 0.0
    {n}V := 0.0
float {n} = na
if {filtro}
    float {n}W = volume > 0 ? volume : 1.0
    {n}Pv += hlc3 * {n}W
    {n}V += {n}W
    {n} := {n}Pv / {n}V""")
        return n

    def expr(self, e):
        if "v" in e:
            return _num(e["v"])
        i = e["i"]
        p = {k: v for k, v in e.items() if k != "i"}
        if i in ("p_max", "p_min", "rev_up", "rev_dn"):
            return blq.prob(self, i, p) + ("Min" if i == "p_min" else "Max")
        if i in ("close", "open", "high", "low"):
            return i
        if i in ("sma", "ema"):
            src = p.get("src", "close"); n = int(p["n"])
            if i == "sma":
                return self._ta(f"ta.sma({src}, {n})")
            v = _clave(e)
            self._bloque(v, f"float {v} = fEma({src}, {n})")
            return v
        if i == "rsi":
            return self._ta(f"ta.rsi(close, {int(p['n'])})")
        if i == "atr":
            n = int(p["n"])
            if n == 14:
                return self.atr14()
            v = _clave(e)
            self._bloque(v, f"float {v} = fEma(math.max(high - low, math.max(math.abs(high - nz(close[1], close)), "
                            f"math.abs(low - nz(close[1], close)))), {2 * n - 1})")
            return v
        if i in ("bb_up", "bb_dn"):
            n = int(p["n"]); k = _num(p["k"]); sg = "+" if i == "bb_up" else "-"
            return self._ta(f"ta.sma(close, {n}) {sg} {k} * ta.stdev(close, {n}, true)")
        if i == "donch_hi":
            return self._ta(f"ta.highest(high, {int(p['n'])})[1]")
        if i == "donch_lo":
            return self._ta(f"ta.lowest(low, {int(p['n'])})[1]")
        if i == "roc":
            n = int(p["n"])
            return f"((close / close[{n}] - 1) * 100)"
        if i == "stoch":
            n = int(p["n"])
            hh = self._ta(f"ta.highest(high, {n})"); ll = self._ta(f"ta.lowest(low, {n})")
            return f"({hh} - {ll} > 0 ? 100 * (close - {ll}) / ({hh} - {ll}) : na)"
        if i == "vwap":
            return self.vwap(True)
        if i == "vwap_eth":
            return self.vwap(False)
        if i in ("rth_open", "pdh", "pdl", "pdc", "onh", "onl"):
            return i + self.sesion(15)
        if i in ("or_high", "or_low"):
            return i + self.sesion(p.get("min", 15))
        if i in ("noise_up", "noise_dn"):
            n = self.ruido(float(p.get("k", 1.0)), int(p.get("look", 14)))
            return n + ("Up" if i == "noise_up" else "Dn")
        if i in ("dia_h", "dia_l", "rango_tip"):
            n = self.dia_rango(int(p.get("look", 20)))
            return n + {"dia_h": "Hh", "dia_l": "Ll", "rango_tip": "Tip"}[i]
        if i == "rango_pct":
            n = self.dia_rango(int(p.get("look", 20)))
            return f"(100 * ({n}Hh - {n}Ll) / {n}Tip)"
        if i in ("ext_up", "ext_dn"):
            n = self.dia_rango(int(p.get("look", 20)))
            return f"({n}Ll + {n}Tip)" if i == "ext_up" else f"({n}Hh - {n}Tip)"
        if i in ("pwh", "pwl"):
            self._bloque("pw", """// Máximo y mínimo de la semana anterior (semana ISO de la fecha de sesión)
int pwSemana = int(math.floor((math.floor(time_tradingday / 86400000) + 3) / 7))
var int pwActual = -1
var float pwHh = na
var float pwLl = na
var float pwAntH = na
var float pwAntL = na
if pwSemana != pwActual
    if pwActual != -1
        pwAntH := pwHh
        pwAntL := pwLl
    pwActual := pwSemana
    pwHh := na
    pwLl := na
pwHh := na(pwHh) ? high : math.max(pwHh, high)
pwLl := na(pwLl) ? low : math.min(pwLl, low)""")
            return "pwAntH" if i == "pwh" else "pwAntL"
        if i == "body":
            return f"((close - open) / {self.atr14()})"
        if i == "range_atr":
            return f"((high - low) / {self.atr14()})"
        if i == "dual":
            return blq.dual(self, p) + "Sig"
        if i == "aper":
            return blq.aper(self, p) + "Sig"
        if i == "vgr":
            return blq.vgr(self, p) + "Sig"
        if i in ("previa", "previa_h", "previa_l"):
            return blq.previa(self, p) + {"previa": "Sig", "previa_h": "Hi", "previa_l": "Lo"}[i]
        if i in ("emv", "emv_st"):
            return blq.emv(self, p) + ("Sig" if i == "emv" else "St")
        if i in ("cisd", "cisd_st"):
            return blq.cisd(self, p) + ("Sig" if i == "cisd" else "St")
        if i == "cisd_tg":
            k = float(p.pop("k", 1.0)); n = blq.cisd(self, p)
            return f"({n}Og + {_num(k)} * ({n}Og - {n}St))"
        if i in ("orv", "orv_st", "orv_tg"):
            return blq.orv(self, p) + {"orv": "Sig", "orv_st": "St", "orv_tg": "Tg"}[i]
        if i in ("vww", "vww_st", "vww_tg"):
            return blq.vww(self, p) + {"vww": "Sig", "vww_st": "St", "vww_tg": "Tg"}[i]
        if i in ("vw_med", "vw_sd"):
            return blq.vwap_sd(self, bool(p.get("ancla", 0))) + ("Med" if i == "vw_med" else "Sd")
        if i in ("vwb_up", "vwb_dn"):
            n = blq.vwap_sd(self, bool(p.get("ancla", 0)))
            return f"({n}Med {'+' if i == 'vwb_up' else '-'} {_num(p.get('k', 1.0))} * {n}Sd)"
        if i == "delta":
            return blq.delta(self)
        if i == "vrel":
            return blq.vrel(self, p.get("n", 20))
        self.faltantes.append(f"indicador sin traducción: {i}")
        return "na"

    def regimen(self, q):
        """DIX, GEX y volatilidad no existen en TradingView: el script lleva escritas las sesiones en que se cumple la
        condición, calculadas por el minero, y una casilla para añadir las siguientes sin volver a copiarlo."""
        si, hasta = sesiones_regimen(q)
        v = "reg" + hashlib.sha1(json.dumps(q, sort_keys=True).encode()).hexdigest()[:4]
        nom = NOMBRES_REG.get(q.get("var"), q.get("var"))
        self.reg_hasta = hasta
        self.avisar(f"El {nom} no existe en TradingView. El script trae anotadas las sesiones a favor hasta el {_fecha(hasta)}. Después de esa "
                    "fecha no da señales hasta que copies el script de nuevo o añadas la sesión en sus ajustes; el panel dice cada noche si toca.")
        self._bloque(v, f'''// {nom}: sesiones en que se cumple la condición (AAAAMMDD), calculadas por el minero hasta {hasta}
const string {v}Dias = "{",".join(map(str, si[-400:]))}"
const int {v}Hasta = {hasta}
string {v}Mas = input.string("", "Sesiones a favor añadidas (AAAAMMDD, con comas)", group = "{nom}")
string {v}Hoy = str.tostring(diaNum, "#")
bool {v} = str.contains({v}Dias, {v}Hoy) or str.contains({v}Mas, {v}Hoy)
var table {v}Tb = table.new(position.bottom_center, 1, 1)
if barstate.islast and diaNum > {v}Hasta and not {v}
    table.cell({v}Tb, 0, 0, "Falta el {nom} de esta sesión: hoy no habrá señales. Copia el script de nuevo o añade la fecha en los ajustes.", text_color = color.white, bgcolor = color.new(color.orange, 20), text_size = size.small)''')
        return v

    # ------------------------------------------------------------------ condiciones
    def cond(self, c):
        if "y" in c:
            return "(" + " and ".join(self.cond(x) for x in c["y"]) + ")"
        if "o" in c:
            return "(" + " or ".join(self.cond(x) for x in c["o"]) + ")"
        if "no" in c:
            return f"(not {self.cond(c['no'])})"
        if "hora" in c:
            a, z = hm(c["hora"][0]), hm(c["hora"][1])
            return f"(mIni >= {a} and mIni < {z})"
        if "dia" in c:
            return "(" + " or ".join(f"diaSem == {int(d)}" for d in c["dia"]) + ")"
        if "reg" in c:
            return self.regimen(c["reg"])
        for op in ("gt", "lt", "xa", "xb"):
            if op in c:
                A = self.expr(c[op][0]); B = self.expr(c[op][1])
                self._nivel(c[op][0], A); self._nivel(c[op][1], B)
                k = float(c.get("atr", 0.0))
                off = f" {'+' if op in ('gt', 'xa') else '-'} nz({_num(k)} * {self.atr14()})" if k else ""
                sig = ">" if op in ("gt", "xa") else "<"
                base = f"({A}) {sig} ({B}){off}"
                hay = " and ".join(f"not na({x})" for x, e in ((A, c[op][0]), (B, c[op][1])) if "v" not in e) or "true"
                if op in ("gt", "lt"):
                    return f"({hay} and {base})"
                self.n_aux += 1
                v = f"cruce{self.n_aux}"
                self.conds.append(f"bool {v}Raw = {base}\nbool {v} = {v}Raw and not {v}Raw[1] and {hay}")
                return v
        self.faltantes.append(f"condición sin traducción: {json.dumps(c)}")
        return "false"

    def _nivel(self, e, codigo):
        """Guarda un nivel de precio para dibujarlo (no los precios crudos ni osciladores)."""
        i = e.get("i") if isinstance(e, dict) else None
        if i not in NOMBRES_NIVEL or codigo == "na":
            return
        if any(c == codigo for _, c, _ in self.niveles):
            return
        p = {k: v for k, v in e.items() if k != "i"}
        nombre = NOMBRES_NIVEL[i]
        if i in ("sma", "ema"):
            nombre = f"{i.upper()} {int(p['n'])}"
        sesion = i not in ("sma", "ema", "bb_up", "bb_dn", "donch_hi", "donch_lo", "pwh", "pwl")
        self.niveles.append((nombre, codigo, sesion))

    def dist(self, d, sd_var=None):
        if d is None:
            return "na"
        if "atr" in d and "nivel" not in d:
            return f"{_num(d['atr'])} * {self.atr14()}"
        if "pct" in d:
            return f"{_num(d['pct'] / 100)} * close"
        if "pts" in d:
            return f"{_num(d['pts'])} * close / PRECIO_REF"
        if "r" in d:
            return f"{_num(d['r'])} * {sd_var}"
        if "nivel" in d:       # hasta un nivel; el corto usa su espejo. El margen aleja el stop y acerca el objetivo
            lv, lc = self.expr(d["nivel"]), self.expr(espejo(d["nivel"]))
            m = f"nz({_num(d['atr'])} * {self.atr14()})" if d.get("atr") else None
            x = f"{_num(d['x'])} * " if "x" in d else ""
            if sd_var is None:
                dl = f"refL - {lv}" + (f" + {m}" if m else ""); dc = f"{lc}" + (f" + {m}" if m else "") + " - refC"
            else:
                dl = f"{lv}" + (f" - {m}" if m else "") + " - refL"; dc = f"refC - {lc}" + (f" - {m}" if m else "")
            return f"senalLarga ? {x}({dl}) : senalCorta ? {x}({dc}) : na"
        self.faltantes.append(f"distancia sin traducción: {d}")
        return "na"

    def reglas(self, x):
        """Señales, distancias y niveles: el mismo texto en el script de estrategia y en el indicador."""
        lim = x["tipo"] == "limite"
        L = ["// ---------------------------------------------------------------- reglas", *self.conds,
             f"bool senalLarga = {x['larga']}", f"bool senalCorta = {x['corta']}",
             f"bool salidaLarga = {x['sal_l']}", f"bool salidaCorta = {x['sal_c']}",
             "if senalLarga and senalCorta", "    senalLarga := false", "    senalCorta := false",
             f"float nivelLarga = {x['lvl_l']}", f"float nivelCorta = {x['lvl_c']}",
             f"float refL = {'nivelLarga' if lim else 'close'}", f"float refC = {'nivelCorta' if lim else 'close'}",
             f"float sdSig = {x['sd']}", f"float tdSig = {x['td']}"]
        ob = self.s.get("objetivo") or {}
        if "nivel" in ob:
            L += ["// objetivo en un nivel: si ya quedó atrás o demasiado cerca, no hay operación",
                  f"if na(tdSig) or na(sdSig) or tdSig <= 0 or tdSig < {_num(ob.get('r_min', 0.0))} * sdSig",
                  "    senalLarga := false", "    senalCorta := false"]
        return L + [f"float taSig = {x['ta_']}", f"float tdistSig = {x['tdist']}", ""]

    def dia(self):
        """Sesión de cada vela: en futuros la da TradingView; en cripto y forex el minero corta a las 18:00 de Nueva York."""
        if self.clase == "indices":
            return ['int diaSes = time_tradingday', 'int diaNum = year(diaSes, "UTC") * 10000 + month(diaSes, "UTC") * 100 + dayofmonth(diaSes, "UTC")',
                    "bool nuevoDia = bar_index == 0 or diaSes != diaSes[1]"]
        return ["int hora18 = time + 21600000      // con 6 horas más, las 18:00 pasan a ser el comienzo del día siguiente",
                "int diaNum = year(hora18, NY) * 10000 + month(hora18, NY) * 100 + dayofmonth(hora18, NY)", "int diaSes = diaNum",
                "bool nuevoDia = bar_index == 0 or diaSes != diaSes[1]"]

    # ------------------------------------------------------------------ script completo
    def generar(self, titulo, id_estrategia):
        s = self.s
        sym = s.get("simbolo", "NQ")
        spec = SPECS[sym]
        if self.tf not in TF_MIN:
            self.faltantes.append(f"temporalidad {self.tf}: TradingView ancla las velas de 1 hora a las 18:00 y el minero a las 9:30")
        if self.perfil.get("stop_dia") or self.perfil.get("objetivo_dia"):
            self.faltantes.append("stop u objetivo diario del perfil")
        if self.tf not in TF_MIN:
            return None
        tf = TF_MIN[self.tf]
        lados = s.get("lados", "ambos")
        larga = self.cond(s["entrada_larga"]) if lados != "corto" else "false"
        corta = (self.cond(s["entrada_corta"]) if "entrada_corta" in s else self.cond(espejo(s["entrada_larga"]))) \
            if lados != "largo" else "false"
        if "salida_larga" in s:
            sal_l = self.cond(s["salida_larga"])
            sal_c = self.cond(s["salida_corta"]) if "salida_corta" in s else self.cond(espejo(s["salida_larga"]))
        else:
            sal_l = sal_c = "false"
        sd = self.dist(s.get("stop"))
        td = self.dist(s.get("objetivo"), "sdSig")
        tr = s.get("trailing")
        if tr and "act_r" in tr:
            ta_ = f"{_num(tr['act_r'])} * sdSig"; tdist = f"{_num(tr['dist_r'])} * sdSig"
        else:
            ta_ = f"{_num(tr['act_atr'])} * {self.atr14()}" if tr else "na"
            tdist = f"{_num(tr['dist_atr'])} * {self.atr14()}" if tr else "na"
        orden = s.get("orden", {"tipo": "mercado"})
        tipo = orden["tipo"]
        if tipo != "mercado":
            k = float(orden.get("atr", 0.0))
            nl = self.expr(orden["nivel"]); nc = self.expr(espejo(orden["nivel"]))
            a = self.atr14()
            if tipo == "stop":
                lvl_l = f"{nl} + {_num(k)} * {a}"; lvl_c = f"{nc} - {_num(k)} * {a}"
            else:
                lvl_l = f"{nl} - {_num(k)} * {a}"; lvl_c = f"{nc} + {_num(k)} * {a}"
        else:
            lvl_l = lvl_c = "na"
        ses = s.get("sesion", {})
        rel = lambda t: (hm(t) - 1080) % 1440
        r_ini, r_ult = rel(ses.get("inicio", "09:30")), rel(ses.get("ultima_entrada", "15:30"))
        # cierre obligatorio: el motor cierra al cierre del minuto 'cierre'. En velas, se usa el borde de vela más
        # cercano: el final de la vela que lo contiene o, si está más cerca, su apertura.
        cierre_min = hm(ses.get("cierre", "15:58"))
        ini_vela = 570 + ((cierre_min - 570) // tf) * tf
        off = cierre_min - ini_vela
        if off == tf - 1 or off > tf - 1 - off:
            cierre_en_apertura = False
            rel_cierre = rel(f"{(ini_vela + tf - 1) // 60:02d}:{(ini_vela + tf - 1) % 60:02d}")
            dif_cierre = tf - 1 - off
        else:
            cierre_en_apertura = True
            rel_cierre = rel(f"{ini_vela // 60:02d}:{ini_vela % 60:02d}")
            dif_cierre = off + 1
        perfil = self.perfil
        comm = float(perfil.get("comision", spec["comm"])) * perfil.get("contratos", 1)
        slip = int(perfil.get("slip_ticks", 1))
        max_ops = int(s.get("max_ops_dia", 1))
        max_barras = int(s.get("max_barras", 0))
        validez = int(orden.get("validez", 1))
        ref = self.ref if self.ref else float("nan")
        tv = SIMBOLO_TV.get(sym, sym)
        tv_ind = f"{sym}1!" if self.clase == "indices" else tv
        g = gestion.de(s) or {}
        P = [(float(q["r"]), float(q["frac"])) for q in gestion.parciales(g)]
        micros = gestion.lote(s)["micros"] if g else 1
        partes = []; quedan = micros          # micros que cierra cada parcial
        for rr, fr in P:
            q = int(round(quedan * fr)); partes.append((rr, q)); quedan -= q
        if self.clase != "indices":           # costos del instrumento (strategy.constantes) y tick de TradingView
            slip = int(round(spec.get("slip_ticks", 1) * slip * spec["tick"] / TICK_TV[sym]))
            comm = spec["comm"] * float(perfil.get("comision", 1.5)) / 1.5
        texto_lados = {"largo": "solo compras", "corto": "solo ventas", "ambos": "compras y ventas (las ventas son el espejo)"}[lados]
        self.ctx = {k: v for k, v in locals().items() if k != "self"}

        if self.clase == "indices":
            donde = [f"// Gráfico: {sym}1! en velas de {tf} minutos, CON horario extendido (ETH) activado. {sym}1! reproduce mejor el",
                     f"// VWAP del minero (mismo volumen); {tv} da el resultado en dinero de 1 micro. Las señales son las mismas.",
                     "// El ATR y los niveles nocturnos usan las 24 horas. Las horas se calculan en hora de Nueva York."]
            tam = f"{micros} contrato{'s' if micros > 1 else ''} micro, comisión {comm:.2f} USD ida y vuelta cada uno"
            cta = [f"     default_qty_type = strategy.fixed, default_qty_value = {micros},",
                   f"     commission_type = strategy.commission.cash_per_contract, commission_value = {_num(comm / 2)},"]
        else:
            donde = [f"// Gráfico: {tv} en velas de {tf} minutos. Las horas se calculan en hora de Nueva York y el día empieza a las 18:00."]
            tam = f"Posición de 10.000 USD, comisión {comm:.2f} USD ida y vuelta"
            cta = ["     currency = currency.USD, default_qty_type = strategy.cash, default_qty_value = 10000,",
                   f"     commission_type = strategy.commission.percent, commission_value = {_num(comm / 200)},"]
        cab = [
            "//@version=6",
            "// " + "=" * 92,
            f"// {titulo}",
            f"// Generado por el minero de estrategias a partir de la estrategia '{id_estrategia}'. No editar a mano:",
            "// el minero lo vuelve a generar si la estrategia cambia.",
            "//", *donde,
            f"// Lados: {texto_lados}. {tam}, {slip} tick{'s' if slip != 1 else ''} de deslizamiento.",
            "// Para que stop y objetivo se revisen como en el minero (minuto a minuto), activa 'Bar Magnifier'",
            "// en Propiedades si tu plan lo permite.",
            "// Que exista este script no significa que la estrategia esté lista para dinero real: mira su etapa en el panel.",
            "// " + "=" * 92,
        ]
        cuerpo = [
            f'strategy("{titulo}", overlay = true, pyramiding = 0, initial_capital = 25000,', *cta,
            f"     slippage = {slip}, backtest_fill_limits_assumption = 1, process_orders_on_close = false,",
            "     max_bars_back = 5000)",
            "",
            f"const int TF = {tf}",
            f"const float PRECIO_REF = {_num(ref)}   // precio de {sym} cuando se generó: escala las distancias en puntos",
            f"const int REL_INI = {r_ini}",
            f"const int REL_ULT = {r_ult}",
            f"const int REL_CIERRE = {rel_cierre}",
            f"const int MAX_OPS = {max_ops}",
            f"const int MAX_BARRAS = {max_barras}",
            f"const int VALIDEZ = {validez}",
            'string NY = "America/New_York"',
            "",
            "// Hora de Nueva York de la vela: inicio y minuto en que se conoce (último minuto de la vela)",
            "int mIni = hour(time, NY) * 60 + minute(time, NY)",
            "int mFin = (mIni + TF - 1) % 1440",
            "int relFin = (mFin - 1080 + 1440) % 1440",
            "int diaSem = (dayofweek(time, NY) + 5) % 7      // lunes = 0 ... domingo = 6, como el minero",
            *self.dia(),
            "",
            "// Avisos en el gráfico: no detienen el script, solo te dicen si algo no cuadra con el minero",
            "var bool hayEth = false",
            "if mIni < 570 or mIni >= 960",
            "    hayEth := true",
            "bool tfMal = timeframe.in_seconds() != TF * 60",
            "var table aviso = table.new(position.top_right, 1, 1)",
            "if barstate.islast and (tfMal or (not hayEth and bar_index > 50))",
            f'    string txtAviso = tfMal ? "Esta estrategia es de velas de {tf} min: cambia la temporalidad del gráfico." : "No veo velas fuera de 9:30-16:00 NY: activa el horario extendido (ETH), el minero usa las 24 horas."',
            "    table.cell(aviso, 0, 0, txtAviso, text_color = color.white, bgcolor = color.new(color.orange, 20), text_size = size.small)",
            "",
            "// Media exponencial sembrada con el primer valor, igual que el motor",
            "fEma(float x, int n) =>",
            "    var float s = na",
            "    float a = 2.0 / (n + 1)",
            "    s := na(x) ? s : na(s) ? x : a * x + (1 - a) * s",
            "    s",
            "",
        ]
        # el ATR se calcula siempre (stops y trailing pueden usarlo)
        self.atr14()
        def salidas(lado, idn):
            """strategy.exit de cada parte: los parciales en su objetivo y el resto en el objetivo final."""
            com = 'comment_loss = "stop", comment_profit = "{}", comment_trailing = "trailing"'
            com += ", trail_points = trPtsTk, trail_offset = trOffTk"
            parte = lambda q: f"qty = {q}" if self.clase == "indices" else f"qty_percent = {_num(100 * q / micros)}"
            if not partes:
                return [f'        strategy.exit("X{idn}", "{idn}", loss = lossTk, profit = profitTk, {com.format("objetivo")})']
            out = []
            for z, (rr, q) in enumerate(partes):
                pr = f"{_num(rr)} * lossTk"
                pr = f"na(profitTk) ? {pr} : math.min({pr}, profitTk)"
                out.append(f'        strategy.exit("X{idn}{z + 1}", "{idn}", {parte(q)}, loss = lossTk, profit = {pr}, {com.format("parcial")})')
            return out + [f'        strategy.exit("X{idn}", "{idn}", {parte(quedan)}, loss = lossTk, profit = profitTk, {com.format("objetivo")})']

        self.ctx.update(partes=partes, micros=micros, tv_ind=tv_ind, validez=validez)
        cuenta = (["// un cierre parcial cuenta como operación cerrada en TradingView: aquí se cuentan las entradas",
                   "var int totalOps = 0", "var int ultEnt = -1", "if strategy.opentrades > 0",
                   "    if strategy.opentrades.entry_bar_index(0) != ultEnt", "        ultEnt := strategy.opentrades.entry_bar_index(0)",
                   "        totalOps += 1"] if partes else ["int totalOps = strategy.closedtrades + strategy.opentrades"])
        reglas = [
            *self.reglas(self.ctx),
            "// ---------------------------------------------------------------- ejecución",
            "int pos = strategy.position_size > 0 ? 1 : strategy.position_size < 0 ? -1 : 0",
            *cuenta,
            "var int baseDia = 0",
            "if nuevoDia",
            "    baseDia := totalOps",
            "int opsHoy = totalOps - baseDia",
            "var int barraOrden = -1",
            "var float ordSd = na      // distancia del stop de la última orden",
            "",
            (f"// cierre obligatorio de la sesión: a mercado en la apertura de la vela de las {ini_vela // 60:02d}:{ini_vela % 60:02d}"
             if cierre_en_apertura else
             "// cierre obligatorio de la sesión: al cierre de la vela que contiene la hora de cierre"),
            ("bool horaCierre = relFin >= REL_CIERRE - 1" if cierre_en_apertura else "bool horaCierre = relFin >= REL_CIERRE"),
            "if horaCierre",
            "    strategy.cancel(\"L\")",
            "    strategy.cancel(\"C\")",
            "    if pos != 0",
            ("        strategy.close_all(comment = \"cierre\")" if cierre_en_apertura else
             "        strategy.close_all(comment = \"cierre\", immediately = true)"),
            "else",
            "    // nuevas entradas: dentro del horario, con stop válido y sin pasar el máximo de operaciones del día",
            "    bool ventana = relFin >= REL_INI and relFin <= REL_ULT and opsHoy < MAX_OPS and sdSig > 0",
            f"    bool nivelOk = {'not na(senalLarga ? nivelLarga : nivelCorta)' if tipo != 'mercado' else 'true'}",
            "    bool entraL = ventana and nivelOk and senalLarga and pos <= 0",
            "    bool entraC = ventana and nivelOk and senalCorta and pos >= 0",
            "    // salidas por regla y por tiempo: a mercado en la apertura de la vela siguiente",
            f"    // (si en la misma vela hay señal contraria{' a mercado' if tipo == 'mercado' else ''}, la entrada misma da vuelta la posición)",
            f"    if pos > 0 and {'not entraC and ' if tipo == 'mercado' else ''}(salidaLarga or (MAX_BARRAS > 0 and bar_index - strategy.opentrades.entry_bar_index(0) + 1 >= MAX_BARRAS))",
            "        strategy.close(\"L\", comment = \"salida\")",
            f"    if pos < 0 and {'not entraL and ' if tipo == 'mercado' else ''}(salidaCorta or (MAX_BARRAS > 0 and bar_index - strategy.opentrades.entry_bar_index(0) + 1 >= MAX_BARRAS))",
            "        strategy.close(\"C\", comment = \"salida\")",
            "    // órdenes de entrada pendientes que vencieron",
            f"    if {'true' if tipo != 'mercado' else 'false'} and barraOrden >= 0 and bar_index - barraOrden >= VALIDEZ",
            "        strategy.cancel(\"L\")",
            "        strategy.cancel(\"C\")",
            "        barraOrden := -1",
            "    float lossTk = sdSig / syminfo.mintick",
            "    float profitTk = na(tdSig) ? na : tdSig / syminfo.mintick",
            "    float trPtsTk = na(taSig) ? na : taSig / syminfo.mintick",
            "    float trOffTk = na(tdistSig) ? na : tdistSig / syminfo.mintick",
            *(["    // con órdenes pendientes, una señal contraria cierra lo abierto a mercado y deja la orden nueva", "    if entraL",
               "        strategy.cancel(\"C\")", "        if pos < 0", "            strategy.close(\"C\", comment = \"giro\")", "    if entraC",
               "        strategy.cancel(\"L\")", "        if pos > 0", "            strategy.close(\"L\", comment = \"giro\")"] if tipo != "mercado" else []),
            "    if entraL or entraC",
            "        ordSd := sdSig",
            "    if entraL",
            f"        strategy.entry(\"L\", strategy.long{', stop = nivelLarga' if tipo == 'stop' else ''}{', limit = nivelLarga' if tipo == 'limite' else ''}, comment = \"compra\")",
            *salidas(1, "L"),
            "        barraOrden := bar_index",
            "    if entraC",
            f"        strategy.entry(\"C\", strategy.short{', stop = nivelCorta' if tipo == 'stop' else ''}{', limit = nivelCorta' if tipo == 'limite' else ''}, comment = \"venta\")",
            *salidas(-1, "C"),
            "        barraOrden := bar_index",
            "",
            "// ---------------------------------------------------------------- alertas",
            "// Crea una alerta con 'Cualquier llamada a alert()' o con los eventos de la estrategia.",
            "if pos[1] == 0 and pos > 0",
            f'    alert("{titulo}: COMPRA en " + str.tostring(strategy.position_avg_price) + " | stop " + str.tostring(strategy.position_avg_price - ordSd), alert.freq_once_per_bar_close)',
            "if pos[1] == 0 and pos < 0",
            f'    alert("{titulo}: VENTA en " + str.tostring(strategy.position_avg_price) + " | stop " + str.tostring(strategy.position_avg_price + ordSd), alert.freq_once_per_bar_close)',
            "if pos[1] != 0 and pos == 0",
            f'    alert("{titulo}: posición cerrada", alert.freq_once_per_bar_close)',
            "",
            "plot(strategy.position_size != 0 ? strategy.position_avg_price : na, \"Entrada\", color.new(color.gray, 0), style = plot.style_linebr)",
        ]
        avisos = list(self.avisos)
        if partes:
            avisos.append((f"Necesita {micros} micros: " if self.clase == "indices" else f"Divide la posición en {micros} partes: ") + "; ".join(f"cierra {q} al ganar {str(rr).replace('.', ',')} veces lo arriesgado" for rr, q in partes) + ".")
        if self.clase == "forex" and any("vwap" in b or b.startswith("vs") for b in self.hechos):
            avisos.append("En forex no hay volumen real: el VWAP de TradingView usa el número de ticks y puede variar un poco.")
        if dif_cierre:
            cuando = "antes" if cierre_en_apertura else "después"
            avisos.append(f"El cierre obligatorio de las {ses.get('cierre', '15:58')} cae dentro de una vela de {tf} min: "
                          f"TradingView cierra {dif_cierre} min {cuando}, en el borde de vela más cercano.")
        if tr:
            avisos.append("El trailing de TradingView se mueve dentro de la vela; el motor lo hace minuto a minuto.")
        codigo = "\n".join(cab + [""] + cuerpo + ["// ---------------------------------------------------------------- indicadores"]
                           + [b + "\n" for b in self.bloques] + reglas) + "\n"
        return codigo, avisos


PALETA_NIVELES = ["#7c8cff", "#46d4ff", "#c38bff", "#f5b14c", "#8fe3b0", "#ff8fa3"]


def _abrir(precio, sangria):
    """Líneas de Pine que abren la operación al precio dado y dibujan entrada, stop y objetivo."""
    L = ["pos := pEnt", f"ent := {precio}", "entBar := bar_index", "opsHoy += 1", "qAb := MICROS", "nPar := 0", "riesgo := pSd",
         "stp := ent - pos * pSd", "tgt := na(pTd) ? na : ent + pos * pTd", "act := pTa", "dst := pTdist", "best := ent",
         "color cLado = pos > 0 ? cLargo : cCorto",
         "lnEnt := line.new(bar_index, ent, bar_index, ent, color = cEnt, width = 1)",
         "lnStp := line.new(bar_index, stp, bar_index, stp, color = cStop, width = 1, style = line.style_dashed)",
         "lnTgt := na(tgt) ? na : line.new(bar_index, tgt, bar_index, tgt, color = cObj, width = 1, style = line.style_dashed)",
         'lbEnt := label.new(bar_index, ent, (pos > 0 ? "Compra " : "Venta ") + str.tostring(ent, format.mintick), style = label.style_label_right, color = color.new(cLado, 15), textcolor = color.white, size = size.small)',
         'lbStp := label.new(bar_index, stp, "Stop " + str.tostring(stp, format.mintick), style = label.style_label_right, color = color.new(cStop, 35), textcolor = color.white, size = size.tiny)',
         'lbTgt := na(tgt) ? na : label.new(bar_index, tgt, "Objetivo " + str.tostring(tgt, format.mintick), style = label.style_label_right, color = color.new(cObj, 35), textcolor = color.white, size = size.tiny)',
         "evEntrada := true", "regEnt := pos"]
    return [" " * sangria + l for l in L]


def _giro(s):
    L = ["if pos != 0 and pos == -pEnt",
         '    [p2, u2] = cerrarOp(pos, ent, open - pos * DESLIZ, "giro", qAb, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
         "    ptsHoy += p2", "    usdHoy += u2", "    cerradasHoy += 1", "    regSal += 1", "    ultRes := u2", "    evSalida := true",
         '    txtSalida := "cierre por señal contraria en " + str.tostring(open - pos * DESLIZ, format.mintick)', "    pos := 0"]
    return [" " * s + l for l in L]


def _entrada_mercado():
    return ["// 2) entrada pendiente (y giro si es contraria)", "if pEnt != 0", *_giro(4), "    if pos == 0",
            *_abrir("open + pos * DESLIZ", 8), "    pEnt := 0"]


def _entrada_orden(tipo):
    return ["// 2) orden pendiente: vence, o cierra antes una posición contraria",
            "if pEnt != 0 and (bar_index - pBar > VALIDEZ or relFin >= REL_CIERRE and relFin < 1320)", "    pEnt := 0",
            "if pEnt != 0", *_giro(4),
            "if not na(lnOrd)", "    if pEnt != 0", "        line.set_x2(lnOrd, bar_index)", "        label.set_xy(lbOrd, bar_index + 1, pNiv)",
            "    else", "        label.delete(lbOrd)"]


def _recorrido(pend, tipo, partes, ind=True):
    """Stop, objetivo, parciales, trailing (y órdenes pendientes) dentro de la vela."""
    cierra = lambda n, px, razon, q="qAb", s=12: [" " * s + l for l in (
        f'[p{n}, u{n}] = cerrarOp(pos, ent, {px}, "{razon}", {q}, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        f"ptsHoy += p{n}", f"usdHoy += u{n}", "cerradasHoy += 1", "regSal += 1", f"ultRes := u{n}")]
    que = lambda q: f"{q} micro{'s' if q > 1 else ''}" if ind else "una parte"
    L = ["// 3) lo que pasa dentro de la vela", f"if pos != 0{' or pEnt != 0' if pend else ''}",
         "    bool altoPrimero = math.abs(high - open) < math.abs(open - low)",
         "    array<float> camino = altoPrimero ? array.from(open, high, low, close) : array.from(open, low, high, close)",
         "    bool hecho = false", "    bool enAp = true      // primer punto del recorrido: la apertura", "    for px in camino"]
    if pend:
        toca = "pEnt * (px - pNiv) >= 0" if tipo == "stop" else "pEnt * (pNiv - px) >= syminfo.mintick"
        precio = "(enAp ? open : pNiv) + pos * DESLIZ" if tipo == "stop" else "(enAp ? open : pNiv)"
        L += [f"        if pos == 0 and pEnt != 0 and {toca}", *_abrir(precio, 12), "            pEnt := 0",
              "            label.delete(lbOrd)", "            line.delete(lnOrd)"]
    L += ["        if pos != 0 and pos * (px - stp) <= 0", "            float fx = (enAp ? px : stp) - pos * DESLIZ",
          *cierra(3, "fx", "stop"), "            evStop := true", '            txtSalida := "stop en " + str.tostring(fx, format.mintick)',
          "            pos := 0", "            hecho := true", "            break"]
    for z, (rr, q) in enumerate(partes):
        L += [f"        if pos != 0 and nPar == {z} and pos * (px - ent) >= {_num(rr)} * riesgo",
              f"            float fp{z} = enAp ? px : ent + pos * {_num(rr)} * riesgo",
              f"            ptsHoy += pos * (fp{z} - ent) * {q} / MICROS", f"            usdHoy += {q} * (pos * (fp{z} - ent) * USD_PUNTO - COMISION)" if ind else
              f"            usdHoy += {q} / float(MICROS) * (pos * (fp{z} - ent) / ent * NOCIONAL - COMISION)",
              f"            qAb -= {q}", "            nPar += 1", "            evParcial := true",
              f'            txtSalida := "parcial, cierra {que(q)} en " + str.tostring(fp{z}, format.mintick)',
              f'            label.new(bar_index, fp{z}, "Parcial: cierra {que(q)}", style = label.style_label_left, color = color.new(cObj, 35), textcolor = color.white, size = size.tiny)']
    L += ["        if pos != 0 and not na(tgt) and pos * (px - tgt) >= 0", "            float fo = enAp ? px : tgt", *cierra(4, "fo", "objetivo"),
          "            evSalida := true", '            txtSalida := "objetivo en " + str.tostring(fo, format.mintick)', "            pos := 0",
          "            hecho := true", "            break",
          "        if pos != 0", "            if pos * (px - best) > 0", "                best := px",
          "            if not na(act) and pos * (best - ent) >= act", "                float ns = best - pos * dst",
          "                if pos * (ns - stp) > 0", "                    stp := ns", "        enAp := false",
          "    if not hecho and pos != 0", "        line.set_x2(lnEnt, bar_index)", "        line.set_xy1(lnStp, line.get_x1(lnStp), stp)",
          "        line.set_xy2(lnStp, bar_index, stp)", "        if not na(lnTgt)", "            line.set_x2(lnTgt, bar_index)",
          "        label.set_xy(lbEnt, bar_index + 1, ent)", "        label.set_xy(lbStp, bar_index + 1, stp)",
          '        label.set_text(lbStp, "Stop " + str.tostring(stp, format.mintick))', "        if not na(lbTgt)",
          "            label.set_xy(lbTgt, bar_index + 1, tgt)"]
    return L


def _alerta_senal(var, lado, verbo, pend, tipo, validez):
    como = (f'{verbo.capitalize()} con orden {tipo} en " + str.tostring(pNiv, format.mintick) + ", válida {validez} vela{"s" if validez > 1 else ""}' if pend
            else f"{verbo.capitalize()} a mercado en la apertura de la próxima vela")
    return [f"if {var}", f'    alert(NOMBRE + ": señal {lado}. {como}. Stop " + str.tostring(sigStp, format.mintick) + (na(sigTgt) ? "" : ". Objetivo " + str.tostring(sigTgt, format.mintick)), alert.freq_once_per_bar_close)']


def generar_indicador(t, titulo, id_estrategia):
    """Indicador para operar en vivo con la MISMA lógica que el script de estrategia: los mismos bloques de
    indicadores y reglas (salen del mismo traductor) y un simulador de posición que copia las reglas de llenado
    del probador (entrada en la apertura de la vela siguiente; stop, objetivo y trailing dentro de la vela).
    Las señales se confirman al cierre de la vela: no repinta."""
    x = t.ctx
    sym, tf, ses = x["sym"], x["tf"], x["ses"]
    ind = t.clase == "indices"
    micro = SPECS[sym]["micro"] if ind else "posición de $10.000"
    tipo, partes, micros = x["tipo"], x["partes"], x["micros"]
    pend = tipo != "mercado"
    sale_regla = x["sal_l"] != "false"
    tiene_obj = x["td"] != "na"
    tiene_tr = x["ta_"] != "na"
    cierre_ap = x["cierre_en_apertura"]
    r_cierre = x["rel_cierre"]
    ini_txt = ses.get("inicio", "09:30"); ult_txt = ses.get("ultima_entrada", "15:30"); cie_txt = ses.get("cierre", "15:58")
    cab = [
        "//@version=6",
        "// " + "=" * 92,
        f"// {titulo} · indicador para operar",
        f"// Generado por el minero a partir de la estrategia '{id_estrategia}'. Usa exactamente las mismas reglas que",
        "// el script de estrategia (probador); este dibuja las señales, la operación abierta y el estado de hoy.",
        "//",
        (f"// Gráfico: {sym}1! o {micro}1! en velas de {tf} minutos, con horario extendido (ETH) activado." if ind else
         f"// Gráfico: {x['tv_ind']} en velas de {tf} minutos."),
        ("// Las señales se confirman al CIERRE de la vela y la entrada es en la apertura de la siguiente: no repinta." if not pend else
         f"// La señal se confirma al CIERRE de la vela y deja una orden {tipo} en el nivel dibujado durante {x['validez']} vela(s): no repinta."),
        f"// Ventana de entradas {ini_txt}-{ult_txt} y cierre obligatorio {cie_txt}, hora de Nueva York.",
        "// Alertas: crea una alerta con 'Cualquier llamada a alert()' para recibir señal, entrada, stop y salida.",
        "// Que exista este indicador no significa que la estrategia esté lista para dinero real: mira su etapa en el panel.",
        "// " + "=" * 92,
    ]
    cuerpo = [
        f'indicator("{titulo} · señales", overlay = true, max_lines_count = 500, max_labels_count = 500, max_bars_back = 5000)',
        "",
        f"const int TF = {tf}",
        f"const float PRECIO_REF = {_num(x['ref'])}   // precio de {sym} cuando se generó: escala las distancias en puntos",
        f"const int REL_INI = {x['r_ini']}",
        f"const int REL_ULT = {x['r_ult']}",
        f"const int REL_CIERRE = {r_cierre}",
        f"const int MAX_OPS = {x['max_ops']}",
        f"const int MAX_BARRAS = {x['max_barras']}",
        f"const float COMISION = {_num(x['comm'])}   // USD ida y vuelta por micro",
        (f"const float USD_PUNTO = {_num(SPECS[sym]['pv'])}   // USD por punto de 1 {micro}" if ind else
         "const float NOCIONAL = 10000.0   // USD de la posición"),
        f"const int VALIDEZ = {x['validez']}",
        f"const int MICROS = {micros}",
        f"float DESLIZ = {x['slip']} * syminfo.mintick",
        'string NY = "America/New_York"',
        "",
        "// ---------------------------------------------------------------- apariencia",
        'color cLargo = input.color(#2ee6a6, "Compras", group = "Colores", inline = "lados")',
        'color cCorto = input.color(#ff5c7a, "Ventas", group = "Colores", inline = "lados")',
        'color cStop = input.color(#ff5c7a, "Stop", group = "Colores", inline = "ops")',
        'color cObj = input.color(#46d4ff, "Objetivo", group = "Colores", inline = "ops")',
        'color cEnt = input.color(#c9d1e4, "Entrada", group = "Colores", inline = "ops")',
        'color cVentana = input.color(color.new(#7c8cff, 94), "Ventana de entradas", group = "Colores")',
        'bool verNiveles = input.bool(true, "Niveles de la estrategia", group = "Mostrar")',
        'bool verVentana = input.bool(true, "Sombrear la ventana de entradas", group = "Mostrar")',
        'bool verTabla = input.bool(true, "Tabla de hoy", group = "Mostrar")',
        'bool verHistorial = input.bool(true, "Operaciones pasadas", group = "Mostrar")',
        "",
        "int mIni = hour(time, NY) * 60 + minute(time, NY)",
        "int mFin = (mIni + TF - 1) % 1440",
        "int relFin = (mFin - 1080 + 1440) % 1440",
        "int diaSem = (dayofweek(time, NY) + 5) % 7",
        *t.dia(),
        "bool enRth = mIni >= 570 and mIni < 960",
        "",
        "var bool hayEth = false",
        "if not enRth",
        "    hayEth := true",
        "bool tfMal = timeframe.in_seconds() != TF * 60",
        "var table aviso = table.new(position.bottom_right, 1, 1)",
        "if barstate.islast and (tfMal or (not hayEth and bar_index > 50))",
        f'    string txtAviso = tfMal ? "Este indicador es de velas de {tf} min: cambia la temporalidad del gráfico." : "No veo velas fuera de 9:30-16:00 NY: activa el horario extendido (ETH)."',
        "    table.cell(aviso, 0, 0, txtAviso, text_color = color.white, bgcolor = color.new(color.orange, 20), text_size = size.small)",
        "",
        "fEma(float v, int n) =>",
        "    var float s = na",
        "    float a = 2.0 / (n + 1)",
        "    s := na(v) ? s : na(s) ? v : a * v + (1 - a) * s",
        "    s",
        "",
    ]
    reglas = t.reglas(x)
    # niveles: hasta 6, solo en la sesión regular si son niveles del día
    niv = t.niveles[:6]
    dib = ["// ---------------------------------------------------------------- niveles y ventana"]
    for k, (nombre, cod, de_sesion) in enumerate(niv):
        col = PALETA_NIVELES[k % len(PALETA_NIVELES)]
        vis = f"verNiveles{' and enRth' if de_sesion else ''}"
        dib.append(f'plot({vis} ? {cod} : na, "{nombre}", color.new({col}, 15), 1, plot.style_linebr)')
    dib += [
        "bool enVentana = relFin >= REL_INI and relFin <= REL_ULT",
        "bgcolor(verVentana and enVentana ? cVentana : na, title = \"Ventana de entradas\")",
        "",
    ]
    hora_cierre = "relFin >= REL_CIERRE - 1 and relFin < 1320" if cierre_ap else "relFin >= REL_CIERRE and relFin < 1320"
    sim = [
        "// ---------------------------------------------------------------- simulador de la operación",
        "// Copia las reglas de llenado del probador: entrada y salidas por regla en la apertura de la vela siguiente,",
        "// stop/objetivo/trailing dentro de la vela (apertura, extremo más cercano, extremo lejano, cierre).",
        "var int pos = 0",
        "var float ent = na",
        "var float stp = na",
        "var float tgt = na",
        "var float act = na",
        "var float dst = na",
        "var float best = na",
        "var int entBar = na",
        "var int qAb = 0",
        "var float riesgo = na",
        "var int nPar = 0",
        "var float pNiv = na",
        "var int pBar = 0",
        "var line lnOrd = na",
        "var label lbOrd = na",
        "var int pEnt = 0",
        "var float pSd = na",
        "var float pTd = na",
        "var float pTa = na",
        "var float pTdist = na",
        "var bool pClose = false",
        "var int opsHoy = 0",
        "var int cerradasHoy = 0",
        "var float ptsHoy = 0.0",
        "var float usdHoy = 0.0",
        'var string estado = "Esperando señal"',
        "var float ultRes = na",
        "var line lnEnt = na",
        "var line lnStp = na",
        "var line lnTgt = na",
        "var label lbEnt = na",
        "var label lbStp = na",
        "var label lbTgt = na",
        "",
        "// cierre de una operación: dibuja el resultado y suma al día",
        "cerrarOp(int p, float e, float px, string razon, int q, line le, line ls, line lt, label a, label b, label c, bool ver) =>",
        "    float pts = p * (px - e)",
        ("    float usd = q * (pts * USD_PUNTO - COMISION)" if ind else "    float usd = q / float(MICROS) * (pts / e * NOCIONAL - COMISION)"),
        "    if not na(le)",
        "        line.set_x2(le, bar_index)",
        "        line.set_x2(ls, bar_index)",
        "        if not na(lt)",
        "            line.set_x2(lt, bar_index)",
        "        if not ver",
        "            line.delete(le)",
        "            line.delete(ls)",
        "            line.delete(lt)",
        "    label.delete(a)",
        "    label.delete(b)",
        "    label.delete(c)",
        "    if ver",
        '        label.new(bar_index, px, razon + "  " + (pts >= 0 ? "+" : "") + str.tostring(pts, "#.##") + " pts · " + (usd >= 0 ? "+$" : "-$") + str.tostring(math.abs(usd), "#,##0"), style = label.style_label_left, color = color.new(usd >= 0 ? #2ee6a6 : #ff5c7a, 20), textcolor = color.white, size = size.small)',
        "    [pts * q / MICROS, usd]",
        "",
        "if nuevoDia",
        "    opsHoy := 0",
        "    cerradasHoy := 0",
        "    ptsHoy := 0.0",
        "    usdHoy := 0.0",
        '    estado := "Esperando señal"',
        "    pEnt := 0",
        "",
        "int regEnt = 0      // entradas (+1 / -1) y salidas de esta vela, para comprobarlo contra el minero",
        "int regSal = 0",
        "bool evEntrada = false",
        "bool evParcial = false",
        "bool evStop = false",
        "bool evSalida = false",
        'string txtSalida = ""',
        "",
        "// 1) salida por regla pendiente: a mercado en la apertura",
        "if pos != 0 and pClose",
        '    [p1, u1] = cerrarOp(pos, ent, open - pos * DESLIZ, "salida", qAb, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        "    ptsHoy += p1",
        "    usdHoy += u1",
        "    cerradasHoy += 1",
        "    regSal += 1",
        "    ultRes := u1",
        "    evSalida := true",
        '    txtSalida := "salida por regla en " + str.tostring(open - pos * DESLIZ, format.mintick)',
        "    pos := 0",
        "pClose := false",
        *(_entrada_mercado() if not pend else _entrada_orden(tipo)),
        *_recorrido(pend, tipo, partes, ind),
    ]
    if cierre_ap:
        sim += [
            "        // cierre obligatorio: a mercado en la apertura de la vela siguiente",
            f"        if barstate.isconfirmed and {hora_cierre}",
            "            pClose := true",
        ]
    else:
        sim += [
            "        // cierre obligatorio: al cierre de la vela que contiene la hora de cierre",
            f"        if barstate.isconfirmed and {hora_cierre}",
            '            [p5, u5] = cerrarOp(pos, ent, close - pos * DESLIZ, "cierre", qAb, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
            "            ptsHoy += p5",
            "            usdHoy += u5",
            "            cerradasHoy += 1",
            "            regSal += 1",
            "            ultRes := u5",
            "            evSalida := true",
            '            txtSalida := "cierre de sesión en " + str.tostring(close - pos * DESLIZ, format.mintick)',
            "            pos := 0",
        ]
    sim += [
        "// 4) señales, solo con la vela cerrada (no repinta)",
        f"bool horaCierre = {hora_cierre}",
        "bool sigL = false",
        "bool sigC = false",
        "float sigStp = na",
        "float sigTgt = na",
        "if barstate.isconfirmed and horaCierre",
        "    pEnt := 0",
        "if barstate.isconfirmed and not horaCierre",
        "    bool ventana = relFin >= REL_INI and relFin <= REL_ULT and opsHoy < MAX_OPS and sdSig > 0" +
        (" and not na(senalLarga ? nivelLarga : nivelCorta)" if pend else ""),
        "    sigL := ventana and senalLarga and pos <= 0",
        "    sigC := ventana and senalCorta and pos >= 0",
        "    int entra = sigL ? 1 : sigC ? -1 : 0",
        "    if pos != 0 and entra != -pos",
        "        if (pos > 0 and salidaLarga) or (pos < 0 and salidaCorta) or (MAX_BARRAS > 0 and bar_index - entBar + 1 >= MAX_BARRAS)",
        "            pClose := true",
        "    if entra != 0",
        "        pEnt := entra",
        "        pSd := sdSig",
        "        pTd := tdSig",
        "        pTa := taSig",
        "        pTdist := tdistSig",
        *(["        pNiv := entra > 0 ? nivelLarga : nivelCorta", "        pBar := bar_index",
           "        if not na(lnOrd)", "            line.delete(lnOrd)", "            label.delete(lbOrd)",
           "        lnOrd := line.new(bar_index, pNiv, bar_index + 1, pNiv, color = entra > 0 ? cLargo : cCorto, width = 2, style = line.style_dotted)",
           f'        lbOrd := label.new(bar_index + 1, pNiv, (entra > 0 ? "Orden {tipo} de compra " : "Orden {tipo} de venta ") + str.tostring(pNiv, format.mintick), style = label.style_label_left, color = color.new(entra > 0 ? cLargo : cCorto, 30), textcolor = color.white, size = size.small)']
          if pend else []),
        f"        float base = {'pNiv' if pend else 'close'}",
        "        sigStp := base - entra * sdSig",
        "        sigTgt := base + entra * tdSig",
        '        string guia = (entra > 0 ? "LARGO" : "CORTO") + "\\nStop " + str.tostring(sigStp, format.mintick) + (na(tdSig) ? "" : "\\nObjetivo " + str.tostring(sigTgt, format.mintick))',
        '        label.new(bar_index, entra > 0 ? low : high, guia, style = entra > 0 ? label.style_label_up : label.style_label_down, color = entra > 0 ? cLargo : cCorto, textcolor = #071018, size = size.small)',
        f"estado := pos > 0 ? \"En compra\" : pos < 0 ? \"En venta\" : pEnt != 0 ? \"{'Orden puesta' if pend else 'Señal: entrar ahora'}\" : horaCierre ? (opsHoy > 0 ? \"Terminado por hoy\" : \"Sin operaciones hoy\") : relFin < REL_INI ? \"Esperando la ventana\" : relFin > REL_ULT ? \"Ventana cerrada\" : \"Esperando señal\"",
        "",
        "// ---------------------------------------------------------------- alertas",
        f'string NOMBRE = "{titulo}"',
        *_alerta_senal("sigL", "LARGO", "compra", pend, tipo, x["validez"]),
        *_alerta_senal("sigC", "CORTO", "venta", pend, tipo, x["validez"]),
        "if pClose and pos != 0",
        '    alert(NOMBRE + ": señal de salida. Cierra a mercado en la apertura de la próxima vela", alert.freq_once_per_bar_close)',
        "if evParcial",
        '    alert(NOMBRE + ": " + txtSalida, alert.freq_once_per_bar)',
        "if evEntrada",
        '    alert(NOMBRE + ": " + (pos > 0 ? "COMPRA" : "VENTA") + " en " + str.tostring(ent, format.mintick) + " | stop " + str.tostring(stp, format.mintick) + (na(tgt) ? "" : " | objetivo " + str.tostring(tgt, format.mintick)), alert.freq_once_per_bar)',
        "if evStop",
        '    alert(NOMBRE + ": " + txtSalida, alert.freq_once_per_bar)',
        "if evSalida",
        '    alert(NOMBRE + ": " + txtSalida, alert.freq_once_per_bar)',
        'alertcondition(sigL, "Señal LARGO", "Señal LARGO: mira la orden y el stop en el gráfico")',
        'alertcondition(sigC, "Señal CORTO", "Señal CORTO: mira la orden y el stop en el gráfico")',
        'alertcondition(evStop, "Stop tocado", "Stop tocado")',
        'alertcondition(evSalida, "Salida", "Salida de la operación")',
        "",
        "// ---------------------------------------------------------------- tabla de hoy",
        "var table tb = table.new(position.top_right, 2, 8, bgcolor = color.new(#0b0f17, 8), border_color = color.new(#2a3346, 0), border_width = 1, frame_color = color.new(#2a3346, 0), frame_width = 1)",
        "if barstate.islast and verTabla",
        "    color cTit = color.new(#9aa6bd, 0)",
        "    color cTxt = color.new(#e8ecf4, 0)",
        "    float ptsAb = pos != 0 ? pos * (close - ent) : na",
        ("    float usdAb = pos != 0 ? qAb * (ptsAb * USD_PUNTO - COMISION) : na" if ind else "    float usdAb = pos != 0 ? ptsAb / ent * NOCIONAL - COMISION : na"),
        "    color cEst = pos > 0 ? cLargo : pos < 0 ? cCorto : cTit",
        f'    table.cell(tb, 0, 0, "{titulo}", text_color = cTxt, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 0, estado, text_color = cEst, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 1, "Entrada", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 1, pos != 0 ? str.tostring(ent, format.mintick) : pEnt != 0 and not na(pNiv) ? "orden en " + str.tostring(pNiv, format.mintick) : "—", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 2, "Stop", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 2, pos != 0 ? str.tostring(stp, format.mintick) : "—", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 3, "Objetivo", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 3, pos != 0 and not na(tgt) ? str.tostring(tgt, format.mintick) : (pos != 0 ? "por regla" : "—"), text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 4, "Abierta", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 4, pos != 0 ? (ptsAb >= 0 ? "+" : "") + str.tostring(ptsAb, "#.##") + " pts · " + (usdAb >= 0 ? "+$" : "-$") + str.tostring(math.abs(usdAb), "#,##0") : "—", text_color = pos != 0 ? (usdAb >= 0 ? cLargo : cCorto) : cTxt, text_size = size.small, text_halign = text.align_right)',
        f'    table.cell(tb, 0, 5, "Hoy ({str(micros) + ' ' if ind else ''}{micro})", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 5, str.tostring(cerradasHoy) + " cerradas · " + (usdHoy >= 0 ? "+$" : "-$") + str.tostring(math.abs(usdHoy), "#,##0") + " (" + (ptsHoy >= 0 ? "+" : "") + str.tostring(ptsHoy, "#.##") + " pts)", text_color = usdHoy > 0 ? cLargo : usdHoy < 0 ? cCorto : cTxt, text_size = size.small, text_halign = text.align_right)',
        f'    table.cell(tb, 0, 6, "Ventana", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        f'    table.cell(tb, 1, 6, "{ini_txt}-{ult_txt} · cierre {cie_txt} NY", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 7, "Salida por señal", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        f'    table.cell(tb, 1, 7, "{"sí, avisa al cierre de la vela" if sale_regla else "no tiene"}", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
    ]
    codigo = "\n".join(cab + [""] + cuerpo + ["// ---------------------------------------------------------------- indicadores"]
                       + [b + "\n" for b in t.bloques] + reglas + dib + sim) + "\n"
    return codigo, []


# Súbelo cuando cambie el traductor: obliga a regenerar todos los scripts
VERSION_TRADUCTOR = 4


def huella(spec):
    texto = json.dumps(spec, sort_keys=True) + f"|v{VERSION_TRADUCTOR}"
    return hashlib.sha1(texto.encode()).hexdigest()[:12]


def traducir(spec, perfil=None, ref=None, titulo=None, id_estrategia=None):
    """Devuelve dict con codigo (o None), faltantes y avisos."""
    t = Traductor(spec, perfil, ref)
    otras = set(gestion.de(spec) or {}) - {"parcial"}
    if otras:
        t.faltantes.append(f"gestión de la posición sin traducción: {', '.join(sorted(otras))}")
    titulo = titulo or spec.get("nombre", "estrategia")
    r = t.generar(titulo.replace('"', "'"), id_estrategia or spec.get("nombre", ""))
    faltantes = sorted(set(t.faltantes))
    if r is None or faltantes:
        return {"codigo": None, "codigo_indicador": None, "faltantes": faltantes, "avisos": []}
    codigo, avisos = r
    ind, av_ind = generar_indicador(t, titulo.replace('"', "'"), id_estrategia or spec.get("nombre", ""))
    return {"codigo": codigo, "codigo_indicador": ind, "faltantes": [], "avisos": avisos + av_ind,
            "caduca": t.caduca, "desde": t.desde, "reg_hasta": t.reg_hasta}


def revisar_sintaxis(codigo):
    """Revisa la sintaxis con pynescript (analizador público de Pine). Devuelve None si está bien, o el error.
    Si pynescript no está instalado devuelve 'sin revisar'."""
    try:
        from pynescript.ast import parse
    except Exception:
        return "sin revisar"
    try:
        parse(codigo)
        return None
    except Exception as e:  # noqa: BLE001
        return str(e).splitlines()[0][:200]


RAZON_TXT = {"stop": "stop", "objetivo": "objetivo", "salida_regla": "salida por regla", "tiempo": "tiempo",
             "cierre_sesion": "cierre de sesión", "trailing": "trailing", "giro": "giro"}


def lista_control(spec, perfil=None, semanas=4, minimo=10):
    """Operaciones que el minero espera en las últimas semanas, para compararlas con el probador de TradingView."""
    import numpy as np
    import pandas as pd
    from .strategy import backtest
    from .engine import RAZONES
    ops = backtest(spec, perfil=perfil)
    if not len(ops):
        return []
    fin = pd.Timestamp(ops["entrada"].iloc[-1])
    desde = fin - pd.Timedelta(weeks=semanas)
    sel = ops[ops["entrada"] >= desde]
    if len(sel) < minimo:
        sel = ops.tail(minimo)
    tick = SPECS[spec.get("simbolo", "NQ")]["tick"]
    from .data.store import m1
    seg = m1(spec.get("simbolo", "NQ")).set_index("ts")["seg"]
    out = []
    for r in sel.itertuples():
        e = pd.Timestamp(r.entrada); x = pd.Timestamp(r.salida)
        razon = RAZONES.get(int(r.razon), str(r.razon))
        out.append({
            "fecha": e.strftime("%Y-%m-%d"), "entrada": e.strftime("%H:%M"), "salida": x.strftime("%H:%M"),
            "fecha_salida": x.strftime("%Y-%m-%d"),
            "dir": "compra" if r.dir > 0 else "venta",
            "px_ent": round(round(float(r.px_ent) / tick) * tick, 2), "px_sal": round(float(r.px_sal), 2),
            "razon": RAZON_TXT.get(razon, razon), "pnl": round(float(r.pnl), 2),
            # algunos días recientes solo existen en velas de 5 minutos: la hora de salida puede variar hasta 5 min
            "velas_5m": bool(int(seg.get(e, 0)) in (2, 4)),     # velas de 5 (Yahoo) o de 3 minutos (TradingView)
        })
    return out


OBSERVA = ["senalLarga", "senalCorta", "salidaLarga", "salidaCorta", "nivelLarga", "nivelCorta", "sdSig", "tdSig", "taSig", "tdistSig"]
CALENTAR = 45            # sesiones para que se llenen los indicadores antes de comparar
COMPARAR = 260           # sesiones que se comparan: alrededor de un año


def comprobar(spec, perfil, r, comparar=COMPARAR):
    """Corre los dos scripts tal como se entregan (pine_emulador) sobre nuestras velas y los compara con el motor:
      * señales, salidas por regla y distancias de stop, objetivo y trailing: vela a vela, tienen que ser idénticas;
      * operaciones: las entradas y salidas del probador y del indicador contra las del motor minuto a minuto. Aquí hay
        diferencias normales, porque dentro de una vela TradingView supone el recorrido del precio."""
    import re
    import numpy as np
    import pandas as pd
    from . import pine_emulador as em
    from .data.store import barras, m1
    from .strategy import backtest, preparar
    sym, tf = spec.get("simbolo", "NQ"), spec["tf"]
    b = barras(sym, tf); m = m1(sym)
    ses = np.unique(b.tday)
    ini = ses[max(len(ses) - comparar - CALENTAR, 0)]
    desde = max(int(ses[max(len(ses) - comparar, 0)]), r.get("desde") or 0)
    k0 = int(np.searchsorted(b.tday, ini)); kc = int(np.searchsorted(b.tday, desde)) - k0
    d, mm = em.datos(b, m, k0)
    tick = TICK_TV.get(sym, SPECS[sym]["tick"])
    _, a = preparar(spec, perfil=perfil)
    fin = b.fin[k0:]; e = {x: np.asarray(a[x])[fin][kc:] for x in ("sig", "xsig", "sd", "td", "tr_act", "tr_dist")}
    ts = pd.to_datetime(b.df["ts"].values[k0:]); t0 = ts[kc]
    ops = backtest(spec, perfil=perfil)
    ops = ops[pd.to_datetime(ops["entrada"]) >= t0]
    seg = f"{TF_MIN[tf]}min"
    mot = pd.DataFrame({"entrada": pd.to_datetime(ops["entrada"]).dt.floor(seg), "dir": ops["dir"].values,
                        "salida": pd.to_datetime(ops["salida"]).dt.floor(seg)})
    out = {"desde": str(t0.date()), "velas": int(len(fin) - kc), "senales": int((e["sig"] != 0).sum()), "ops_minero": int(len(mot)), "distintas": 0}

    def compara(o):
        f = {k: np.array(o[k], float)[kc:] for k in OBSERVA}
        sig = f["senalLarga"] - f["senalCorta"]
        if a["etype"]:       # sin nivel donde poner la orden no hay operación
            sig = np.where(np.isnan(np.where(sig > 0, f["nivelLarga"], f["nivelCorta"])), 0, sig)
        xs = np.where((f["salidaLarga"] > 0) & (f["salidaCorta"] > 0), 2, f["salidaLarga"] - f["salidaCorta"])
        malas = (sig != e["sig"]) | (xs != e["xsig"])
        q = e["sig"] != 0
        for n, k in (("sdSig", "sd"), ("tdSig", "td"), ("taSig", "tr_act"), ("tdistSig", "tr_dist")):
            malas |= q & ~np.isclose(f[n], e[k].astype(float), rtol=1e-6, atol=1e-9, equal_nan=True)
        return int(malas.sum())

    tipos = {"entrada": mot["entrada"].dtype, "dir": int, "salida": mot["salida"].dtype}
    mot["dir"] = mot["dir"].astype(int)

    def casan(tv):
        tv = tv[tv["entrada"] >= t0]
        x = mot.merge(tv, on=["entrada", "dir"], suffixes=("", "_tv"))
        n = max(len(mot), len(tv), 1)
        return int(len(tv)), round(100 * len(x) / n, 1), round(100 * float((x["salida"] == x["salida_tv"]).mean()), 1) if len(x) else 0.0

    slip = int(re.search(r"slippage = (\d+)", r["codigo"]).group(1))
    o, br = em.correr(r["codigo"], d, tick, TF_MIN[tf], slip, mm, OBSERVA)
    out["distintas"] += compara(o)
    tv = pd.DataFrame([(ts[x[0]], x[1], ts[x[2]]) for x in br.ops], columns=["entrada", "dir", "salida"]).astype(tipos)
    out["ops_tradingview"], out["pct_entradas"], out["pct_salidas"] = casan(tv)
    o, _ = em.correr(r["codigo_indicador"], d, tick, TF_MIN[tf], slip, mm, OBSERVA + ["regEnt", "regSal"])
    out["distintas"] += compara(o)
    ent = [(int(x), i) for i, x in enumerate(o["regEnt"]) if x]; sal = [i for i, x in enumerate(o["regSal"]) for _ in range(int(x))]
    tv = pd.DataFrame([(ts[i], z, ts[j]) for (z, i), j in zip(ent, sal)], columns=["entrada", "dir", "salida"]).astype(tipos)
    _, out["pct_entradas_ind"], out["pct_salidas_ind"] = casan(tv)
    out["ok"] = bool(out["distintas"] == 0 and (len(mot) < 10 or min(out["pct_entradas"], out["pct_entradas_ind"]) >= 95))
    return out


def _generar_uno(x):
    """Un script con su comprobación (en su propio proceso)."""
    from .profiles import cargar
    spec, perfil, ref, titulo, nombre = x
    try:
        perfil = cargar(perfil)
        r = traducir(spec, perfil, ref, titulo=f"{titulo} · minero", id_estrategia=nombre)
        if r["codigo"]:
            r["sintaxis"] = revisar_sintaxis(r["codigo"]) or "ok"
            r["sintaxis_indicador"] = revisar_sintaxis(r["codigo_indicador"]) or "ok"
            r["concordancia"] = comprobar(spec, perfil, r)
        return nombre, r
    except Exception as ex:  # noqa: BLE001
        return nombre, {"error": f"{type(ex).__name__}: {ex}"}


def aprobadas(c, perfil):
    """Toda estrategia que aprobó el examen: las que están en papel o confirmadas y las guardadas en la biblioteca."""
    from . import registro as reg
    out = {}
    for e in reg.activas(c):
        out[e["nombre"]] = dict(spec=json.loads(e["spec"]), perfil=e["perfil"], id=e["id"], activa=True)
    try:
        filas = c.execute("SELECT nombre, spec FROM biblioteca").fetchall()
    except Exception:  # noqa: BLE001
        filas = []
    for n, sp in filas:
        out.setdefault(n, dict(spec=json.loads(sp), perfil=perfil, id=None, activa=False))
    return out


def paso_pine(c, conf=None, log=print):
    """Genera el script de estrategia y el indicador de cada estrategia aprobada, y los comprueba contra el motor. Solo vuelve
    a hacer los que cambian. Si uno no da las mismas señales que el minero, no se entrega. Devuelve los avisos para el resumen."""
    from datetime import datetime, timezone
    from . import registro as reg
    from .config import ESTADO_DIR
    from .data.store import m1
    from .nombres import todos as _titulos
    from .profiles import cargar
    from .trabajador import cfg
    carpeta = ESTADO_DIR / "pine"
    carpeta.mkdir(parents=True, exist_ok=True)
    titulos = _titulos(c)
    todas = aprobadas(c, (conf or cfg())["perfil"])
    ahora = datetime.now(timezone.utc)
    metas, faena, sin_datos = {}, [], set()
    for nombre, e in todas.items():
        spec = e["spec"]; sym = spec.get("simbolo", "NQ")
        meta_p = carpeta / f"{nombre}.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        metas[nombre] = meta
        try:
            ref = round(float(m1(sym)["c"].values[-1]), 5)
        except FileNotFoundError:      # mercado sin datos en este equipo: se queda lo que había
            sin_datos.add(nombre)
            continue
        txt = json.dumps(spec)
        dias = (ahora - datetime.strptime(meta["generado"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)).days if meta.get("generado") else 999
        nuevo = (meta.get("huella") != huella(spec) or not meta.get("ref") or meta.get("error")
                 or ('"pts"' in txt and abs(ref / meta["ref"] - 1) > 0.02) or '"reg"' in txt or (meta.get("caduca") and dias >= 10)
                 or not (carpeta / f"{nombre}.pine").exists() and not meta.get("faltantes"))
        if nuevo:
            faena.append((spec, e["perfil"], ref, titulos.get(nombre, nombre), nombre))
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    import os
    procesos = max(1, int(os.environ.get("MINERO_PROCESOS", "2")))
    if len(faena) > 3 and procesos > 1:
        with ProcessPoolExecutor(procesos, mp_context=mp.get_context("spawn")) as ex:
            res = list(ex.map(_generar_uno, faena, chunksize=2))
    else:
        res = [_generar_uno(x) for x in faena]
    avisos = []
    for (spec, _, ref, titulo, nombre), (_, r) in zip(faena, res):
        eid = todas[nombre]["id"]; sym = spec.get("simbolo", "NQ")
        cc = r.get("concordancia") or {}
        entrega = bool(r.get("codigo")) and cc.get("ok")
        falta = r.get("faltantes") or []
        if r.get("error"):
            avisos.append(f"{titulo}: el script de TradingView dio error ({r['error']})")
        elif r.get("codigo") and not entrega:
            avisos.append(f"{titulo}: el script de TradingView no coincide con el minero ({cc.get('distintas')} velas distintas, "
                          f"{cc.get('pct_entradas')} % de entradas iguales): no se entrega")
        elif falta:
            avisos.append(f"{titulo}: sin script de TradingView ({'; '.join(falta)})")
        antes = metas[nombre]
        meta = {"nombre": nombre, "titulo": titulo, "huella": huella(spec), "ref": ref, "generado": ahora.strftime("%Y-%m-%d %H:%M UTC"),
                "faltantes": falta, "avisos": r.get("avisos") or [], "simbolo_tv": f"{sym}1!" if sym in ("NQ", "ES", "YM") else SIMBOLO_TV.get(sym, sym),
                "micro_tv": SIMBOLO_TV.get(sym, sym), "tf": spec.get("tf")}
        for k in ("sintaxis", "sintaxis_indicador", "concordancia", "error"):
            if r.get(k):
                meta[k] = r[k]
        if r.get("caduca"):
            meta["caduca"] = True
        if r.get("reg_hasta"):
            meta["regimen"] = {"hasta": r["reg_hasta"], "a_favor": f"{r['reg_hasta']}" in r["codigo"].split("Dias = ")[1].split(chr(10))[0]}
        for suf, cod in ((".pine", r.get("codigo")), ("_indicador.pine", r.get("codigo_indicador"))):
            p = carpeta / f"{nombre}{suf}"
            if entrega:
                p.write_text(cod, encoding="utf-8")
            else:
                p.unlink(missing_ok=True)
        metas[nombre] = meta
        if eid and (antes.get("huella") != meta["huella"]):
            reg.evento(c, eid, "pine", "Script e indicador para TradingView generados y comprobados contra el minero" if entrega
                       else "Sin script para TradingView: " + ("; ".join(falta) or meta.get("error") or "no coincide con el minero"))
        log(f"pine {nombre}: {'generado' if entrega else 'SIN SCRIPT'} {cc.get('pct_entradas', '')}")
    for nombre, e in todas.items():
        meta = metas[nombre]
        if e["activa"] and nombre not in sin_datos:
            try:
                meta["control"] = lista_control(e["spec"], cargar(e["perfil"]))
                meta["control_al"] = ahora.strftime("%Y-%m-%d")
            except Exception as ex:  # noqa: BLE001
                log(f"pine {nombre}: lista de control con error {ex}")
        if meta:
            (carpeta / f"{nombre}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in carpeta.glob("*.json"):       # las que ya no están ni en papel ni en la biblioteca
        if p.stem not in todas:
            for suf in (".json", ".pine", "_indicador.pine"):
                (carpeta / f"{p.stem}{suf}").unlink(missing_ok=True)
            log(f"pine {p.stem}: ya no está aprobada, se quitó el script")
    c.commit()
    con = sum((carpeta / f"{n}.pine").exists() for n in todas)
    log(f"pine: {con} de {len(todas)} aprobadas con script e indicador; {len(faena)} hechos ahora")
    return avisos


def para_panel(nombre, breve=False):
    """Lo que el panel muestra de una estrategia. El código no va aquí: el panel lo baja de pine/<nombre>.pine al copiarlo."""
    from .config import ESTADO_DIR
    meta_p = ESTADO_DIR / "pine" / f"{nombre}.json"
    if not meta_p.exists():
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    meta["codigo"] = (ESTADO_DIR / "pine" / f"{nombre}.pine").exists()
    meta["codigo_indicador"] = (ESTADO_DIR / "pine" / f"{nombre}_indicador.pine").exists()
    if breve:
        meta = {k: v for k, v in meta.items() if k in ("nombre", "codigo", "codigo_indicador", "faltantes", "avisos", "simbolo_tv", "micro_tv", "tf", "regimen", "concordancia", "error")}
    return meta
