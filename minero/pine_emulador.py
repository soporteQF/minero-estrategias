"""Emulador de Pine Script v6 para los scripts que genera el minero.

Traduce el texto de un script (el subconjunto de Pine que usa pine.py) a Python y lo corre vela a vela con nuestras
velas, igual que lo haría TradingView: variables var, historial con [], funciones ta.*, matrices, y un probador con
sus reglas de llenado. Así lo que se compara con el motor es EL SCRIPT QUE SE ENTREGA, no una copia de sus reglas:
un error de traducción sale aquí y no en el gráfico.

Reglas de llenado del probador: las órdenes dadas al cierre de una vela se llenan en la siguiente; dentro de la vela el
precio recorre apertura, extremo más cercano, extremo lejano y cierre.
"""
import math
import re

import numpy as np

NAN = float("nan")


class PineError(Exception):
    pass


# ---------------------------------------------------------------- analizador de expresiones
_TOK = re.compile(r"""\s*(?:(?P<num>\d+\.\d+(?:[eE][-+]?\d+)?|\d+(?:[eE][-+]?\d+)?|\.\d+)|(?P<col>\#[0-9a-fA-F]{6,8})|
    (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(?P<id>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)|
    (?P<op>:=|=>|==|!=|<=|>=|\+=|-=|\*=|/=|[-+*/%<>=?:(),\[\]]))""", re.X)
_BIN = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
SERIES = {"open", "high", "low", "close", "volume", "hlc3", "time", "time_tradingday", "bar_index"}


def _tokens(t):
    out = []; i = 0; t = t.rstrip()
    while i < len(t):
        m = _TOK.match(t, i)
        if not m:
            raise PineError(f"no se entiende: {t[i:i + 40]!r}")
        out.append((m.lastgroup, m.group(m.lastgroup))); i = m.end()
    return out


class _Expr:
    """Expresión de Pine -> Python. 'suelta' cuenta si estamos en un lugar que Pine puede no evaluar en cada vela."""

    def __init__(self, tr, toks):
        self.tr = tr; self.t = toks; self.i = 0; self.lazy = 0

    def ver(self, k=0):
        return self.t[self.i + k][1] if self.i + k < len(self.t) else None

    def toma(self, x=None):
        if self.i >= len(self.t):
            raise PineError("expresión incompleta")
        v = self.t[self.i]; self.i += 1
        if x is not None and v[1] != x:
            raise PineError(f"se esperaba {x!r} y llegó {v[1]!r}")
        return v

    def completa(self):
        r = self.ternaria()
        if self.i != len(self.t):
            raise PineError(f"sobra texto: {self.t[self.i:][:4]}")
        return r

    def ternaria(self):
        c = self.binaria(1)
        if self.ver() == "?":
            self.toma(); self.lazy += 1
            a = self.ternaria(); self.toma(":"); b = self.ternaria(); self.lazy -= 1
            return f"({a} if {c} else {b})"
        return c

    def binaria(self, nivel):
        izq = self.unaria()
        while self.ver() in _BIN and self.t[self.i][0] in ("op", "id") and _BIN[self.ver()] >= nivel:
            op = self.toma()[1]; p = _BIN[op]
            perezoso = op in ("and", "or")
            self.lazy += perezoso
            der = self.binaria(p + 1)
            self.lazy -= perezoso
            if op == "/":
                izq = f"_div({izq}, {der})"
            elif op == "%":
                izq = f"_mod({izq}, {der})"
            else:
                izq = f"({izq} {op} {der})"
        return izq

    def unaria(self):
        v = self.ver()
        if v == "not":
            self.toma(); return f"(not {self.binaria(3)})"
        if v == "-":
            self.toma(); return f"(-{self.unaria()})"
        if v == "+":
            self.toma(); return self.unaria()
        return self.sufijo(self.primaria())

    def args(self):
        self.toma("("); out = []
        while self.ver() != ")":
            if self.t[self.i][0] == "id" and self.ver(1) == "=":
                k = self.toma()[1]; self.toma("="); out.append(f"{k}={self.ternaria()}")
            else:
                out.append(self.ternaria())
            if self.ver() == ",":
                self.toma()
        self.toma(")")
        return out

    def primaria(self):
        g, v = self.toma()
        if g == "num":
            return v
        if g in ("str", "col"):
            return repr(v) if g == "col" else v
        if v == "(":
            r = self.ternaria(); self.toma(")"); return f"({r})"
        if v == "[":
            xs = []
            while self.ver() != "]":
                xs.append(self.ternaria())
                if self.ver() == ",":
                    self.toma()
            self.toma("]"); return "(" + ", ".join(xs) + ",)"
        if g != "id":
            raise PineError(f"no se esperaba {v!r}")
        if v in ("true", "false", "na") and self.ver() != "(":
            return {"true": "True", "false": "False", "na": "NAN"}[v]
        if self.ver() == "(":
            return self.llamada(v)
        self.nombre = v
        return self.tr.nombre(v)

    def llamada(self, f):
        a = self.args()
        tr = self.tr
        if f.startswith("ta.") or f in tr.funciones or f.startswith("request."):
            if f.startswith(("ta.", "request.")) or tr.funciones[f]["estado"]:
                if self.lazy or tr.sangria_logica:
                    raise PineError(f"{f} está donde Pine no la calcula en cada vela")
            tr.n_sitio += 1; s = f"_s{tr.n_sitio}"; tr.sitios.append((s, f))
            if f in tr.funciones:
                return f"_f_{f}({', '.join([s] + a)})"
            return f"{s}({', '.join(a)})"
        return f"_b_{f.replace('.', '_')}({', '.join(a)})"

    def sufijo(self, e):
        while self.ver() == "[":
            self.toma(); k = self.ternaria(); self.toma("]")
            e = self.tr.historial(e, getattr(self, "nombre", None), k, self.lazy)
        return e


