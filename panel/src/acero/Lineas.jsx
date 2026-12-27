import { useId, useMemo, useState } from "react";
import { useAncho } from "../lib/datos";
import { usd } from "../lib/fmt";

export const COLOR = ["var(--l0)", "var(--l1)", "var(--l2)", "var(--l3)"];
export const movil = () => innerWidth <= 760;
const f1 = (v) => v.toFixed(1);

/* Curva suave que nunca inventa picos: monótona entre puntos */
export function suave(P) {
  const n = P.length;
  if (n < 3) return P.map((p, i) => `${i ? "L" : "M"}${f1(p[0])} ${f1(p[1])}`).join("");
  const d = [], m = [];
  for (let i = 0; i < n - 1; i++) d[i] = (P[i + 1][1] - P[i][1]) / (P[i + 1][0] - P[i][0]);
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (2 * d[i - 1] * d[i]) / (d[i - 1] + d[i]);
  let s = `M${f1(P[0][0])} ${f1(P[0][1])}`;
  for (let i = 0; i < n - 1; i++) {
    const h = (P[i + 1][0] - P[i][0]) / 3;
    s += `C${f1(P[i][0] + h)} ${f1(P[i][1] + m[i] * h)} ${f1(P[i + 1][0] - h)} ${f1(P[i + 1][1] - m[i + 1] * h)} ${f1(P[i + 1][0])} ${f1(P[i + 1][1])}`;
  }
  return s;
}

/* Una o varias líneas en la misma escala. s: [{ v, c, w, area, inv, d }]; franja: [desde, texto]; caida: [desde, hasta, texto];
   ejeX: [[posición, texto]]; dice(i): lo que se lee al pasar el dedo o el ratón. Con «sola» va sin ejes */
export function Linea({ n, h = 300, s, etiqueta, ejeX = [], franja, caida, dice, sola, justa, tope = 1, arriba }) {
  const id = `a${useId().replace(/\W/g, "")}`, [ref, w] = useAncho(), [i, setI] = useState(null), [ancho, setAncho] = useState(0);
  const g = useMemo(() => {
    if (!w) return null;
    const chico = w < 520, L = sola ? 2 : chico ? 44 : 60, R = sola ? 8 : chico ? 10 : 16, T = arriba ?? (franja ? 26 : 12), B = sola ? 6 : 24;
    const todo = s.flatMap((k) => k.v), lo = Math.min(0, ...todo), hi = Math.max(...todo, tope);
    const paso = [25, 50, 100, 250, 500, 1e3, 2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2e5].find((p) => (hi - lo) / p <= (h < 230 ? 3 : 5)) || 5e5;
    const a = justa || sola || lo > -paso * 0.4 ? lo * 1.12 : Math.floor(lo / paso) * paso, b = hi > 1 ? hi * 1.05 : 0;
    const X = (q) => L + (q * (w - L - R)) / Math.max(1, n - 1), Y = (v) => T + ((b - v) / (b - a || 1)) * (h - T - B);
    const marcas = []; if (!sola) for (let v = Math.ceil(a / paso) * paso; v <= b; v += paso) marcas.push(v || 0);
    let ultimo = -99;
    const fechas = sola ? [] : ejeX.filter(([q, t]) => { const p = X(q), largo = String(t).length * 7; if (p < ultimo || p + largo * 0.7 > w) return false; ultimo = p + Math.max(chico ? 40 : 46, largo + 10); return true; });
    return { chico, L, R, T, B, X, Y, marcas, fechas, d: s.map((k) => suave(k.v.map((v, q) => [X(q), Y(v)]))) };
  }, [w, s, n, h, ejeX, franja, sola, justa, tope, arriba]);
  const eje = (v) => (g.chico && Math.abs(v) >= 1000 ? `${v < 0 ? "−" : ""}$${Math.abs(v / 1000)}k` : usd(v));
  const mueve = (e) => { const r = e.currentTarget.getBoundingClientRect(); setI(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - g.L) / (w - g.L - g.R)) * (n - 1))))); };
  const quieta = useMemo(() => {
    if (!g) return null;
    const { chico, L, R, T, B, X, Y } = g, fondo = h - B;
    const c = caida && { a: X(caida[0]), z: Math.max(X(caida[1]), X(caida[0]) + 8) }, izq = c && c.z > w - 190;
    return (
      <>
        <defs>{s.map((k, j) => k.area && <linearGradient key={j} id={`${id}${j}`} x1="0" x2="0" y1={k.inv ? 1 : 0} y2={k.inv ? 0 : 1}><stop offset="0" stopColor={k.c} stopOpacity=".42" /><stop offset="1" stopColor={k.c} stopOpacity=".02" /></linearGradient>)}</defs>
        {franja && <><rect x={X(franja[0])} y={T} width={Math.max(0, X(n - 1) - X(franja[0]))} height={fondo - T} fill="var(--ac)" opacity=".08" /><path d={`M${X(franja[0])} ${T}V${fondo}`} stroke="var(--ac)" opacity=".6" strokeDasharray="3 4" />
          <text x={chico || X(franja[0]) > w - 230 ? w - R : X(franja[0]) + 8} y={T - 9} textAnchor={chico || X(franja[0]) > w - 230 ? "end" : undefined}>{franja[1]}</text></>}
        {c && <><rect x={c.a} y={T} width={c.z - c.a} height={fondo - T} fill="var(--pe)" opacity=".22" />{!chico && <text x={izq ? c.a - 8 : c.z + 8} y={T + 16} textAnchor={izq ? "end" : undefined} className="f" style={{ fill: "var(--pe)" }}>{caida[2]}</text>}</>}
        {sola ? <path d={`M${L} ${Y(0)}H${w - R}`} stroke="var(--ln)" /> : g.marcas.map((v) => <g key={v}><path d={`M${L} ${Y(v)}H${w - R}`} stroke={v ? "var(--ln)" : "var(--tx2)"} opacity={v ? 0.7 : 1} /><text x={L - 9} y={Y(v) + 4} textAnchor="end">{eje(v)}</text></g>)}
        {g.fechas.map(([q, t]) => <text key={q} x={X(q)} y={h - 5}>{t}</text>)}
        {s.map((k, j) => k.area && <path key={j} d={`${g.d[j]}L${X(k.v.length - 1)} ${Y(0)}L${X(0)} ${Y(0)}Z`} fill={`url(#${id}${j})`} />)}
        {s.map((k, j) => <path key={j} d={g.d[j]} fill="none" stroke={k.c} strokeWidth={k.w || 2.6} strokeLinejoin="round" strokeLinecap="round" {...(k.d ? { strokeDasharray: k.d } : { pathLength: 1, className: "dr" })} />)}
        {s.map((k, j) => !k.d && !k.inv && <circle key={j} cx={X(k.v.length - 1)} cy={Y(k.v.at(-1))} r="4.5" fill={k.c} stroke="var(--pn)" strokeWidth="2" />)}
      </>
    );
  }, [g]); // eslint-disable-line
  const x = g && i != null ? g.X(Math.min(i, n - 1)) : 0;
  return (
    <div className="gr" ref={ref} style={{ minHeight: h, touchAction: "pan-y" }} {...(dice && g ? { onPointerMove: mueve, onPointerDown: mueve, onPointerLeave: () => setI(null) } : {})}>
      {g && <svg height={h} role="img" aria-label={etiqueta}>{quieta}
        {i != null && <g><path d={`M${x} ${g.T}V${h - g.B}`} stroke="var(--tx)" opacity=".7" />{s.map((k, j) => i < k.v.length && <circle key={j} r="5" cx={x} cy={g.Y(k.v[i])} fill={k.c} stroke="var(--tx)" strokeWidth="2" />)}</g>}
      </svg>}
      {i != null && g && <div className="tp" ref={(e) => { if (e && e.offsetWidth !== ancho) setAncho(e.offsetWidth); }} style={{ opacity: 1, top: g.T + 4, left: Math.max(0, x + 14 + ancho < w ? x + 14 : x - 14 - ancho) }}>{dice(i)}</div>}
    </div>
  );
}

