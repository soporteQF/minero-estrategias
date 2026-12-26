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

from .config import SPECS
from .strategy import espejo, hm

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30}
SIMBOLO_TV = {"NQ": "MNQ1!", "ES": "MES1!", "YM": "MYM1!"}
NO_FIELES = {
    "p_max": "probabilidad de máximo hecho (necesita 250 días de historia por hora)",
    "p_min": "probabilidad de mínimo hecho (necesita 250 días de historia por hora)",
    "rev_up": "probabilidad de revisita (necesita 250 días de historia por hora)",
    "rev_dn": "probabilidad de revisita (necesita 250 días de historia por hora)",
}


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
    "ext_dn": "Extremo proyectado abajo", "pwh": "Máximo de la semana pasada", "pwl": "Mínimo de la semana pasada",
}


class Traductor:
    def __init__(self, s, perfil=None, ref=None):
        self.s = s
        self.perfil = perfil or {}
        self.ref = ref
        self.tf = s.get("tf", "M5")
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
        if i in NO_FIELES:
            self.faltantes.append(NO_FIELES[i])
            return "na"
        if i in ("close", "open", "high", "low"):
            return i
        if i in ("sma", "ema"):
            src = p.get("src", "close"); n = int(p["n"])
            if i == "sma":
                return f"ta.sma({src}, {n})"
            v = _clave(e)
            self._bloque(v, f"float {v} = fEma({src}, {n})")
            return v
        if i == "rsi":
            return f"ta.rsi(close, {int(p['n'])})"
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
            return f"(ta.sma(close, {n}) {sg} {k} * ta.stdev(close, {n}, true))"
        if i == "donch_hi":
            return f"ta.highest(high, {int(p['n'])})[1]"
        if i == "donch_lo":
            return f"ta.lowest(low, {int(p['n'])})[1]"
        if i == "roc":
            n = int(p["n"])
            return f"((close / close[{n}] - 1) * 100)"
        if i == "stoch":
            n = int(p["n"])
            return (f"(ta.highest(high, {n}) - ta.lowest(low, {n}) > 0 ? 100 * (close - ta.lowest(low, {n})) / "
                    f"(ta.highest(high, {n}) - ta.lowest(low, {n})) : na)")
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
        self.faltantes.append(f"indicador sin traducción: {i}")
        return "na"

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
            self.faltantes.append(f"régimen de opciones ({c['reg'].get('var')}): el DIX y el GEX no existen en TradingView")
            return "false"
        for op in ("gt", "lt", "xa", "xb"):
            if op in c:
                A = self.expr(c[op][0]); B = self.expr(c[op][1])
                self._nivel(c[op][0], A); self._nivel(c[op][1], B)
                k = float(c.get("atr", 0.0))
                off = f" {'+' if op in ('gt', 'xa') else '-'} nz({_num(k)} * {self.atr14()})" if k else ""
                sig = ">" if op in ("gt", "xa") else "<"
                base = f"({A}) {sig} ({B}){off}"
                if op in ("gt", "lt"):
                    return f"(not na({A}) and not na({B}) and {base})"
                self.n_aux += 1
                v = f"cruce{self.n_aux}"
                self.conds.append(f"bool {v}Raw = {base}\nbool {v} = {v}Raw and not {v}Raw[1] and not na({A}) and not na({B})")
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
        if "atr" in d:
            return f"{_num(d['atr'])} * {self.atr14()}"
        if "pct" in d:
            return f"{_num(d['pct'] / 100)} * close"
        if "pts" in d:
            return f"{_num(d['pts'])} * close / PRECIO_REF"
        if "r" in d:
            return f"{_num(d['r'])} * {sd_var}"
        self.faltantes.append(f"distancia sin traducción: {d}")
        return "na"

    # ------------------------------------------------------------------ script completo
    def generar(self, titulo, id_estrategia):
        s = self.s
        sym = s.get("simbolo", "NQ")
        spec = SPECS[sym]
        if self.tf not in TF_MIN:
            self.faltantes.append(f"temporalidad {self.tf}: TradingView ancla las velas de 1 hora a las 18:00 y el minero a las 9:30")
        if spec.get("clase", "indices") != "indices":
            self.faltantes.append("por ahora solo índices de futuros (las sesiones de cripto y forex en TradingView son otras)")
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
        texto_lados = {"largo": "solo compras", "corto": "solo ventas", "ambos": "compras y ventas (las ventas son el espejo)"}[lados]
        self.ctx = {k: v for k, v in locals().items() if k != "self"}

        cab = [
            "//@version=6",
            "// " + "=" * 92,
            f"// {titulo}",
            f"// Generado por el minero de estrategias a partir de la estrategia '{id_estrategia}'. No editar a mano:",
            "// el minero lo vuelve a generar si la estrategia cambia.",
            "//",
            f"// Gráfico: {sym}1! en velas de {tf} minutos, CON horario extendido (ETH) activado. {sym}1! reproduce mejor el",
            f"// VWAP del minero (mismo volumen); {tv} da el resultado en dinero de 1 micro. Las señales son las mismas.",
            "// El ATR y los niveles nocturnos usan las 24 horas. Las horas se calculan en hora de Nueva York.",
            f"// Lados: {texto_lados}. 1 contrato micro, comisión {comm:.2f} USD ida y vuelta, {slip} tick de deslizamiento.",
            "// Para que stop y objetivo se revisen como en el minero (minuto a minuto), activa 'Bar Magnifier'",
            "// en Propiedades si tu plan lo permite.",
            "// " + "=" * 92,
        ]
        cuerpo = [
            f'strategy("{titulo}", overlay = true, pyramiding = 0, initial_capital = 25000,',
            "     default_qty_type = strategy.fixed, default_qty_value = 1,",
            f"     commission_type = strategy.commission.cash_per_contract, commission_value = {_num(comm / 2)},",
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
            "bool nuevoDia = bar_index == 0 or time_tradingday != time_tradingday[1]",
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
        reglas = [
            "// ---------------------------------------------------------------- reglas",
            *self.conds,
            f"bool senalLarga = {larga}",
            f"bool senalCorta = {corta}",
            f"bool salidaLarga = {sal_l}",
            f"bool salidaCorta = {sal_c}",
            "if senalLarga and senalCorta",
            "    senalLarga := false",
            "    senalCorta := false",
            f"float sdSig = {sd}",
            f"float tdSig = {td}",
            f"float taSig = {ta_}",
            f"float tdistSig = {tdist}",
            f"float nivelLarga = {lvl_l}",
            f"float nivelCorta = {lvl_c}",
            "",
            "// ---------------------------------------------------------------- ejecución",
            "int pos = strategy.position_size > 0 ? 1 : strategy.position_size < 0 ? -1 : 0",
            "int totalOps = strategy.closedtrades + strategy.opentrades",
            "var int baseDia = 0",
            "if nuevoDia",
            "    baseDia := totalOps",
            "int opsHoy = totalOps - baseDia",
            "var int barraOrden = -1",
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
            "    if entraL",
            f"        strategy.entry(\"L\", strategy.long{', stop = nivelLarga' if tipo == 'stop' else ''}{', limit = nivelLarga' if tipo == 'limite' else ''}, comment = \"compra\")",
            "        strategy.exit(\"XL\", \"L\", loss = lossTk, profit = profitTk, trail_points = trPtsTk, trail_offset = trOffTk, comment_loss = \"stop\", comment_profit = \"objetivo\", comment_trailing = \"trailing\")",
            "        barraOrden := bar_index",
            "    if entraC",
            f"        strategy.entry(\"C\", strategy.short{', stop = nivelCorta' if tipo == 'stop' else ''}{', limit = nivelCorta' if tipo == 'limite' else ''}, comment = \"venta\")",
            "        strategy.exit(\"XC\", \"C\", loss = lossTk, profit = profitTk, trail_points = trPtsTk, trail_offset = trOffTk, comment_loss = \"stop\", comment_profit = \"objetivo\", comment_trailing = \"trailing\")",
            "        barraOrden := bar_index",
            "",
            "// ---------------------------------------------------------------- alertas",
            "// Crea una alerta con 'Cualquier llamada a alert()' o con los eventos de la estrategia.",
            "if pos[1] == 0 and pos > 0",
            f'    alert("{titulo}: COMPRA en " + str.tostring(strategy.position_avg_price) + " | stop " + str.tostring(strategy.position_avg_price - sdSig[1]), alert.freq_once_per_bar_close)',
            "if pos[1] == 0 and pos < 0",
            f'    alert("{titulo}: VENTA en " + str.tostring(strategy.position_avg_price) + " | stop " + str.tostring(strategy.position_avg_price + sdSig[1]), alert.freq_once_per_bar_close)',
            "if pos[1] != 0 and pos == 0",
            f'    alert("{titulo}: posición cerrada", alert.freq_once_per_bar_close)',
            "",
            "plot(strategy.position_size != 0 ? strategy.position_avg_price : na, \"Entrada\", color.new(color.gray, 0), style = plot.style_linebr)",
        ]
        avisos = []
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


def generar_indicador(t, titulo, id_estrategia):
    """Indicador para operar en vivo con la MISMA lógica que el script de estrategia: los mismos bloques de
    indicadores y reglas (salen del mismo traductor) y un simulador de posición que copia las reglas de llenado
    del probador (entrada en la apertura de la vela siguiente; stop, objetivo y trailing dentro de la vela).
    Las señales se confirman al cierre de la vela: no repinta."""
    x = t.ctx
    if x["tipo"] != "mercado":
        return None, ["El indicador visual por ahora solo cubre entradas a mercado; esta usa órdenes "
                      f"{x['tipo']}. Usa el script de estrategia."]
    sym, tf, ses = x["sym"], x["tf"], x["ses"]
    usd_punto = SPECS[sym]["pv"]
    micro = SPECS[sym]["micro"]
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
        f"// Gráfico: {sym}1! o {micro}1! en velas de {tf} minutos, con horario extendido (ETH) activado.",
        "// Las señales se confirman al CIERRE de la vela y la entrada es en la apertura de la siguiente: no repinta.",
        f"// Ventana de entradas {ini_txt}-{ult_txt} y cierre obligatorio {cie_txt}, hora de Nueva York.",
        "// Alertas: crea una alerta con 'Cualquier llamada a alert()' para recibir señal, entrada, stop y salida.",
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
        f"const float USD_PUNTO = {_num(usd_punto)}   // USD por punto de 1 {micro}",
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
        "bool nuevoDia = bar_index == 0 or time_tradingday != time_tradingday[1]",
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
    reglas = [
        "// ---------------------------------------------------------------- reglas (idénticas al script de estrategia)",
        *t.conds,
        f"bool senalLarga = {x['larga']}",
        f"bool senalCorta = {x['corta']}",
        f"bool salidaLarga = {x['sal_l']}",
        f"bool salidaCorta = {x['sal_c']}",
        "if senalLarga and senalCorta",
        "    senalLarga := false",
        "    senalCorta := false",
        f"float sdSig = {x['sd']}",
        f"float tdSig = {x['td']}",
        f"float taSig = {x['ta_']}",
        f"float tdistSig = {x['tdist']}",
        "",
    ]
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
        "cerrarOp(int p, float e, float px, string razon, int eb, line le, line ls, line lt, label a, label b, label c, bool ver) =>",
        "    float pts = p * (px - e)",
        "    float usd = pts * USD_PUNTO - COMISION",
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
        "    [pts, usd]",
        "",
        "if nuevoDia",
        "    opsHoy := 0",
        "    cerradasHoy := 0",
        "    ptsHoy := 0.0",
        "    usdHoy := 0.0",
        '    estado := "Esperando señal"',
        "",
        "bool evEntrada = false",
        "bool evStop = false",
        "bool evSalida = false",
        'string txtSalida = ""',
        "",
        "// 1) salida por regla pendiente: a mercado en la apertura",
        "if pos != 0 and pClose",
        '    [p1, u1] = cerrarOp(pos, ent, open - pos * DESLIZ, "salida", entBar, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        "    ptsHoy += p1",
        "    usdHoy += u1",
        "    cerradasHoy += 1",
        "    ultRes := u1",
        "    evSalida := true",
        '    txtSalida := "salida por regla en " + str.tostring(open - pos * DESLIZ, format.mintick)',
        "    pos := 0",
        "pClose := false",
        "// 2) entrada pendiente (y giro si es contraria)",
        "if pEnt != 0",
        "    if pos != 0 and pos == -pEnt",
        '        [p2, u2] = cerrarOp(pos, ent, open - pos * DESLIZ, "giro", entBar, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        "        ptsHoy += p2",
        "        usdHoy += u2",
        "        cerradasHoy += 1",
        "        ultRes := u2",
        "        pos := 0",
        "    if pos == 0",
        "        pos := pEnt",
        "        ent := open + pos * DESLIZ",
        "        entBar := bar_index",
        "        opsHoy += 1",
        "        stp := ent - pos * pSd",
        "        tgt := na(pTd) ? na : ent + pos * pTd",
        "        act := pTa",
        "        dst := pTdist",
        "        best := ent",
        "        color cLado = pos > 0 ? cLargo : cCorto",
        "        lnEnt := line.new(bar_index, ent, bar_index, ent, color = cEnt, width = 1)",
        "        lnStp := line.new(bar_index, stp, bar_index, stp, color = cStop, width = 1, style = line.style_dashed)",
        "        lnTgt := na(tgt) ? na : line.new(bar_index, tgt, bar_index, tgt, color = cObj, width = 1, style = line.style_dashed)",
        '        lbEnt := label.new(bar_index, ent, (pos > 0 ? "Compra " : "Venta ") + str.tostring(ent, format.mintick), style = label.style_label_right, color = color.new(cLado, 15), textcolor = color.white, size = size.small)',
        '        lbStp := label.new(bar_index, stp, "Stop " + str.tostring(stp, format.mintick), style = label.style_label_right, color = color.new(cStop, 35), textcolor = color.white, size = size.tiny)',
        '        lbTgt := na(tgt) ? na : label.new(bar_index, tgt, "Objetivo " + str.tostring(tgt, format.mintick), style = label.style_label_right, color = color.new(cObj, 35), textcolor = color.white, size = size.tiny)',
        "        evEntrada := true",
        "    pEnt := 0",
        "// 3) stop, objetivo y trailing dentro de la vela",
        "if pos != 0",
        "    bool altoPrimero = math.abs(high - open) < math.abs(open - low)",
        "    array<float> camino = altoPrimero ? array.from(open, high, low, close) : array.from(open, low, high, close)",
        "    bool hecho = false",
        "    for px in camino",
        "        if pos * (px - stp) <= 0",
        '            [p3, u3] = cerrarOp(pos, ent, stp, "stop", entBar, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        "            ptsHoy += p3",
        "            usdHoy += u3",
        "            cerradasHoy += 1",
        "            ultRes := u3",
        "            evStop := true",
        '            txtSalida := "stop en " + str.tostring(stp, format.mintick)',
        "            pos := 0",
        "            hecho := true",
        "            break",
        "        if not na(tgt) and pos * (px - tgt) >= 0",
        '            [p4, u4] = cerrarOp(pos, ent, tgt, "objetivo", entBar, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
        "            ptsHoy += p4",
        "            usdHoy += u4",
        "            cerradasHoy += 1",
        "            ultRes := u4",
        "            evSalida := true",
        '            txtSalida := "objetivo en " + str.tostring(tgt, format.mintick)',
        "            pos := 0",
        "            hecho := true",
        "            break",
        "        if pos * (px - best) > 0",
        "            best := px",
        "        if not na(act) and pos * (best - ent) >= act",
        "            float ns = best - pos * dst",
        "            if pos * (ns - stp) > 0",
        "                stp := ns",
        "    if not hecho and pos != 0",
        "        line.set_x2(lnEnt, bar_index)",
        "        line.set_xy1(lnStp, line.get_x1(lnStp), stp)",
        "        line.set_xy2(lnStp, bar_index, stp)",
        "        if not na(lnTgt)",
        "            line.set_x2(lnTgt, bar_index)",
        "        label.set_xy(lbEnt, bar_index + 1, ent)",
        "        label.set_xy(lbStp, bar_index + 1, stp)",
        '        label.set_text(lbStp, "Stop " + str.tostring(stp, format.mintick))',
        "        if not na(lbTgt)",
        "            label.set_xy(lbTgt, bar_index + 1, tgt)",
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
            '            [p5, u5] = cerrarOp(pos, ent, close - pos * DESLIZ, "cierre", entBar, lnEnt, lnStp, lnTgt, lbEnt, lbStp, lbTgt, verHistorial)',
            "            ptsHoy += p5",
            "            usdHoy += u5",
            "            cerradasHoy += 1",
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
        "if barstate.isconfirmed and not horaCierre",
        "    bool ventana = relFin >= REL_INI and relFin <= REL_ULT and opsHoy < MAX_OPS and sdSig > 0",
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
        '        label.new(bar_index, entra > 0 ? low : high, entra > 0 ? "LARGO" : "CORTO", style = entra > 0 ? label.style_label_up : label.style_label_down, color = entra > 0 ? cLargo : cCorto, textcolor = #071018, size = size.small)',
        "estado := pos > 0 ? \"En compra\" : pos < 0 ? \"En venta\" : horaCierre ? (opsHoy > 0 ? \"Terminado por hoy\" : \"Sin operaciones hoy\") : relFin < REL_INI ? \"Esperando la ventana\" : relFin > REL_ULT ? \"Ventana cerrada\" : \"Esperando señal\"",
        "",
        "// ---------------------------------------------------------------- alertas",
        f'string NOMBRE = "{titulo}"',
        "if sigL",
        '    alert(NOMBRE + ": señal LARGO. Compra en la apertura de la próxima vela, stop a " + str.tostring(sdSig, "#.##") + " pts", alert.freq_once_per_bar_close)',
        "if sigC",
        '    alert(NOMBRE + ": señal CORTO. Venta en la apertura de la próxima vela, stop a " + str.tostring(sdSig, "#.##") + " pts", alert.freq_once_per_bar_close)',
        "if evEntrada",
        '    alert(NOMBRE + ": " + (pos > 0 ? "COMPRA" : "VENTA") + " en " + str.tostring(ent, format.mintick) + " | stop " + str.tostring(stp, format.mintick) + (na(tgt) ? "" : " | objetivo " + str.tostring(tgt, format.mintick)), alert.freq_once_per_bar)',
        "if evStop",
        '    alert(NOMBRE + ": " + txtSalida, alert.freq_once_per_bar)',
        "if evSalida",
        '    alert(NOMBRE + ": " + txtSalida, alert.freq_once_per_bar)',
        'alertcondition(sigL, "Señal LARGO", "Señal LARGO: compra en la apertura de la próxima vela")',
        'alertcondition(sigC, "Señal CORTO", "Señal CORTO: venta en la apertura de la próxima vela")',
        'alertcondition(evStop, "Stop tocado", "Stop tocado")',
        'alertcondition(evSalida, "Salida", "Salida de la operación")',
        "",
        "// ---------------------------------------------------------------- tabla de hoy",
        "var table tb = table.new(position.top_right, 2, 7, bgcolor = color.new(#0b0f17, 8), border_color = color.new(#2a3346, 0), border_width = 1, frame_color = color.new(#2a3346, 0), frame_width = 1)",
        "if barstate.islast and verTabla",
        "    color cTit = color.new(#9aa6bd, 0)",
        "    color cTxt = color.new(#e8ecf4, 0)",
        "    float ptsAb = pos != 0 ? pos * (close - ent) : na",
        "    float usdAb = pos != 0 ? ptsAb * USD_PUNTO - COMISION : na",
        "    color cEst = pos > 0 ? cLargo : pos < 0 ? cCorto : cTit",
        f'    table.cell(tb, 0, 0, "{titulo}", text_color = cTxt, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 0, estado, text_color = cEst, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 1, "Entrada", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 1, pos != 0 ? str.tostring(ent, format.mintick) : "—", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 2, "Stop", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 2, pos != 0 ? str.tostring(stp, format.mintick) : "—", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 3, "Objetivo", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 3, pos != 0 and not na(tgt) ? str.tostring(tgt, format.mintick) : (pos != 0 ? "por regla" : "—"), text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
        '    table.cell(tb, 0, 4, "Abierta", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 4, pos != 0 ? (ptsAb >= 0 ? "+" : "") + str.tostring(ptsAb, "#.##") + " pts · " + (usdAb >= 0 ? "+$" : "-$") + str.tostring(math.abs(usdAb), "#,##0") : "—", text_color = pos != 0 ? (usdAb >= 0 ? cLargo : cCorto) : cTxt, text_size = size.small, text_halign = text.align_right)',
        f'    table.cell(tb, 0, 5, "Hoy (1 {micro})", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        '    table.cell(tb, 1, 5, str.tostring(cerradasHoy) + " cerradas · " + (usdHoy >= 0 ? "+$" : "-$") + str.tostring(math.abs(usdHoy), "#,##0") + " (" + (ptsHoy >= 0 ? "+" : "") + str.tostring(ptsHoy, "#.##") + " pts)", text_color = usdHoy > 0 ? cLargo : usdHoy < 0 ? cCorto : cTxt, text_size = size.small, text_halign = text.align_right)',
        f'    table.cell(tb, 0, 6, "Ventana", text_color = cTit, text_size = size.small, text_halign = text.align_left)',
        f'    table.cell(tb, 1, 6, "{ini_txt}-{ult_txt} · cierre {cie_txt} NY", text_color = cTxt, text_size = size.small, text_halign = text.align_right)',
    ]
    codigo = "\n".join(cab + [""] + cuerpo + ["// ---------------------------------------------------------------- indicadores"]
                       + [b + "\n" for b in t.bloques] + reglas + dib + sim) + "\n"
    return codigo, []