_TIPOS = r"(?:int|float|bool|string|color|line|label|table|array<\w+>|matrix<\w+>)"
_DECL = re.compile(rf"^(?:(var|const)\s+)?({_TIPOS})\s+([A-Za-z_]\w*)\s*=\s*(.+)$")
_ASIG = re.compile(r"^([A-Za-z_]\w*)\s*(:=|\+=|-=|\*=|/=)\s*(.+)$")
_TUPLA = re.compile(r"^\[([\w\s,]+)\]\s*=\s*(.+)$")
_FUN = re.compile(r"^([A-Za-z_]\w*)\((.*)\)\s*=>$")


def _sin_comentario(l):
    en = None
    for i, ch in enumerate(l):
        if en:
            if ch == en:
                en = None
        elif ch in "\"'":
            en = ch
        elif ch == "/" and l[i:i + 2] == "//":
            return l[:i].rstrip()
    return l.rstrip()


class Transpilador:
    def __init__(self, codigo):
        self.funciones = {}; self.sitios = []; self.n_sitio = 0; self.sangria_logica = 0
        self.hist = {}; self.en_fun = None; self.tipos = {}; self.vars_fun = set(); self.n_exp = 0
        self.cuerpo = []; self.defs = []
        lineas = [_sin_comentario(l) for l in codigo.split("\n")]
        self.lineas = self._unir([l for l in lineas if l.strip()])
        self._pasar()

    @staticmethod
    def _unir(ls):
        """Pine parte una instrucción en varias líneas si la sangría no es múltiplo de 4."""
        out = []
        for l in ls:
            s = len(l) - len(l.lstrip(" "))
            if s % 4 and out:
                out[-1] += " " + l.strip()
            else:
                out.append(l)
        return out

    def expr(self, t):
        return _Expr(self, _tokens(t)).completa()

    def nombre(self, v):
        if self.en_fun and v in self.vars_fun:
            return f"_e.{v}"
        if v in SERIES:
            return f"_v_{v}"
        if "." in v:
            return f"_c_{v.replace('.', '_')}" if v.split(".")[0] in ("strategy", "barstate", "syminfo", "timeframe") else repr(v)
        return f"p_{v}"

    def historial(self, e, nombre, k, lazy):
        if self.en_fun:
            raise PineError("historial dentro de una función: no lo usa el minero")
        m = re.match(r"^_v_(\w+)$", e)
        if m:
            return f"_hs(_a_{m.group(1)}, _i, {k})"
        m = re.match(r"^p_(\w+)$", e)
        if m:
            self.hist.setdefault(m.group(1), None)
            return f"_hv(_h_{m.group(1)}, {e}, {k}, {'False' if self.tipos.get(m.group(1)) == 'bool' else 'NAN'})"
        if lazy or self.sangria_logica:
            raise PineError("historial de una expresión donde Pine no la calcula en cada vela")
        self.n_exp += 1
        return f"_hx(_x{self.n_exp}, {e}, {k})"

    def _pasar(self):
        i = 0; L = self.lineas
        while i < len(L):
            l = L[i]; s = (len(l) - len(l.lstrip(" "))) // 4; t = l.strip()
            m = _FUN.match(t)
            if m and s == 0:
                j = i + 1
                while j < len(L) and L[j].startswith("    "):
                    j += 1
                self._funcion(m.group(1), m.group(2), L[i + 1:j]); i = j
                continue
            self.sangria_logica = s
            self.cuerpo += [("    " * s + x) for x in self._instr(t)]
            i += 1

    def _funcion(self, n, params, cuerpo):
        ps = [p.split()[-1] for p in params.split(",") if p.strip()]
        self.en_fun = n
        self.vars_fun = {m.group(3) for l in cuerpo if (m := _DECL.match(l.strip())) and m.group(1) == "var"}
        out = []
        for k, l in enumerate(cuerpo):
            s = (len(l) - len(l.lstrip(" "))) // 4; t = l.strip()
            m = _DECL.match(t)
            self.sangria_logica = s - 1
            if m and m.group(1) == "var":
                out += ["    " * s + f"if not hasattr(_e, '{m.group(3)}'): _e.{m.group(3)} = {self.expr(m.group(4))}"]
            elif k == len(cuerpo) - 1:
                out += ["    " * s + "return " + self.expr(t)]
            else:
                out += ["    " * s + x for x in self._instr(t)]
        self.defs += [f"def _f_{n}({', '.join(['_e'] + ['p_' + p for p in ps])}):"] + out
        self.funciones[n] = {"estado": bool(self.vars_fun)}
        self.en_fun = None; self.vars_fun = set(); self.sangria_logica = 0

    def _instr(self, t):
        if t in ("break", "continue"):
            return [t]
        m = re.match(r"^if (.+)$", t)
        if m:
            return [f"if {self.expr(m.group(1))}:"]
        m = re.match(r"^else if (.+)$", t)
        if m:
            return [f"elif {self.expr(m.group(1))}:"]
        if t == "else":
            return ["else:"]
        m = re.match(r"^while (.+)$", t)
        if m:
            return [f"while {self.expr(m.group(1))}:"]
        m = re.match(r"^for (\w+) = (.+?) to (.+)$", t)
        if m:
            return [f"for p_{m.group(1)} in _rango({self.expr(m.group(2))}, {self.expr(m.group(3))}):"]
        m = re.match(r"^for (\w+) in (\w+)$", t)
        if m:
            return [f"for p_{m.group(1)} in list({self.nombre(m.group(2))}):"]
        m = _TUPLA.match(t)
        if m:
            return [", ".join(self.nombre(x.strip()) for x in m.group(1).split(",")) + " = " + self.expr(m.group(2))]
        m = _DECL.match(t)
        if m:
            modo, tipo, n, e = m.groups()
            self.tipos[n] = tipo
            v = self.expr(e)
            if modo in ("var", "const") and not self.en_fun:
                if self.sangria_logica:
                    raise PineError("var dentro de un bloque: no lo usa el minero")
                return [f"if _i == 0: p_{n} = {v}"]
            return [f"{self.nombre(n)} = {v}"]
        m = _ASIG.match(t)
        if m:
            n, op, e = m.groups(); v = self.expr(e); x = self.nombre(n)
            return [f"{x} = {v}" if op == ":=" else f"{x} = {x} {op[0]} ({v})"]
        return [self.expr(t)]

    def python(self, observar):
        """Función correr(d, br): recorre las velas y devuelve las series observadas."""
        L = ["def correr(_n, _d, _br, _amb):", "    globals().update(_amb)"]
        L += [f"    _a_{s} = _d['{s}']" for s in sorted(SERIES)]
        L += [f"    _h_{h} = []" for h in self.hist]
        L += [f"    _x{k + 1} = []" for k in range(self.n_exp)]
        for s, f in self.sitios:
            L.append(f"    {s} = _Estado()" if f in self.funciones else f"    {s} = _nuevo('{f}', _d)")
        L += [f"    _o_{o} = []" for o in observar]
        L += ["    " + x for x in self.defs]
        L += ["    for _i in range(_n):", "        _br.vela(_i)"]
        L += [f"        _v_{s} = _a_{s}[_i]" for s in sorted(SERIES)]
        L += ["        _poner(_i)"]
        L += ["        " + x for x in self.cuerpo]
        L += [f"        _h_{h}.append(p_{h})" for h in self.hist]
        L += [f"        _o_{o}.append(p_{o})" for o in observar]
        L += ["    return {" + ", ".join(f"'{o}': _o_{o}" for o in observar) + "}"]
        return "\n".join(L)


