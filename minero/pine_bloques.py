"""Traducción a Pine Script de los bloques con memoria del minero (los de indicators.py que recorren las velas con un
estado): VWAP Dual, continuación de apertura, cruce EMA y VWAP, barrido y CISD, rango de apertura y VWAP, caja previa,
VWAP Wave y las probabilidades del día. Cada función recibe el traductor (pine.Traductor) y los parámetros, agrega su
código una sola vez y devuelve el prefijo de sus variables. Cada línea sigue a la función de numba del mismo nombre;
que den lo mismo lo comprueba minero/pine_emulador.py (tests/test_pine.py)."""
import hashlib
import json

ANCLA = {0: False, 1: True}      # ancla del VWAP: 0 = 18:00, 1 = 9:30


def _id(pre, p):
    return pre + hashlib.sha1(json.dumps(p, sort_keys=True).encode()).hexdigest()[:4]


def _txt(plantilla, n, **k):
    """Reemplaza §x por el parámetro x y $ por el prefijo de las variables."""
    for a, b in sorted(k.items(), key=lambda x: -len(x[0])):
        plantilla = plantilla.replace("§" + a, str(b))
    if "§" in plantilla:
        raise ValueError("falta un parámetro en la plantilla: " + plantilla[plantilla.index("§"):][:20])
    return plantilla.replace("$", n)


def _f(x):
    from .pine import _num
    return _num(x)


def dual(t, p):
    q = dict(tipo=int(p.get("tipo", 3)), fin=int(p.get("fin", 960)), cfin=int(p.get("cfin", 960)), maxc=int(p.get("maxc", 3)),
             filt=int(p.get("filt", 1)), thr=float(p.get("thr", 0.026)), pend=int(p.get("pend", 60)))
    n = _id("du", q)
    vn, vd = t.vwap(True), t.vwap(False)
    if n in t.hechos:
        return n
    nbs = max(1, int(round(q["pend"] / t.tfmin)))
    inclina = _txt("""int $Sl = 0
if $Bars >= §nbs and bar_index >= §nbs and array.size($Rng) >= 5
    float $Th = §thr * array.avg($Rng)
    float $Ds = $Vd - $VdAntes
    $Sl := $Ds >= $Th ? 1 : $Ds <= -$Th ? -1 : 0""", n, nbs=nbs, thr=_f(q["thr"])) if q["filt"] else _txt("int $Sl = 0", n)
    ok_x = "$Sl == $Pend" if q["filt"] else "true"; ok_c = "$Sl == $Fuera" if q["filt"] else "true"
    t._bloque(n, _txt(f"""// VWAP Dual: VWAP desde las 9:30 contra VWAP desde las 18:00; cruce y continuación a favor
float $Vn = §vn
float $Vd = §vd
float $VdAntes = $Vd[§nbs]
var float $Sh = na
var float $Slo = na
var int $Bars = 0
var array<float> $Rng = array.new<float>()
var int $Dir = 0
var int $Pend = 0
var int $Cont = 0
var int $FueraPrev = 0
var bool $StartPrev = false
if nuevoDia
    if not na($Sh)
        array.push($Rng, $Sh - $Slo)
        if array.size($Rng) > 14
            array.shift($Rng)
    $Sh := high
    $Slo := low
    $Bars := 0
else
    $Sh := math.max($Sh, high)
    $Slo := math.min($Slo, low)
    $Bars += 1
bool $Start = mIni == 570
bool $Win = mIni + TF > 570 and mIni < §fin and mIni >= 570 - TF + 1
int $Lado = na($Vn) or na($Vd) ? 0 : $Vn > $Vd ? 1 : $Vn < $Vd ? -1 : 0
{inclina}
float $Hi = $Lado != 0 ? math.max($Vn, $Vd) : na
float $Lo = $Lado != 0 ? math.min($Vn, $Vd) : na
int $Fuera = $Lado > 0 and close > $Hi ? 1 : $Lado < 0 and close < $Lo ? -1 : 0
int $X = 0
if $Start
    $Dir := $Lado
    $Pend := 0
    $Cont := 0
else if $Win
    if $Lado != 0 and $Dir != 0 and $Lado != $Dir
        $Pend := $Lado
    if $Lado != 0
        $Dir := $Lado
    if $Pend != 0
        if $Lado != 0 and (($Pend > 0 and close > $Hi) or ($Pend < 0 and close < $Lo))
            if {ok_x}
                $X := $Pend
            $Pend := 0
else
    $Pend := 0
int $C = 0
if $Win and mIni < §cfin and not $Start and $Fuera != 0 and ($StartPrev or $FueraPrev != $Fuera) and $X == 0 and $Cont < §maxc
    if {ok_c}
        $C := $Fuera
        $Cont += 1
int $Sig = {{'0'}}
$FueraPrev := $Fuera
$StartPrev := $Start""".replace("{'0'}", {1: "$X", 2: "$C", 3: "$X != 0 ? $X : $C"}[q["tipo"]]),
        n, vn=vn, vd=vd, nbs=nbs, fin=q["fin"], cfin=q["cfin"], maxc=q["maxc"]))
    return n