# Súbelo cuando cambie el traductor: obliga a regenerar todos los scripts
VERSION_TRADUCTOR = 3


def huella(spec):
    texto = json.dumps(spec, sort_keys=True) + f"|v{VERSION_TRADUCTOR}"
    return hashlib.sha1(texto.encode()).hexdigest()[:12]


def traducir(spec, perfil=None, ref=None, titulo=None, id_estrategia=None):
    """Devuelve dict con codigo (o None), faltantes y avisos."""
    t = Traductor(spec, perfil, ref)
    from . import gestion
    if gestion.de(spec):
        t.faltantes.append("gestión de la posición (parciales, proteger, sumar o pausas): todavía sin traducción")
    if "act_r" in (spec.get("trailing") or {}) or "x" in (spec.get("stop") or {}):
        t.faltantes.append("stop o seguimiento medido en veces el riesgo: todavía sin traducción")
    titulo = titulo or spec.get("nombre", "estrategia")
    r = t.generar(titulo.replace('"', "'"), id_estrategia or spec.get("nombre", ""))
    faltantes = sorted(set(t.faltantes))
    if r is None or faltantes:
        return {"codigo": None, "faltantes": faltantes, "avisos": []}
    codigo, avisos = r
    ind, av_ind = generar_indicador(t, titulo.replace('"', "'"), id_estrategia or spec.get("nombre", ""))
    return {"codigo": codigo, "codigo_indicador": ind, "faltantes": [], "avisos": avisos + av_ind}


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