# ---------------------------------------------------------------- biblioteca de Pine
def _div(a, b):
    return a / b if b else NAN


def _mod(a, b):
    return math.fmod(a, b) if b else NAN


def _rango(a, b):
    a, b = int(a), int(b)
    return range(a, b + 1) if a <= b else range(a, b - 1, -1)


def _hs(a, i, k):
    k = int(k)
    return a[i - k] if i >= k else NAN


def _hv(h, cur, k, falta):
    k = int(k)
    if k == 0:
        return cur
    return h[-k] if len(h) >= k else falta


def _hx(h, cur, k):
    h.append(cur); k = int(k)
    return h[-1 - k] if len(h) > k else NAN


class _Estado:
    pass


def _nuevo(f, d):
    n_ = f.split(".")[1]
    if f == "request.security_lower_tf":
        return _LTF(d)
    if n_ not in _TA:
        raise PineError(f"{f} no está en el emulador")
    return _TA[n_]()


class _LTF:
    """request.security_lower_tf(..., "1", [open, close, volume]): las velas de 1 minuto de cada vela."""

    def __init__(self, d):
        self.d = d

    def __call__(self, sim, tf, campos, **k):
        i = self.d["_i"][0]; m = self.d["_m1"]
        if m is None:
            return [], [], []
        a, z = m["ini"][i], m["fin"][i] + 1
        return m["o"][a:z].tolist(), m["c"][a:z].tolist(), m["v"][a:z].tolist()