def aper(t, p):
    q = dict(caja=int(p.get("caja", 5)), fin=int(p.get("fin", 30)), ruido=float(p.get("ruido", 1.1)), ancho=int(p.get("ancho", 90)),
             k=float(p.get("k", 1.5)), look=int(p.get("look", 20)))
    n = _id("ap", q); tf = t.tfmin
    if n in t.hechos:
        return n
    cabe = "true" if q["k"] <= 0 else _txt("array.size($Hist) >= §m and $W <= §k * array.median($Hist)", n, m=q["look"] // 2, k=_f(q["k"]))
    t._bloque(n, _txt(f"""// Continuación en la apertura: caja previa a las 9:30, a favor de la noche y lejos de la apertura
var matrix<float> $Mov = matrix.new<float>(§look, §slots, na)
var array<float> $Hoy = array.new<float>(§slots, na)
var int $Nd = 0
var array<float> $Hist = array.new<float>()
var float $Ab = na
var float $Bh = na
var float $Bl = na
var float $Wh = na
var float $Wl = na
var float $Ap = na
var int $Velas = 0
var int $Lado = 0
int $Sig = 0
if nuevoDia
    if not na($Ap)
        for j = 0 to §slots - 1
            matrix.set($Mov, $Nd % §look, j, array.get($Hoy, j))
        $Nd += 1
    array.fill($Hoy, na)
    $Ab := open
    $Bh := na
    $Bl := na
    $Wh := na
    $Wl := na
    $Ap := na
    $Velas := 0
    $Lado := 0
if mIni >= 570 - §ancho and mIni < 570
    $Wh := na($Wh) ? high : math.max($Wh, high)
    $Wl := na($Wl) ? low : math.min($Wl, low)
    $Velas += 1
    if mIni + TF > 570 - §caja
        $Bh := na($Bh) ? high : math.max($Bh, high)
        $Bl := na($Bl) ? low : math.min($Bl, low)
    if mIni + TF >= 570 and $Velas * TF >= 0.8 * §ancho and $Wh > $Wl
        float $W = ($Wh - $Wl) / close
        bool $Cabe = {cabe}
        array.push($Hist, $W)
        if array.size($Hist) > §look
            array.shift($Hist)
        if $Cabe and close != $Ab
            $Lado := close > $Ab ? 1 : -1
else if mIni >= 570 and mIni + TF <= 570 + §fin
    if mIni == 570
        $Ap := open
    if not na($Ap)
        int $J = int((mIni - 570) / TF)
        array.set($Hoy, $J, math.abs(close / $Ap - 1.0))
        if $Lado != 0 and $Nd >= §medio and not na($Bh)
            float $Tot = 0.0
            int $Cnt = 0
            for j = 0 to §look - 1
                float $V = matrix.get($Mov, j, $J)
                if not na($V)
                    $Tot += $V
                    $Cnt += 1
            if $Cnt >= §medio and $Lado * (close / $Ap - 1.0) > §ruido * $Tot / $Cnt
                if ($Lado > 0 and close > $Bh and close > high[1]) or ($Lado < 0 and close < $Bl and close < low[1])
                    $Sig := $Lado""", n, look=q["look"], medio=q["look"] // 2, slots=max(q["fin"] // tf, 1), ancho=q["ancho"], caja=q["caja"],
                   fin=q["fin"], ruido=_f(q["ruido"])))
    return n


def previa(t, p):
    q = dict(ancho=int(p.get("ancho", 90)), k=float(p.get("k", 1.2)), look=int(p.get("look", 20)))
    n = _id("pv", q)
    cabe = "true" if q["k"] <= 0 else _txt("array.size($Hist) >= §m and $W <= §k * array.median($Hist)", n, m=q["look"] // 2, k=_f(q["k"]))
    t._bloque(n, _txt(f"""// Caja previa a la apertura: los §ancho minutos antes de las 9:30, a favor de la noche
var array<float> $Hist = array.new<float>()
var float $Ab = na
var float $Bh = na
var float $Bl = na
var int $Velas = 0
var bool $Listo = false
int $Sig = 0
if nuevoDia
    $Ab := open
    $Bh := na
    $Bl := na
    $Velas := 0
    $Listo := false
if mIni >= 570 - §ancho and mIni < 570
    $Bh := na($Bh) ? high : math.max($Bh, high)
    $Bl := na($Bl) ? low : math.min($Bl, low)
    $Velas += 1
    if mIni + TF >= 570 and $Velas * TF >= 0.8 * §ancho and $Bh > $Bl
        $Listo := true
        float $W = ($Bh - $Bl) / close
        bool $Cabe = {cabe}
        if $Cabe and close != $Ab
            $Sig := close > $Ab ? 1 : -1
        array.push($Hist, $W)
        if array.size($Hist) > §look
            array.shift($Hist)
float $Hi = $Listo ? $Bh : na
float $Lo = $Listo ? $Bl : na""", n, ancho=q["ancho"], look=q["look"]))
    return n


def vgr(t, p):
    q = dict(look=int(p.get("look", 20)))
    n = _id("vg", q)
    t._bloque(n, _txt("""// Vela grande: cuerpo de la vela en veces el rango típico de la sesión regular (9:30-16:00) de los §look días previos
var array<float> $Hist = array.new<float>()
var float $Hh = na
var float $Ll = na
if nuevoDia
    if not na($Hh) and not na($Ll)
        array.push($Hist, $Hh / $Ll - 1)
        if array.size($Hist) > §look
            array.shift($Hist)
    $Hh := na
    $Ll := na
if mIni >= 570 and mIni < 960
    $Hh := na($Hh) ? high : math.max($Hh, high)
    $Ll := na($Ll) ? low : math.min($Ll, low)
float $Sig = array.size($Hist) >= §m and array.avg($Hist) > 0 ? (close - open) / (array.avg($Hist) * open) : na""", n, look=q["look"], m=min(q["look"], 10)))
    return n


def emv(t, p):
    q = dict(n=int(p.get("n", 9)), ancla=int(p.get("ancla", 0)), modo=int(p.get("modo", 1)), prev=int(p.get("prev", 1)), esp=int(p.get("esp", 3)),
             maxr=int(p.get("maxr", 1)), tol=float(p.get("tol", 0.0)), vivo=int(p.get("vivo", 1)), ini=int(p.get("ini", 570)),
             fin=int(p.get("fin", 960)), look=int(p.get("look", 6)))
    n = _id("ev", q)
    vw = t.vwap(ANCLA[q["ancla"]]); em = t.expr({"i": "ema", "n": q["n"]}); a = t.atr14()
    if n in t.hechos:
        return n
    if q["modo"] == 0:
        entra = """        if $Nuevo
            $Sig := $D
            $St := $Ext6
            $D := 0"""
    elif q["modo"] == 1:
        entra = """        bool $Vale = true
        if not $Nuevo
            if $D > 0 ? low <= $EmAntes : high >= $EmAntes
                $Num += 1
                $Edad := 0
                if $Num >= §maxr
                    $D := 0
                    $Vale := false
            if $Vale and §vivo and $D * (close - $Em) < 0
                $D := 0
                $Vale := false
        if $Vale
            if $Edad >= §esp
                $D := 0
            else if $D * (close - $Em) > 0
                $Sig := $D
                $St := $Ext6"""
    else:
        entra = """        if not $Nuevo
            float $T = §tol * $Atr
            if §vivo and $D * (close - $Em) < -$T and $D * (open - $Em) > 0
                $D := 0
            else
                if $D > 0 ? low <= $Em + $T : high >= $Em - $T
                    if $Lejos and not $Toco
                        $Toco := true
                        $Num += 1
                        $Ext := $D > 0 ? low : high
                        $Edad := 0
                    $Lejos := false
                else
                    $Lejos := true
                if $Toco
                    $Ext := $D > 0 ? math.min($Ext, low) : math.max($Ext, high)
                if $Edad >= §esp
                    if $Toco
                        $Toco := false
                        $Edad := 0
                        if $Num >= §maxr
                            $D := 0
                    else
                        $D := 0
                else if $Toco and $D * (close - $Em) > 0 and $D * (close - open) > 0 and $D * (close - $Vw) > 0
                    $Sig := $D
                    $St := $Ext
                    $Toco := false
                    $Edad := 0
                    if $Num >= §maxr
                        $D := 0"""
    t._bloque(n, _txt(f"""// Cruce de la EMA §cual con el VWAP, confirmado al cierre de una vela
float $Vw = §vw
float $Em = §em
float $EmAntes = $Em[1]
float $Atr = §a
var int $Lado = 0
var int $Dur = 0
var int $D = 0
var bool $Conf = false
var int $Num = 0
var int $Edad = 0
var bool $Lejos = false
var bool $Toco = false
var float $Ext = 0.0
int $Sig = 0
float $St = na
if nuevoDia
    $Lado := 0
    $Dur := 0
    $D := 0
if not na($Vw) and not na($Atr) and not na($Em)
    int $S = $Em > $Vw ? 1 : $Em < $Vw ? -1 : $Lado
    if $S != $Lado
        bool $Ok = $Lado != 0 and $Dur >= §prev and mIni >= §ini and mIni < §fin
        $Lado := $S
        $Dur := 1
        $D := $Ok ? $S : 0
        $Conf := false
        $Num := 0
    else
        $Dur += 1
    bool $Nuevo = false
    bool $Sigue = $D != 0
    if $Sigue
        if not $Conf
            if $D * (close - $Vw) > 0 and $D * (close - $Em) > 0
                $Conf := true
                $Nuevo := true
                $Edad := 0
                $Lejos := true
                $Toco := false
            else
                $Sigue := false
        else
            $Edad += 1
    if $Sigue
        float $Ext6 = $D > 0 ? low : high
        int $K = 1
        while $K < §look and bar_index >= $K and $K < 5000
            if diaSes[$K] != diaSes
                break
            $Ext6 := $D > 0 ? math.min($Ext6, low[$K]) : math.max($Ext6, high[$K])
            $K += 1
{entra}""", n, vw=vw, em=em, a=a, cual=q["n"], prev=q["prev"], ini=q["ini"], fin=q["fin"], look=q["look"], esp=q["esp"], maxr=q["maxr"],
                   tol=_f(q["tol"]), vivo="true" if q["vivo"] else "false"))
    return n


def cisd(t, p):
    q = dict(hm=int(p.get("hm", 60)), modo=int(p.get("modo", 1)), vida=int(p.get("vida", 1)), ret=float(p.get("ret", 0.0)),
             dmin=float(p.get("dmin", 0.0)), dmax=float(p.get("dmax", 0.0)), uno=int(p.get("uno", 0)), mecha=float(p.get("mecha", 0.0)),
             giro=int(p.get("giro", 1)))
    n = _id("ci", q); a = t.atr14()
    if n in t.hechos:
        return n
    modo = q["modo"]
    partes = [_txt("""// Barrido de la vela de §hm minutos y vuelta adentro (Fractal + CISD), al cierre de la vela
int $Rel = (mIni - 1080 + 1440) % 1440
int $Blq = int($Rel / §hm)
bool $Fin = $Rel + TF >= ($Blq + 1) * §hm""", n, hm=q["hm"])]
    for d, z in ((1, "L"), (-1, "C")):
        m = n + z
        x, y = ("low", "high") if d > 0 else ("high", "low")
        baja = (lambda e: f"{e} < 0") if d > 0 else (lambda e: f"{e} > 0")      # d * e < 0
        alza = (lambda e: f"{e} > 0") if d > 0 else (lambda e: f"{e} < 0")      # d * e > 0
        MX, MN = ("math.max", "math.min") if d > 0 else ("math.min", "math.max")
        niv, otro = ("$Pl", "$Ph") if d > 0 else ("$Ph", "$Pl")
        completo = {
            5: f"""        if {baja(f'({x} - $Ax)')} and {baja('(close - $Ax)')}
            $S := {-d}
            $Sx := $Am
            $So := $Ax
            $Act := 0""",
            3: f"""        if {baja(f'({x} - $Ax)')}
            $Act := 0
        else if {alza('(close - $Al)')}
            $S := {d}
            $Sx := $Ax
            $So := $Ao
            $Act := 0""",
            2: f"""        if {baja(f'({x} - $Ax)')}
            $Act := 0
        else if not ({alza(f'({x} - $Al)')})
            $Act := 0
        else if not ($Act == 1 and ¡Fin)
            $S := {d}
            $Sx := $Ax
            $So := $Ao"""}.get(modo, f"""        if {baja(f'({x} - $Ax)')}
            $Act := 0""")
        senal = f"""                    $S := {d}
                    $Sx := $Ext
                    $So := $Orig"""
        arma = """                    $Act := §vida + 1
                    $Ax := $Ext
                    $Al := §al
                    $Ao := $Orig
                    $Am := §am"""
        cierre = {
            1: f"                if $Dentro and $Hecho\n{senal}",
            3: f"                if $Dentro and $Hecho\n{senal}\n                else if $Dentro\n" + arma.replace("§al", "$Linea").replace("§am", y),
            2: "                if $Dentro and $Hecho\n" + arma.replace("§al", "$Linea - §ret * ($Linea - $Ext)").replace("§am", y) + "\n" + senal,
            5: "                if $Dentro and $Hecho\n" + arma.replace("§al", "$Linea").replace("§am", "$Qh" if d > 0 else "$Ql"),
            4: f"""                if {baja('(close - §niv)')}
                    $S := {-d}
                    $Sx := {'$Qh' if d > 0 else '$Ql'}
                    $So := $Ext"""}.get(modo, "")
        medio = f"""            if $Hecho and not $Usado and not $Doble and {alza('(close - §niv)')}
                $Usado := true
                $S := {d}
                $Sx := $Ext
                $So := $Orig""" if modo == 0 else ""
        mecha = f"""                if $Dentro
                    $Dentro := {MN + '($Qo, close) - $Ext' if d > 0 else '$Ext - ' + MN + '($Qo, close)'} >= §mecha * ($Qh - $Ql)""" if q["mecha"] > 0 else ""
        izq = lambda x: "\n".join(l[4:] for l in x.split("\n"))      # un nivel menos de sangría
        cod = f"""var int $Blo = -1
var float $Ph = na
var float $Pl = na
var float $Qh = na
var float $Ql = na
var float $Qo = na
var bool $Barrio = false
var bool $Hecho = false
var bool $Usado = false
var float $Ext = na
var float $Linea = na
var float $Orig = na
var int $Act = 0
var float $Ax = na
var float $Al = na
var float $Ao = na
var float $Am = na
int $S = 0
float $Sx = na
float $So = na
if nuevoDia
    $Blo := -1
    $Act := 0
if ¡Blq != $Blo
    if $Blo >= 0 and ¡Blq == $Blo + 1
        $Ph := $Qh
        $Pl := $Ql
    else
        $Ph := na
        $Pl := na
        $Act := 0
    if $Act > 0 and $Blo >= 0
        $Act -= 1
    $Blo := ¡Blq
    $Qo := open
    $Qh := high
    $Ql := low
    $Barrio := false
    $Hecho := false
    $Usado := false
else
    $Qh := math.max($Qh, high)
    $Ql := math.min($Ql, low)
if $Act > 0
    $Am := {MX}($Am, {y})
{izq(completo)}
if not na(§niv)
    if {baja(f'({x} - §niv)')} and (not $Barrio or {baja(f'({x} - $Ext)')})
        $Barrio := true
        $Ext := {x}
        $Hecho := false
        int $J = {'close >= open' if d > 0 else 'close <= open'} and bar_index > 0 ? 1 : 0
        if {baja('(close[$J] - open[$J])')}
            while bar_index > $J and $J < 4000
                if diaSes[$J + 1] != diaSes or not ({baja('(close[$J + 1] - open[$J + 1])')})
                    break
                $J += 1
        else
            $J := 0
        $Linea := open[$J]
        $Orig := {y}
        if $J > 0
            for q = 1 to $J
                $Orig := {MX}($Orig, {y}[q])
    bool $Doble = {'$Qh > $Ph and $Ql < $Pl' if q['uno'] == 1 else 'false'}
    if $Barrio
        if not $Hecho and {alza('(close - $Linea)')}
            $Hecho := true
{izq(medio)}
        if ¡Fin and not $Doble
            bool $Dentro = {alza('(close - §niv)')} and {alza('(§otro - close)')}
{izq(mecha)}
{'            $Hecho := true' if q['giro'] == 0 else ''}
{izq(cierre)}"""
        cod = "\n".join(l for l in cod.split("\n") if l.strip())
        partes.append(_txt(cod, m, niv=niv.replace("$", m), otro=otro.replace("$", m), vida=q["vida"], ret=_f(q["ret"]), mecha=_f(q["mecha"])).replace("¡", n))
    tam = f"$TamX >= {_f(q['dmin'])} * §a" + (f" and $TamX <= {_f(q['dmax'])} * §a" if q["dmax"] > 0 else "")
    val = lambda z: tam.replace("X", z)
    partes.append(_txt(f"""float $TamL = math.abs($LSo - $LSx)
float $TamC = math.abs($CSo - $CSx)
bool $OkL = $LS != 0 and {val('L')}
bool $OkC = $CS != 0 and {val('C')}
int $Sig = $OkL and $OkC ? 0 : $OkL ? $LS : $OkC ? $CS : 0
float $St = $Sig == 0 ? na : $OkL ? $LSx : $CSx
float $Og = $Sig == 0 ? na : $OkL ? $LSo : $CSo""", n, a=a))
    t._bloque(n, "\n".join(partes))
    return n


def orv(t, p):
    q = dict(orb=int(p.get("orb", 15)), modo=int(p.get("modo", 2)), tol=float(p.get("tol", 0.0)), esp=int(p.get("esp", 5)), prev=int(p.get("prev", 5)),
             conf=int(p.get("conf", 1)), rota=int(p.get("rota", 0)), sk=float(p.get("sk", 0.5)), frc=float(p.get("frc", 0.7)),
             ext=float(p.get("ext", 0.0)), dmin=float(p.get("dmin", 0.0)))
    n = _id("ov", q); vw = t.vwap(True); a = t.atr14()
    rota = {0: "", 1: " and $Tomado", 2: " and not $Tomado"}[q["rota"]]
    cruce = "true" if q["modo"] >= 1 else "false"
    t._bloque(n, _txt(f"""// Rango de los primeros §orb minutos y retroceso o cruce del VWAP de las 9:30
float $Vw = §vw
float $Atr = §a
var float $Rh = na
var float $Rl = na
var float $Dh = na
var float $Dl = na
var int $Lado = 0
var int $Cta = 0
var int $Toque = -1
var bool $Th = false
var bool $Tl = false
int $Sig = 0
float $St = na
float $Tg = na
if nuevoDia
    $Rh := na
    $Rl := na
    $Dh := na
    $Dl := na
    $Lado := 0
    $Cta := 0
    $Toque := -1
    $Th := false
    $Tl := false
if mIni >= 570 and mIni < 960 and not na($Vw)
    $Dh := na($Dh) ? high : math.max($Dh, high)
    $Dl := na($Dl) ? low : math.min($Dl, low)
    int $Z = close > $Vw ? 1 : close < $Vw ? -1 : 0
    bool $Listo = mIni >= 570 + §orb and not na($Rh)
    if not $Listo
        $Rh := $Dh
        $Rl := $Dl
    int $S = 0
    bool $Cruce = false
    if $Z != 0 and $Z != $Lado
        bool $Vira = $Listo and {cruce} and $Lado != 0 and $Cta >= §prev
        if $Vira and $Z * (open - $Vw) > 0 and $Z * (close - open) > 0
            $S := $Z
            $Cruce := true
            $Cta := 1
        else if $Vira
            $Cta := -1
        else
            $Cta := 1
        $Lado := $Z
        $Toque := -1
    else if $Z != 0
        if $Cta == -1
            $Cta := 1
            if $Listo and $Z * (open - $Vw) > 0 and $Z * (close - open) > 0
                $S := $Z
                $Cruce := true
        float $X = $Z > 0 ? low : high
        if not $Cruce and $Cta >= §prev and $Z * ($X - $Vw) <= §tol * $Atr
            $Toque := bar_index
        $Cta += 1
        if $Listo and {'true' if q['modo'] != 1 else 'false'} and not $Cruce and $Toque >= 0 and bar_index - $Toque <= §esp and $Z * (close - open) > 0
            if {'true' if q['conf'] == 0 else '($Z > 0 ? close > high[1] : close < low[1])'}
                $S := $Z
                $Toque := -1
    if $S != 0 and not na($Atr)
        float $R = $Rh - $Rl
        bool $Tomado = $S > 0 ? $Th : $Tl
        if $R > 0 and $R >= §dmin * $Atr{rota}
            float $E = $S > 0 ? ($Tomado ? $Dh : $Rh) : ($Tomado ? $Dl : $Rl)
            $E += $S * §ext * $R
            if $Cruce
                $E := close + §frc * ($E - close)
            $Sig := $S
            $St := close - $S * §sk * $R
            $Tg := $E
    if $Listo
        $Th := $Th or high >= $Rh
        $Tl := $Tl or low <= $Rl""", n, vw=vw, a=a, orb=q["orb"], prev=q["prev"], tol=_f(q["tol"]), esp=q["esp"], dmin=_f(q["dmin"]), ext=_f(q["ext"]),
                   frc=_f(q["frc"]), sk=_f(q["sk"])))
    return n


def vwap_sd(t, ancla):
    n = f"vs{int(ancla)}"
    t._bloque(n, _txt(f"""// VWAP {'de la sesión regular' if ancla else 'desde las 18:00'} y su desviación estándar por volumen
var float $Pv = 0.0
var float $P2 = 0.0
var float $V = 0.0
var float $Base = 0.0
if nuevoDia
    $Pv := 0.0
    $P2 := 0.0
    $V := 0.0
    $Base := close
float $Med = na
float $Sd = na
if {'mIni >= 570 and mIni < 960' if ancla else 'true'}
    float $X = hlc3 - $Base
    float $W = volume > 0 ? volume : 1.0
    $Pv += $X * $W
    $P2 += $X * $X * $W
    $V += $W
    float $M = $Pv / $V
    $Med := $Base + $M
    $Sd := math.sqrt(math.max($P2 / $V - $M * $M, 0.0))""", n))
    return n


def delta(t):
    n = "dt"
    t.avisar("El delta se aproxima con las velas de 1 minuto, igual que en el minero. TradingView solo da unas 100.000 velas de 1 minuto: "
             "las señales aparecen en las últimas 70 sesiones, más o menos, y en vivo. Antes de eso el gráfico no muestra operaciones.")
    t._bloque(n, """// Delta aproximado: el volumen de cada vela de 1 minuto, con el signo de esa vela
[dtO, dtC, dtV] = request.security_lower_tf(syminfo.tickerid, "1", [open, close, volume])
float dtVal = na
float dtPrevio = close[1]
int dtN = array.size(dtC)
if dtN > 0
    float dtSuma = 0.0
    float dtTot = 0.0
    float dtAnt = nz(dtPrevio, array.get(dtO, 0))
    for j = 0 to dtN - 1
        float dtCj = array.get(dtC, j)
        float dtOj = array.get(dtO, j)
        float dtVj = array.get(dtV, j)
        dtSuma += (dtCj > dtOj ? 1 : dtCj < dtOj ? -1 : dtCj > dtAnt ? 1 : dtCj < dtAnt ? -1 : 0) * dtVj
        dtTot += dtVj
        dtAnt := dtCj
    dtVal := dtTot > 0 ? dtSuma / dtTot : 0.0""")
    return "dtVal"


def vrel(t, n=20):
    m = t._ta(f"ta.sma(volume, {int(n)})")
    v = f"vr{int(n)}"
    t._bloque(v, f"float {v}Med = {m}[1]\nfloat {v} = {v}Med > 0 ? volume / {v}Med : 0.0")
    return v


def vww(t, p):
    q = dict(ancla=int(p.get("ancla", 0)), k=float(p.get("k", 1.0)), acc=int(p.get("acc", 3)), bal=int(p.get("bal", 6)), setups=int(p.get("setups", 15)),
             maxr=int(p.get("maxr", 9)), esp=int(p.get("esp", 3)), tol=float(p.get("tol", 0.0)), dmin=float(p.get("dmin", 0.0)),
             vmin=float(p.get("vmin", 0.0)), rc=float(p.get("rc", 4.5)))
    n = _id("vw", q); vs = vwap_sd(t, q["ancla"]); a = t.atr14()
    if n in t.hechos:
        return n
    dl = delta(t) if q["dmin"] > -1 else None      # con 0 también cuenta: el delta no puede ir en contra
    vr = vrel(t) if q["vmin"] > 0 else None
    filtro = (f" and $D * {dl} >= {_f(q['dmin'])}" if dl else "") + (f" and {vr} >= {_f(q['vmin'])}" if vr else "")
    t._bloque(n, _txt(f"""// VWAP Wave: bandas del VWAP; descubrimiento de precio o balance, y prueba del nivel
float $Med = §vsMed
float $Sd = §vsSd
float $Atr = §a
var int $Est = 0
var int $Previo = 0
var int $Cu = 0
var int $Cd = 0
var int $Ci = 0
var array<int> $Viva = array.new<int>(3, 0)
var array<int> $Num = array.new<int>(3, 0)
var array<int> $Ult = array.new<int>(3, 0)
var array<int> $Lejos = array.new<int>(3, 1)
var array<float> $Ext = array.new<float>(3, 0.0)
int $Sig = 0
float $St = na
float $Tg = na
if nuevoDia
    $Est := 0
    $Previo := 0
    $Cu := 0
    $Cd := 0
    $Ci := 0
    array.fill($Viva, 0)
    array.fill($Num, 0)
    array.fill($Lejos, 1)
if not na($Med) and not na($Atr) and $Sd > 0
    float $Up = $Med + §k * $Sd
    float $Dn = $Med - §k * $Sd
    int $Antes = $Est
    $Cu := close > $Up ? $Cu + 1 : 0
    $Cd := close < $Dn ? $Cd + 1 : 0
    $Ci := close <= $Up and close >= $Dn ? $Ci + 1 : 0
    if $Cu >= §acc and $Est != 1
        $Est := 1
    else if $Cd >= §acc and $Est != -1
        $Est := -1
    else if $Ci >= §bal and $Est != 2
        $Previo := $Est
        $Est := 2
    if $Est != $Antes
        array.fill($Viva, 0)
        array.set($Num, 0, 0)
        array.set($Num, 1, 0)
        array.set($Lejos, 0, 0)
        array.set($Lejos, 1, 0)
        if $Est != 2
            $Previo := 0
            array.set($Num, 2, 0)
            array.set($Lejos, 2, 1)
    float $T = §tol * $Atr
    for j = 0 to 2
        // $D: +1 si la prueba del nivel busca compra, -1 venta, 0 no se opera ahora
        int $D = 0
        int $Bit = 0
        float $Niv = j == 0 ? $Up : j == 1 ? $Dn : $Med
        if j < 2
            int $Lj = j == 0 ? 1 : -1
            if $Est == $Lj
                $D := $Lj
                $Bit := 1
            else if $Est == 2
                $D := -$Lj
                $Bit := $Previo == $Lj and array.get($Num, j) <= 1 ? 8 : 2
        else
            $D := $Est == 2 ? $Previo : $Est
            $Bit := 4
        if $D == 0
            array.set($Viva, j, 0)
        else
            bool $Toca = $D > 0 ? low <= $Niv + $T : high >= $Niv - $T
            if $Toca
                if array.get($Viva, j) == 0 and array.get($Lejos, j) == 1
                    array.set($Viva, j, 1)
                    array.set($Num, j, array.get($Num, j) + 1)
                    array.set($Ext, j, $D > 0 ? low : high)
                    if j < 2 and $Est == 2
                        $Bit := $Previo == (j == 0 ? 1 : -1) and array.get($Num, j) <= 1 ? 8 : 2
                array.set($Ult, j, bar_index)
                array.set($Lejos, j, 0)
            else
                array.set($Lejos, j, 1)
            if array.get($Viva, j) == 1
                array.set($Ext, j, $D > 0 ? math.min(array.get($Ext, j), low) : math.max(array.get($Ext, j), high))
                if bar_index - array.get($Ult, j) > §esp
                    array.set($Viva, j, 0)
                else if §permite and array.get($Num, j) <= §maxr
                    if $D * (close - $Niv) > 0 and $D * (close - open) > 0{filtro}
                        array.set($Viva, j, 0)
                        if $Sig == 0
                            $Sig := $D
                            $St := array.get($Ext, j)
                            $Tg := $Bit == 1 ? close + $D * §rc * ($D * (close - $St)) : $Bit == 4 ? ($D > 0 ? $Up : $Dn) : $Med""",
                   n, vs=vs, a=a, k=_f(q["k"]), acc=q["acc"], bal=q["bal"], tol=_f(q["tol"]), esp=q["esp"], maxr=q["maxr"], rc=_f(q["rc"]),
                   permite="(" + (" or ".join(f"$Bit == {b}" for b in (1, 2, 4, 8) if q["setups"] & b) or "false") + ")"))
    return n


# ---------------------------------------------------------------- probabilidades del día (250 días de historia por hora)
CIFRAS = "0123456789abcdefghij"
SES_VISIBLES = 60        # sesiones con señal en el gráfico al generar el script
SES_PREVIAS = 25         # antes de esas, las que el gráfico necesita para el rango típico


def _dias_prob(sym, tf, p, rev, visibles):
    """Una fila por sesión: [sesión, 24 códigos]. Código = cubo*4 + (se cumplió: máximo hecho o nivel tocado)*2 + mínimo hecho;
    -1 sin dato. Es lo mismo que guardan _prob_extremo y _revisita."""
    import numpy as np
    from .data.store import barras
    from .indicators import Indicadores, _cubo_pct, _cubo_dist
    b = barras(sym, tf); ind = Indicadores(b)
    dh, dl, rt = (ind.get(x, look=20) for x in ("dia_h", "dia_l", "rango_tip"))
    rel = ((b.mod.astype(int) - 1080) % 1440) // 60
    cambio = np.flatnonzero(np.r_[True, b.tday[1:] != b.tday[:-1]]); fin = np.r_[cambio[1:], len(b)]
    k0 = max(0, len(cambio) - int(p["look"]) - visibles - 5)
    lvl = ind.get(p["nivel"]) if rev else None
    out = []
    for a, z in list(zip(cambio, fin))[k0:]:
        c = np.full(24, -1); A = np.full(24, np.nan); B = np.full(24, np.nan); tocado = False
        for i in range(a, z):
            if not rt[i] > 0 or (rev and np.isnan(lvl[i])):
                continue
            h = rel[i]
            if not rev:
                c[h] = _cubo_pct(100.0 * (dh[i] - dl[i]) / rt[i]); A[h] = dh[i]; B[h] = dl[i]
            elif (b.h[i] >= lvl[i]) if p["arriba"] else (b.l[i] <= lvl[i]):
                tocado = True; c[h] = -1
            elif not tocado:
                c[h] = _cubo_dist(abs(lvl[i] - b.c[i]) / rt[i] if (lvl[i] - b.c[i]) * (1 if p["arriba"] else -1) >= 0 else 0.0)
        if rev:
            cod = [-1 if x < 0 else x * 4 + 2 * tocado for x in c]
        else:
            cod = [-1 if x < 0 else x * 4 + 2 * (A[h] >= dh[z - 1]) + (B[h] <= dl[z - 1]) for h, x in enumerate(c)]
        out.append((int(b.tday[a]), [int(x) for x in cod]))
    return out


def prob(t, i, p):
    """p_max / p_min / rev_up / rev_dn. TradingView no carga 250 días de velas cortas: el script lleva escrito el resumen
    por hora de los días anteriores y sigue contando desde ahí con las velas del gráfico."""
    rev = i.startswith("rev")
    q = dict(look=int(p.get("look", 250)))
    if rev:
        q.update(nivel=p.get("nivel", "pdh" if i == "rev_up" else "pdl"), arriba=i == "rev_up")
    n = _id("pr", dict(q, rev=rev)); r = t.dia_rango(20)
    lv = t.expr({"i": q["nivel"]}) if rev else None
    if n in t.hechos:
        return n
    dias = _dias_prob(t.sym, t.tf, q, rev, t.ses_visibles)
    corte = max(len(dias) - t.ses_visibles, 0)
    d0 = dias[corte][0]; dmin = dias[max(corte - SES_PREVIAS, 0)][0]
    previos = dias[max(corte - q["look"], 0):corte]
    from .pine import _fecha
    t.caduca = True; t.desde = max(t.desde, d0)
    t.avisar(f"Usa probabilidades de los últimos {q['look']} días por hora, más historia de la que carga TradingView: el script las trae escritas y "
             f"da señales desde el {_fecha(d0)}. Cópialo de nuevo cada mes, para que el gráfico alcance a cubrir desde esa fecha.")
    trozos = [previos[k:k + 100] for k in range(0, len(previos), 100)]
    const = "\n".join(f'const string $T{k} = "' + "".join("." if c < 0 else CIFRAS[c] for _, f in tr for c in f) + '"' for k, tr in enumerate(trozos))
    carga = "\n".join(f"""    for j = 0 to {24 * len(tr) - 1}
        string $Ch = str.substring($T{k}, j, j + 1)
        array.set($H, {2400 * k} + j, $Ch == "." ? -1 : str.pos("{CIFRAS}", $Ch))""" for k, tr in enumerate(trozos))
    if rev:
        hoy = f"""if not na($Lv) and {r}Tip > 0
    int $Hr = int(((mIni - 1080 + 1440) % 1440) / 60)
    if {'high >= $Lv' if q['arriba'] else 'low <= $Lv'}
        $Toc := true
        array.set($C, $Hr, -1)
    else if not $Toc
        float $Ds = {'($Lv - close)' if q['arriba'] else '(close - $Lv)'} / {r}Tip
        int $Cb = $Ds < 0.15 ? 0 : $Ds < 0.3 ? 1 : $Ds < 0.6 ? 2 : $Ds < 1.0 ? 3 : 4"""
        fila = "$Cx * 4 + ($Toc ? 2 : 0)"; s = "        "; guarda = ""
    else:
        hoy = f"""if {r}Tip > 0
    int $Hr = int(((mIni - 1080 + 1440) % 1440) / 60)
    float $Pc = 100.0 * ({r}Hh - {r}Ll) / {r}Tip
    int $Cb = $Pc < 50 ? 0 : $Pc < 80 ? 1 : $Pc < 110 ? 2 : 3"""
        fila = "$Cx * 4 + (array.get($A, j) >= $Fh ? 2 : 0) + (array.get($B, j) <= $Fl ? 1 : 0)"; s = "    "
        guarda = f"\n{s}array.set($A, $Hr, {r}Hh)\n{s}array.set($B, $Hr, {r}Ll)"
    cuenta = lambda filtro, sg: f"""{sg}for j = 0 to $Lleno - 1
{sg}    int $V = array.get($H, j * 24 + $Hr)
{sg}    if {filtro}
{sg}        $Tot += 1
{sg}        $Mx += int($V / 2) % 2
{sg}        $Mn += $V % 2"""
    amplia = "" if rev else f"""
{s}    if $Tot < 8
{s}        $Tot := 0
{s}        $Mx := 0
{s}        $Mn := 0
{cuenta('$V >= 0', s + '        ')}"""
    t._bloque(n, _txt(f"""// Probabilidades por hora, medidas en los §look días anteriores (resumen escrito por el minero hasta el día anterior a §d0)
const int $D0 = §d0
{const}
var array<int> $H = array.new<int>(§look * 24, -1)
var int $Pos = {len(previos)}
var int $Lleno = {len(previos)}
var array<int> $C = array.new<int>(24, -1)
var array<float> $A = array.new<float>(24, na)
var array<float> $B = array.new<float>(24, na)
var bool $Toc = false
var float $Fh = na
var float $Fl = na
var int $Prev = 0
var bool $Ok = false
{'float $Lv = ' + lv if rev else '// máximo y mínimo del día ya hechos'}
if bar_index == 0
    $Ok := diaNum <= {dmin}
{carga}
if nuevoDia
    if $Prev >= $D0
        for j = 0 to 23
            int $Cx = array.get($C, j)
            array.set($H, ($Pos % §look) * 24 + j, $Cx < 0 ? -1 : {fila})
        $Pos += 1
        $Lleno := math.min($Lleno + 1, §look)
    array.fill($C, -1)
    $Toc := false
$Prev := diaNum
$Fh := {r}Hh
$Fl := {r}Ll
float $Max = na
float $Min = na
{hoy}
{s}array.set($C, $Hr, $Cb){guarda}
{s}if $Ok and diaNum >= $D0 and $Lleno >= 30
{s}    int $Tot = 0
{s}    int $Mx = 0
{s}    int $Mn = 0
{cuenta('$V >= 0 and int($V / 4) == $Cb', s + '    ')}{amplia}
{s}    if $Tot >= 8
{s}        $Max := $Mx / float($Tot)
{s}        $Min := $Mn / float($Tot)
var table $Tb = table.new(position.bottom_center, 1, 1)
if barstate.islast and not $Ok
    table.cell($Tb, 0, 0, "El gráfico no tiene historia suficiente para esta estrategia: copia de nuevo el script desde el panel.", text_color = color.white, bgcolor = color.new(color.orange, 20), text_size = size.small)""",
                   n, look=q["look"], d0=d0))
    return n