def concordancia(spec, perfil=None, desde="2024-01-01"):
    """Simula la estrategia vela a vela con las reglas de llenado de TradingView (entrada en la apertura de la
    vela siguiente; stop, objetivo y trailing dentro de la vela con el recorrido apertura-extremo cercano-
    extremo lejano-cierre) y la compara con el motor minuto a minuto. Mide cuánto se parecerá el probador de
    TradingView al minero si los datos fueran los mismos."""
    import numpy as np
    import pandas as pd
    from .strategy import preparar, backtest
    from .data.store import barras
    s = spec
    tf = TF_MIN.get(s.get("tf"))
    if tf is None:
        return None
    (O1, H1, L1, C1, mod1, tday1), a = preparar(s, perfil=perfil)
    b = barras(s.get("simbolo", "NQ"), s["tf"])
    fin = b.fin
    sig, xs, sd, td = a["sig"][fin], a["xsig"][fin], a["sd"][fin], a["td"][fin]
    tra, trd, lvl = a["tr_act"][fin], a["tr_dist"][fin], a["lvl"][fin]
    if a["etype"] != 0:
        return None          # por ahora solo órdenes a mercado
    O, H, L, C = b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float)
    ts = pd.to_datetime(b.df["ts"].values)
    tday = b.tday.astype(np.int64); mod = b.mod.astype(np.int64)
    rel_fin = ((mod + tf - 1) % 1440 - 1080) % 1440
    ses = s.get("sesion", {})
    rel = lambda t: (hm(t) - 1080) % 1440
    cierre_min = hm(ses.get("cierre", "15:58"))
    ini_vela = 570 + ((cierre_min - 570) // tf) * tf
    off = cierre_min - ini_vela
    en_apertura = not (off == tf - 1 or off > tf - 1 - off)
    r_cierre = (ini_vela - 1080) % 1440 if en_apertura else (ini_vela + tf - 1 - 1080) % 1440
    slip = a["slip"]; max_ops = a["max_tr_dia"]; maxbars = int(s.get("max_barras", 0))
    r_ini, r_ult = a["rel_start"], a["rel_last"]
    pos = 0; ent = 0.0; stp = np.nan; tgt = np.nan; act = np.nan; dist = np.nan; best = np.nan; ent_j = 0
    p_ent = 0; p_sd = p_td = p_ta = p_tdist = np.nan; p_close = False
    dia = -1; ops = 0
    out = []

    def cerrar(j, px, razon):
        nonlocal pos
        out.append((ts[ent_j], pos, ts[j], razon)); pos = 0

    for j in range(len(C)):
        if tday[j] != dia:
            dia = tday[j]; ops = 0
        if pos != 0 and p_close:
            cerrar(j, O[j] - pos * slip, "salida")
        p_close = False
        if p_ent != 0:
            if pos != 0 and pos == -p_ent:
                cerrar(j, O[j] - pos * slip, "giro")
            if pos == 0:
                pos = p_ent; ent = O[j] + pos * slip; ent_j = j; ops += 1
                stp = ent - pos * p_sd; tgt = ent + pos * p_td if not np.isnan(p_td) else np.nan
                act = p_ta; dist = p_tdist; best = ent
            p_ent = 0
        if pos != 0:
            # recorrido dentro de la vela: apertura, extremo más cercano, extremo lejano, cierre
            camino = [O[j], H[j], L[j], C[j]] if abs(H[j] - O[j]) < abs(O[j] - L[j]) else [O[j], L[j], H[j], C[j]]
            hecho = False
            for px in camino:
                if pos * (px - stp) <= 0:
                    cerrar(j, stp, "stop"); hecho = True; break
                if not np.isnan(tgt) and pos * (px - tgt) >= 0:
                    cerrar(j, tgt, "objetivo"); hecho = True; break
                if pos * (px - best) > 0:
                    best = px
                if not np.isnan(act) and pos * (best - ent) >= act:
                    ns = best - pos * dist
                    if pos * (ns - stp) > 0:
                        stp = ns
            if not hecho and pos != 0:
                if en_apertura and rel_fin[j] >= (r_cierre - 1) % 1440 and rel_fin[j] < 1320:
                    p_close = True
                elif not en_apertura and rel_fin[j] >= r_cierre and rel_fin[j] < 1320:
                    cerrar(j, C[j] - pos * slip, "cierre")
        hora_cierre = (rel_fin[j] >= ((r_cierre - 1) % 1440 if en_apertura else r_cierre)) and rel_fin[j] < 1320
        if hora_cierre:
            continue
        ventana = r_ini <= rel_fin[j] <= r_ult and ops < max_ops and sd[j] > 0
        entra = sig[j] if ventana and sig[j] != 0 and (pos == 0 or sig[j] == -pos) else 0
        if pos != 0 and entra != -pos:
            if (xs[j] == 2 or xs[j] == pos) or (maxbars > 0 and j - ent_j + 1 >= maxbars):
                p_close = True
        if entra:
            p_ent = entra; p_sd = sd[j]; p_td = td[j]; p_ta = tra[j]; p_tdist = trd[j]
    bar = pd.DataFrame(out, columns=["entrada", "dir", "salida", "razon"])
    eng = backtest(s, perfil=perfil)
    d0 = pd.Timestamp(desde)
    bar = bar[bar["entrada"] >= d0]; eng = eng[pd.to_datetime(eng["entrada"]) >= d0]
    if not len(eng):
        return None
    m = pd.merge(eng.assign(entrada=pd.to_datetime(eng["entrada"]), salida=pd.to_datetime(eng["salida"])),
                 bar, on=["entrada", "dir"], how="inner", suffixes=("_m", "_tv"))
    misma_salida = (abs((m["salida_m"] - m["salida_tv"]).dt.total_seconds()) <= tf * 60).sum()
    # las últimas operaciones (las de la lista de control): entrada igual y salida en la misma vela
    ult = eng.assign(entrada=pd.to_datetime(eng["entrada"]), salida=pd.to_datetime(eng["salida"])).tail(10)
    mu = pd.merge(ult, bar, on=["entrada", "dir"], how="inner", suffixes=("_m", "_tv"))
    control_igual = int((abs((mu["salida_m"] - mu["salida_tv"]).dt.total_seconds()) <= tf * 60).sum())
    return {"desde": desde, "control_iguales": control_igual, "control_total": int(len(ult)), "ops_minero": int(len(eng)), "ops_tradingview": int(len(bar)),
            "entradas_iguales": int(len(m)),
            "pct_entradas": round(100 * len(m) / max(len(eng), len(bar)), 1),
            "pct_salidas": round(100 * float(misma_salida) / max(len(m), 1), 1)}


def paso_pine(c, conf=None, log=print):
    """Genera (o regenera si la estrategia cambió) el Pine Script de cada estrategia que llegó a la etapa
    'lista para 1 micro' o está lista para demo, con su lista de control y la concordancia vela a vela. Se guarda en estado/pine/."""
    from datetime import datetime, timezone
    from . import registro as reg
    from .config import ESTADO_DIR
    from .profiles import cargar
    from .data.store import m1
    from .nombres import todos as _titulos
    carpeta = ESTADO_DIR / "pine"
    carpeta.mkdir(parents=True, exist_ok=True)
    titulos = _titulos(c)
    hechos = []
    for e in reg.activas(c):
        ev = json.loads(e["evidencia"]) if e["evidencia"] else {}
        # también las que esperan demo: sin las señales en el gráfico no se pueden operar a mano
        if (ev or {}).get("etapa", 0) < 3 and (ev or {}).get("ruta") != "corta":
            continue
        spec = json.loads(e["spec"]); nombre = e["nombre"]
        perfil = cargar(e["perfil"])
        sym = spec.get("simbolo", "NQ")
        ref = float(m1(sym)["c"].values[-1])
        meta_p = carpeta / f"{nombre}.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        h = huella(spec)
        titulo = titulos.get(nombre, nombre)
        nuevo = (meta.get("huella") != h or not meta.get("ref") or abs(ref / meta["ref"] - 1) > 0.02
                 or not (carpeta / f"{nombre}.pine").exists() and not meta.get("faltantes"))
        if nuevo:
            r = traducir(spec, perfil, round(ref, 2), titulo=f"{titulo} · minero", id_estrategia=nombre)
            meta = {"nombre": nombre, "titulo": titulo, "huella": h, "ref": round(ref, 2),
                    "generado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                    "faltantes": r["faltantes"], "avisos": r["avisos"],
                    "simbolo_tv": f"{sym}1!", "micro_tv": SIMBOLO_TV.get(sym, sym), "tf": spec.get("tf")}
            if r["codigo"]:
                meta["sintaxis"] = revisar_sintaxis(r["codigo"]) or "ok"
                (carpeta / f"{nombre}.pine").write_text(r["codigo"], encoding="utf-8")
                if r.get("codigo_indicador"):
                    meta["sintaxis_indicador"] = revisar_sintaxis(r["codigo_indicador"]) or "ok"
                    (carpeta / f"{nombre}_indicador.pine").write_text(r["codigo_indicador"], encoding="utf-8")
                else:
                    (carpeta / f"{nombre}_indicador.pine").unlink(missing_ok=True)
                reg.evento(c, e["id"], "pine", f"Pine Script generado para TradingView ({spec.get('tf')}); "
                                                f"revisión de sintaxis: {meta['sintaxis']}")
                log(f"pine {nombre}: generado (sintaxis {meta['sintaxis']})")
            else:
                (carpeta / f"{nombre}.pine").unlink(missing_ok=True)
                (carpeta / f"{nombre}_indicador.pine").unlink(missing_ok=True)
                reg.evento(c, e["id"], "pine", "Sin Pine Script: " + "; ".join(r["faltantes"]))
                log(f"pine {nombre}: sin traducción fiel ({'; '.join(r['faltantes'])})")
        try:
            meta["control"] = lista_control(spec, perfil)
            meta["concordancia"] = concordancia(spec, perfil)
        except Exception as ex:  # noqa: BLE001
            log(f"pine {nombre}: lista de control con error {ex}")
        meta["control_al"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        hechos.append(nombre)
    # las que bajaron de etapa o se retiraron dejan de tener script
    activas = set(hechos)
    for p in carpeta.glob("*.json"):
        if p.stem not in activas:
            p.unlink(); (carpeta / f"{p.stem}.pine").unlink(missing_ok=True)
            (carpeta / f"{p.stem}_indicador.pine").unlink(missing_ok=True)
            log(f"pine {p.stem}: ya no está lista para 1 micro, se quitó el script")
    c.commit()
    return hechos


def para_panel(nombre):
    """Lo que el panel muestra de una estrategia: código, avisos, lista de control y concordancia."""
    from .config import ESTADO_DIR
    meta_p = ESTADO_DIR / "pine" / f"{nombre}.json"
    if not meta_p.exists():
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    pine_p = ESTADO_DIR / "pine" / f"{nombre}.pine"
    meta["codigo"] = pine_p.read_text(encoding="utf-8") if pine_p.exists() else None
    ind_p = ESTADO_DIR / "pine" / f"{nombre}_indicador.pine"
    meta["codigo_indicador"] = ind_p.read_text(encoding="utf-8") if ind_p.exists() else None
    return meta