class _Ventana:
    def __init__(self):
        self.x = []

    def mete(self, v, n):
        self.x.append(v)
        if len(self.x) > n:
            del self.x[0]
        return len(self.x) == n


class _Sma(_Ventana):
    def __call__(self, v, n):
        return math.fsum(self.x) / n if self.mete(v, n) else NAN


class _Stdev(_Ventana):
    def __call__(self, v, n, sesgada=True):
        if not self.mete(v, n):
            return NAN
        m = math.fsum(self.x) / n
        return math.sqrt(math.fsum((y - m) ** 2 for y in self.x) / (n if sesgada else n - 1))


class _Max(_Ventana):
    def __call__(self, v, n):
        return max(self.x) if self.mete(v, n) else NAN


class _Min(_Ventana):
    def __call__(self, v, n):
        return min(self.x) if self.mete(v, n) else NAN


class _Rsi:
    def __init__(self):
        self.p = None; self.k = 0; self.g = self.l = 0.0

    def __call__(self, v, n):
        if self.p is None:
            self.p = v; return NAN
        d = v - self.p; self.p = v; self.k += 1
        g, l = max(d, 0.0), max(-d, 0.0)
        if self.k <= n:
            self.g += g / n; self.l += l / n
            if self.k < n:
                return NAN
        else:
            self.g = (self.g * (n - 1) + g) / n; self.l = (self.l * (n - 1) + l) / n
        return 100.0 if self.l == 0 else 100 - 100 / (1 + self.g / self.l)


_TA = {"sma": _Sma, "stdev": _Stdev, "highest": _Max, "lowest": _Min, "rsi": _Rsi}


def _b_na(x):
    return x is None or (isinstance(x, float) and x != x)


def _nada(*a, **k):
    return NAN


class _Dibujo:
    pass


def _dibujo(*a, **k):
    return _Dibujo()


