import { useMemo, useState, useId } from "react";
import { motion, AnimatePresence } from "motion/react";
import { scaleLinear } from "d3-scale";
import { line, area, curveMonotoneX } from "d3-shape";
import { bisectLeft } from "d3-array";
import { useTamano } from "../lib/hooks";
import { usd, fecha } from "../lib/fmt";
import { EASE } from "../ui/base";
import { useEnVista } from "../lib/vista";

const PER = [
  { k: "IS", t: "Entrenamiento", c: "rgba(139,155,255,0.055)", b: "rgba(139,155,255,0.55)" },
  { k: "OOS", t: "Fuera de muestra", c: "rgba(70,212,255,0.05)", b: "rgba(70,212,255,0.55)" },
  { k: "CIEGO", t: "Ciego", c: "rgba(180,140,255,0.06)", b: "rgba(180,140,255,0.6)" },
];

/**
 * Curva de capital con periodos sombreados, cruz con detalle, caída bajo el agua y dibujo animado.
 * series: [{ id, nombre, color, valores }] alineadas con fechas (acumulado en USD).
 */
export default function Equity({ fechas, series, periodos, papelDesde, desde = 0, alto = 320, conCaida = true, ancla = true }) {
  const [ref, { w }] = useTamano();
  const enVista = useEnVista();
  const uid = useId().replace(/:/g, "");
  const [hover, setHover] = useState(null);
  const altoDD = conCaida ? 84 : 0;
  const m = { t: 22, r: 64, b: 24, l: 8 };
  const H = alto;

  const datos = useMemo(() => {
    const i0 = Math.max(0, desde);
    const f = fechas.slice(i0);
    const ss = series.map((s) => {
      const base = ancla && i0 > 0 ? s.valores[i0 - 1] : 0;
      return { ...s, v: s.valores.slice(i0).map((x) => x - base) };
    });
    const prim = ss[0]?.v || [];
    let pico = 0;
    const dd = prim.map((x) => {
      pico = Math.max(pico, x);
      return x - pico;
    });
    return { f, ss, dd };
  }, [fechas, series, desde, ancla]);

  const n = datos.f.length;
  const iw = Math.max(10, w - m.l - m.r);
  const x = scaleLinear().domain([0, Math.max(1, n - 1)]).range([m.l, m.l + iw]);
  let lo = 0, hi = 0;
  datos.ss.forEach((s) => s.v.forEach((v) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
  const pad = (hi - lo) * 0.08 || 100;
  const y = scaleLinear().domain([lo - pad, hi + pad]).range([H - m.b, m.t]).nice();
  const ddMin = Math.min(-1, ...datos.dd);
  const yd = scaleLinear().domain([ddMin * 1.1, 0]).range([H + altoDD - 6, H + 26]);

  const gen = line().x((_, i) => x(i)).y((v) => y(v)).curve(curveMonotoneX);
  const genA = area().x((_, i) => x(i)).y0(H - m.b).y1((v) => y(v)).curve(curveMonotoneX);
  const genD = area().x((_, i) => x(i)).y0(yd(0)).y1((v) => yd(v)).curve(curveMonotoneX);

  // tramos de periodos
  const idx = (t) => bisectLeft(datos.f, t);
  const tramos = [];
  if (periodos) {
    PER.forEach((p) => {
      const r = periodos[p.k];
      if (!r) return;
      const a = idx(r[0]), b = Math.min(n - 1, idx(r[1] + 1) - 1);
      if (b > a) tramos.push({ ...p, a, b });
    });
  }
  const iPapel = papelDesde ? idx(papelDesde) : null;

  // marcas de años
  const anios = [];
  let ult = null;
  datos.f.forEach((t, i) => {
    const a = Math.floor(t / 10000);
    if (a !== ult) { anios.push({ i, a }); ult = a; }
  });
  const paso = Math.ceil(anios.length / Math.max(2, Math.floor(iw / 80)));
  const yTicks = y.ticks(5);
  const clave = `${desde}-${series.map((s) => s.id).join("|")}-${w > 0}`;

  const mover = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const mx = e.clientX - r.left;
    const i = Math.max(0, Math.min(n - 1, Math.round(x.invert(mx))));
    setHover({ i, px: x(i) });
  };

  const ultimo = datos.ss[0]?.v[n - 1];

  return (
    <div ref={ref} style={{ position: "relative", height: H + altoDD }}>
      {w > 0 && n > 1 && enVista && (
        <svg width={w} height={H + altoDD} onMouseMove={mover} onMouseLeave={() => setHover(null)} style={{ display: "block", overflow: "visible" }}>
          <defs>
            <linearGradient id={`ga${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={datos.ss[0].color} stopOpacity="0.32" />
              <stop offset="70%" stopColor={datos.ss[0].color} stopOpacity="0.04" />
              <stop offset="100%" stopColor={datos.ss[0].color} stopOpacity="0" />
            </linearGradient>
            <linearGradient id={`gd${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#ff5d73" stopOpacity="0.05" />
              <stop offset="100%" stopColor="#ff5d73" stopOpacity="0.45" />
            </linearGradient>
            <filter id={`gl${uid}`} x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="5" result="b" />
              <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
            <clipPath id={`cl${uid}`}><rect x={m.l} y={0} width={iw} height={H + altoDD} /></clipPath>
          </defs>

          {tramos.map((t, k) => (
            <motion.g key={t.k} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 + k * 0.12, duration: 0.8 }}>
              <rect x={x(t.a)} y={m.t - 6} width={x(t.b) - x(t.a)} height={H - m.t - m.b + 6} fill={t.c} />
              <line x1={x(t.a)} x2={x(t.b)} y1={m.t - 6} y2={m.t - 6} stroke={t.b} strokeWidth="1.5" />
              <text x={x(t.a) + 6} y={m.t + 8} style={{ fill: t.b, fontSize: 10, letterSpacing: "0.06em" }}>{t.t.toUpperCase()}</text>
            </motion.g>
          ))}
          {iPapel !== null && iPapel < n && (
            <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 }}>
              <rect x={x(iPapel)} y={m.t - 6} width={Math.max(2, x(n - 1) - x(iPapel))} height={H - m.t - m.b + 6} fill="rgba(46,230,166,0.07)" />
              <line x1={x(iPapel)} x2={x(iPapel)} y1={m.t - 6} y2={H - m.b} stroke="rgba(46,230,166,0.6)" strokeDasharray="3 3" />
              <text x={x(iPapel) - 6} y={m.t + 8} textAnchor="end" style={{ fill: "rgba(46,230,166,0.9)", fontSize: 10, letterSpacing: "0.06em" }}>EN PAPEL</text>
            </motion.g>
          )}

          <g className="eje">
            {yTicks.map((t) => (
              <g key={t}>
                <line x1={m.l} x2={m.l + iw} y1={y(t)} y2={y(t)} strokeDasharray={t === 0 ? "" : "2 4"} stroke={t === 0 ? "rgba(255,255,255,0.16)" : undefined} />
                <text x={m.l + iw + 10} y={y(t) + 3.5}>{usd(t)}</text>
              </g>
            ))}
            {anios.filter((_, k) => k % paso === 0).map((a) => (
              <text key={a.a} x={x(a.i)} y={H - 6} textAnchor="middle">{a.a}</text>
            ))}
          </g>

          <g clipPath={`url(#cl${uid})`}>
            <motion.path
              key={"a" + clave}
              d={genA(datos.ss[0].v)}
              fill={`url(#ga${uid})`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 1.4, delay: 0.5, ease: EASE }}
            />
            {datos.ss.map((s, k) => (
              <motion.path
                key={s.id + clave}
                d={gen(s.v)}
                fill="none"
                stroke={s.color}
                strokeWidth={k === 0 ? 2 : 1.4}
                strokeOpacity={k === 0 ? 1 : 0.85}
                strokeLinejoin="round"
                filter={k === 0 ? `url(#gl${uid})` : undefined}
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1.8, ease: EASE, delay: 0.1 + k * 0.15 }}
              />
            ))}
            {conCaida && (
              <>
                <line x1={m.l} x2={m.l + iw} y1={yd(0)} y2={yd(0)} stroke="rgba(255,255,255,0.08)" />
                <motion.path
                  key={"d" + clave}
                  d={genD(datos.dd)}
                  fill={`url(#gd${uid})`}
                  stroke="rgba(255,93,115,0.7)"
                  strokeWidth="1"
                  initial={{ opacity: 0, scaleY: 0 }}
                  animate={{ opacity: 1, scaleY: 1 }}
                  style={{ originY: `${yd(0)}px` }}
                  transition={{ duration: 1.2, delay: 0.9, ease: EASE }}
                />
              </>
            )}
          </g>
          {conCaida && (
            <text x={m.l + iw + 10} y={yd(ddMin) + 3}>{usd(ddMin)}</text>
          )}
          {conCaida && <text x={m.l + 2} y={H + 18} style={{ fill: "rgba(255,93,115,0.75)", fontSize: 10, letterSpacing: "0.06em" }}>CAÍDA DESDE EL MÁXIMO</text>}

          {/* punta viva */}
          <motion.g initial={{ opacity: 0, scale: 0 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 1.8, duration: 0.5 }} style={{ originX: `${x(n - 1)}px`, originY: `${y(ultimo)}px` }}>
            <circle cx={x(n - 1)} cy={y(ultimo)} r="10" fill={datos.ss[0].color} opacity="0.15">
              <animate attributeName="r" values="4;13;4" dur="2.4s" repeatCount="indefinite" />
              <animate attributeName="opacity" values="0.35;0;0.35" dur="2.4s" repeatCount="indefinite" />
            </circle>
            <circle cx={x(n - 1)} cy={y(ultimo)} r="3.5" fill={datos.ss[0].color} stroke="#05060a" strokeWidth="1.5" />
          </motion.g>

          {hover && (
            <g pointerEvents="none">
              <line x1={hover.px} x2={hover.px} y1={m.t - 6} y2={H + altoDD - 6} stroke="rgba(255,255,255,0.25)" strokeDasharray="2 3" />
              {datos.ss.map((s) => (
                <circle key={s.id} cx={hover.px} cy={y(s.v[hover.i])} r="4" fill={s.color} stroke="#05060a" strokeWidth="2" />
              ))}
              {conCaida && <circle cx={hover.px} cy={yd(datos.dd[hover.i])} r="3" fill="#ff5d73" stroke="#05060a" strokeWidth="1.5" />}
            </g>
          )}
        </svg>
      )}
      <AnimatePresence>
        {hover && (
          <motion.div
            className="tooltip"
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            style={{ left: Math.min(hover.px + 14, w - 200), top: 26 }}
          >
            <div className="t-f">{fecha(datos.f[hover.i])}</div>
            {datos.ss.map((s) => (
              <div className="t-r" key={s.id}>
                <span style={{ display: "flex", alignItems: "center", gap: 7 }}>
                  <i style={{ width: 8, height: 8, borderRadius: 3, background: s.color, display: "inline-block" }} />
                  <span className="muted">{s.nombre}</span>
                </span>
                <b className={`num ${s.v[hover.i] >= 0 ? "up" : "down"}`}>{usd(s.v[hover.i], { signo: true })}</b>
              </div>
            ))}
            {conCaida && (
              <div className="t-r">
                <span className="muted">Caída</span>
                <b className="num down">{usd(datos.dd[hover.i])}</b>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