/* Lo que se lee en una gráfica con varias líneas */
export const Varias = ({ t, filas }) => <><div>{t}</div>{filas.map(([q, v, c]) => <div key={q} className="una-l"><i style={{ background: c }} />{q} {usd(v, { signo: true })}</div>)}</>;

/* Una barra por año, con su cifra */
export function Barras({ v, t }) {
  const [ref, w] = useAncho(), h = movil() ? 150 : 230, hi = Math.max(...v, 0), lo = Math.min(...v, 0), T = 22, B = lo < 0 ? 44 : 26;
  const Y = (z) => T + ((hi - z) / (hi - lo || 1)) * (h - T - B), p = w / v.length, corto = p < 62;
  return (
    <div className="gr" ref={ref} style={{ minHeight: h }}>
      {w > 0 && <svg height={h} role="img" aria-label="Ganancia por año">
        {v.map((z, i) => <g key={t[i]}>
          <rect x={i * p + p * 0.14} y={Math.min(Y(0), Y(z))} width={p * 0.72} height={Math.max(2, Math.abs(Y(z) - Y(0)))} rx="2" fill={z < 0 ? "var(--pe)" : "var(--ga)"} />
          <text className="f" x={i * p + p / 2} y={z < 0 ? Y(z) + 15 : Y(z) - 7} textAnchor="middle">{corto ? `${z < 0 ? "−" : ""}${(Math.abs(z) / 1000).toFixed(1)}k` : usd(z)}</text>
          <text x={i * p + p / 2} y={h - 5} textAnchor="middle">{corto ? `’${String(t[i]).slice(2)}` : t[i]}</text>
        </g>)}
        <path d={`M0 ${Y(0)}H${w}`} stroke="var(--tx2)" />
      </svg>}
    </div>
  );
}

/* La curva chica de las listas, desde 2017 */
export function Mini({ c }) {
  const d = useMemo(() => {
    const v = c.map((q) => q[0]).filter((_, i) => i % 4 === 3), lo = Math.min(0, ...v), hi = Math.max(...v);
    return suave(v.map((q, i) => [2 + (i * 114) / (v.length - 1), 30 - ((q - lo) / (hi - lo || 1)) * 26]));
  }, [c]);
  return <span className="mi" role="img" aria-label="Dinero acumulado desde 2017"><svg viewBox="0 0 120 34" preserveAspectRatio="none"><path d={`${d}L116 32L2 32Z`} fill="var(--l0)" opacity=".16" /><path d={d} fill="none" stroke="var(--l0)" strokeWidth="2" vectorEffect="non-scaling-stroke" /></svg></span>;
}