def _arr_set(a, i, v): a[int(i)] = v
def _arr_fill(a, v): a[:] = [v] * len(a)


def _mediana(a):
    x = sorted(v for v in a if v == v)
    if not x:
        return NAN
    n = len(x)
    return x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2


def _mm(f):
    def g(*x):
        for v in x:
            if v != v:
                return NAN
        return f(x)
    return g


def _tostring(x, f=None):
    return "NaN" if _b_na(x) else str(x)


_LIB = {
    "_b_na": _b_na, "_b_nz": lambda x, y=0: y if _b_na(x) else x,
    "_b_int": lambda x: NAN if x != x else int(x), "_b_float": lambda x: x, "_b_bool": bool,
    "_b_math_max": _mm(max), "_b_math_min": _mm(min), "_b_math_abs": abs, "_b_math_sqrt": lambda x: math.sqrt(x) if x >= 0 else NAN,
    "_b_math_floor": lambda x: NAN if x != x else math.floor(x), "_b_math_round": lambda x: math.floor(x + 0.5),
    "_b_math_sign": lambda x: NAN if x != x else (x > 0) - (x < 0),
    "_b_array_new": lambda n=0, v=NAN: [v] * int(n), "_b_array_from": lambda *x: list(x), "_b_array_get": lambda a, i: a[int(i)],
    "_b_array_set": _arr_set, "_b_array_push": lambda a, v: a.append(v), "_b_array_shift": lambda a: a.pop(0),
    "_b_array_size": len, "_b_array_fill": _arr_fill, "_b_array_median": _mediana,
    "_b_array_avg": lambda a: sum(a) / len(a) if a else NAN, "_b_array_sum": sum,
    "_b_matrix_new": lambda f, c, v=NAN: [[v] * int(c) for _ in range(int(f))], "_b_matrix_get": lambda m, f, c: m[int(f)][int(c)],
    "_b_matrix_set": lambda m, f, c, v: m[int(f)].__setitem__(int(c), v),
    "_b_str_tostring": _tostring, "_b_str_contains": lambda s, x: x in s, "_b_str_length": len,
    "_b_str_substring": lambda s, a, b=None: s[int(a):None if b is None else int(b)],
    "_b_str_pos": lambda s, x: s.find(x) if x in s else NAN, "_b_str_split": lambda s, x: s.split(x),
    "_b_str_tonumber": float, "_b_alert": _nada, "_b_alertcondition": _nada, "_b_plot": _nada, "_b_bgcolor": _nada,
    "_b_strategy": _nada, "_b_indicator": _nada, "_b_timeframe_in_seconds": None,
    **{f"_b_{o}_new": _dibujo for o in ("line", "label", "table", "color")},
    **{f"_b_{x}": _nada for x in ("line_set_x2 line_set_xy1 line_set_xy2 line_delete line_get_x1 label_set_xy label_set_text "
                                 "label_delete table_cell").split()},
    **{f"_b_input_{x}": (lambda v, *a, **k: v) for x in ("bool", "color", "string", "int", "float")},
}


# ---------------------------------------------------------------- probador de estrategias
class Broker:
    """strategy.* con las reglas de llenado del probador de TradingView."""

    def __init__(self, d, tick, slip):
        self.d = d; self.tick = tick; self.slip = slip * tick
        self.pos = 0; self.ent = NAN; self.q = 0.0; self.ent_i = 0; self.best = NAN
        self.pend = {}; self.cierres = {}; self.salidas = {}; self.vivas = []
        self.cerradas = 0; self.ops = []; self.partes = []
        self.i = 0; self.qty0 = 1

    def cerrar(self, px, razon, q=None):
        q = self.q if q is None else min(q, self.q)
        self.partes.append((q, px)); self.q -= q; self.cerradas += 1
        if self.q <= 1e-9:
            Q = sum(a for a, _ in self.partes)
            self.ops.append((self.ent_i, self.pos, self.i, self.ent, sum(a * p for a, p in self.partes) / Q, razon))
            self.pos = 0; self.q = 0.0; self.vivas = []; self.partes = []; self.ent = NAN

    def abrir(self, lado, px, o):
        if self.pos == lado:
            return False
        if self.pos:
            self.cerrar(px, "giro")
        self.pos = lado; self.ent = px; self.q = float(o["qty"]); self.ent_i = self.i; self.best = px
        self.vivas = [dict(s, stp=px - lado * s["loss"] * self.tick, hecho=False,
                           tgt=px + lado * s["profit"] * self.tick if s["profit"] == s["profit"] else NAN)
                      for s in self.salidas.values() if s["de"] == o["id"]]
        return True

    def vela(self, i):
        """Lo que pasa DURANTE la vela i con las órdenes dadas hasta el cierre de la anterior."""
        d = self.d; d["_i"][0] = i; self.i = i
        if not self.pos and not self.pend:
            self.cierres = {}
            return
        O, H, L, C = d["open"][i], d["high"][i], d["low"][i], d["close"][i]
        if self.cierres and self.pos:
            self.cerrar(O - self.pos * self.slip, next(iter(self.cierres.values())))
        self.cierres = {}
        camino = (O, H, L, C) if abs(H - O) < abs(O - L) else (O, L, H, C)
        for k, px in enumerate(camino):
            for idn, o in list(self.pend.items()):
                s = o["lado"]
                if o["tipo"] == "mercado":
                    f = O + s * self.slip
                elif o["tipo"] == "stop" and s * (px - o["nivel"]) >= 0:
                    f = (O if k == 0 else o["nivel"]) + s * self.slip
                elif o["tipo"] == "limite" and s * (o["nivel"] - px) >= self.tick:
                    f = O if k == 0 else o["nivel"]
                else:
                    continue
                del self.pend[idn]
                self.abrir(s, f, o)
            if self.pos:
                self._precio(px, k == 0)

    def _precio(self, px, ap):
        p = self.pos
        for s in self.vivas:
            if s["hecho"] or not self.pos:
                continue
            if p * (px - s["stp"]) <= 0:
                s["hecho"] = True
                self.cerrar((px if ap else s["stp"]) - p * self.slip, "stop", s["q"])
            elif p * (px - s["tgt"]) >= 0:
                s["hecho"] = True
                self.cerrar(px if ap else s["tgt"], "objetivo", s["q"])
        if not self.pos:
            return
        if p * (px - self.best) > 0:
            self.best = px
        for s in self.vivas:
            if s["act"] == s["act"] and p * (self.best - self.ent) >= s["act"] * self.tick:
                ns = self.best - p * s["dst"] * self.tick
                if p * (ns - s["stp"]) > 0:
                    s["stp"] = ns

    # llamadas del script
    def entry(self, id, lado, stop=NAN, limit=NAN, qty=None, **k):
        tipo, niv = ("stop", stop) if stop == stop else (("limite", limit) if limit == limit else ("mercado", NAN))
        self.pend[id] = dict(id=id, lado=lado, tipo=tipo, nivel=niv, qty=qty or self.qty0)

    def exit(self, id, de, loss=NAN, profit=NAN, trail_points=NAN, trail_offset=NAN, qty=None, qty_percent=None, **k):
        self.salidas[id] = dict(de=de, loss=loss, profit=profit, act=trail_points, dst=trail_offset, q=self.qty0 * qty_percent / 100 if qty_percent else qty)

    def close(self, id, comment="salida", **k):
        self.cierres[id] = comment

    def close_all(self, comment="", immediately=False, **k):
        if immediately:
            if self.pos:
                self.cerrar(self.d["close"][self.i] - self.pos * self.slip, comment)
        else:
            self.cierres["*"] = comment

    def cancel(self, id):
        self.pend.pop(id, None)


def correr(codigo, d, tick, tf, slip=1, m1=None, observar=()):
    """Corre un script. d: velas (dict de listas: open, high, low, close, volume, time, time_tradingday, _hora NY).
    Devuelve (series observadas, probador)."""
    codigo = re.sub(r"\b(new|matrix\.new|array\.new)<\w+>\(", r"\1(", codigo)
    tr = Transpilador(codigo)
    n = len(d["open"])
    d = dict(d, _i=[0], _m1=m1, bar_index=list(range(n)),
             hlc3=[(a + b + c) / 3.0 for a, b, c in zip(d["high"], d["low"], d["close"])])
    br = Broker(d, tick, slip)
    m = re.search(r"default_qty_value = ([\d.]+)", codigo)
    if m and "strategy.fixed" in codigo:
        br.qty0 = float(m.group(1))
    amb = dict(_LIB)
    hora, dow = d["_hora"], d["_dow"]
    fecha = d["_fecha"]           # AAAAMMDD de (hora NY + 6 h): la sesión que empieza a las 18:00

    def _poner(i):
        amb_g = fn.__globals__
        amb_g["_c_strategy_position_size"] = br.pos * br.q
        amb_g["_c_strategy_position_avg_price"] = br.ent
        amb_g["_c_strategy_closedtrades"] = br.cerradas
        amb_g["_c_strategy_opentrades"] = 1 if br.pos else 0

    amb.update({
        "_poner": _poner, "_nuevo": _nuevo, "_Estado": _Estado, "NAN": NAN, "_div": _div, "_mod": _mod, "_rango": _rango,
        "_hs": _hs, "_hv": _hv, "_hx": _hx,
        "_b_hour": lambda t, z=None: hora[d["_i"][0]] // 60, "_b_minute": lambda t, z=None: hora[d["_i"][0]] % 60,
        "_b_dayofweek": lambda t, z=None: (dow[d["_i"][0]] + 1) % 7 + 1,
        "_b_year": lambda t, z=None: fecha[d["_i"][0]] // 10000, "_b_month": lambda t, z=None: fecha[d["_i"][0]] // 100 % 100,
        "_b_dayofmonth": lambda t, z=None: fecha[d["_i"][0]] % 100,
        "_b_timeframe_in_seconds": lambda *a: tf * 60,
        "_c_barstate_isconfirmed": True, "_c_barstate_islast": False, "_c_syminfo_mintick": tick, "_c_syminfo_tickerid": "X",
        "_c_strategy_long": 1, "_c_strategy_short": -1, "_c_strategy_fixed": 0, "_c_strategy_cash": 0,
        "_c_strategy_commission_cash_per_contract": 0, "_c_strategy_commission_percent": 0,
        "_b_strategy_entry": br.entry, "_b_strategy_exit": br.exit, "_b_strategy_close": br.close,
        "_b_strategy_close_all": br.close_all, "_b_strategy_cancel": br.cancel,
        "_b_strategy_opentrades_entry_bar_index": lambda k: br.ent_i if br.pos else NAN,
        "_c_strategy_position_size": 0, "_c_strategy_position_avg_price": NAN,
        "_c_strategy_closedtrades": 0, "_c_strategy_opentrades": 0,
    })
    esp = {}
    try:
        exec(compile(tr.python(observar), "<pine>", "exec"), esp)
        fn = esp["correr"]
        obs = fn(n, d, br, amb)
    except (NameError, SyntaxError, UnboundLocalError) as e:
        raise PineError(str(e)) from e
    return obs, br


def datos(b, m1=None, desde=0):
    """Las velas de data.store.Barras como las ve TradingView, desde la vela 'desde'."""
    import pandas as pd
    s = slice(desde, None)
    ts = pd.to_datetime(pd.Series(b.df["ts"].values[s]))
    ses = pd.to_datetime(pd.Series(b.tday[s]).astype(str), format="%Y%m%d")
    f = lambda x: np.asarray(x[s], float).tolist()
    d = dict(open=f(b.o), high=f(b.h), low=f(b.l), close=f(b.c), volume=f(b.v),
             time=(ts.astype("int64") // 10 ** (6 if ts.dtype == "datetime64[ns]" else 3 if ts.dtype == "datetime64[us]" else 0)).tolist(),
             time_tradingday=[int(x.timestamp() * 1000) for x in ses],
             _hora=np.asarray(b.mod[s], int).tolist(), _dow=np.asarray(b.dow[s], int).tolist(), _fecha=np.asarray(b.tday[s], int).tolist())
    m = None
    if m1 is not None:
        fin = b.fin[s]; ini = np.r_[(b.fin[desde - 1] + 1) if desde else 0, fin[:-1] + 1]
        m = dict(o=m1["o"].values.astype(float), c=m1["c"].values.astype(float), v=m1["v"].values.astype(float), ini=ini, fin=fin)
    return d, m
