import { memo, useMemo, useRef, useState } from "react";
import { useAncho } from "../lib/datos";
import { fecha, num, usd } from "../lib/fmt";
import { Elegir } from "./piezas";

export const esc = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
export function cortes(a, b, n) {
  const p = 10 ** Math.floor(Math.log10((b - a) / n || 1)), r = (b - a) / n / p;
  const s = p * (r >= 7 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1), o = [];
  for (let v = Math.ceil(a / s) * s; v <= b + s * 1e-6; v += s) o.push(Math.abs(v) < s * 1e-6 ? 0 : v);
  return o;
}
export const cortoUsd = (v) => (Math.abs(v) >= 1000 ? `${v < 0 ? "−" : ""}$${num(Math.abs(v) / 1000, Math.abs(v) % 1000 ? 1 : 0)} k` : usd(v));

// El mínimo y el máximo de cada 2 píxeles: se ve igual que con los 2.486 puntos y pesa diez veces menos
function trazo(v, a, b, x, y, ancho) {
  const n = b - a + 1, caben = Math.max(2, Math.floor(ancho / 2));
  let d = `M${x(a).toFixed(1)} ${y(v[a]).toFixed(1)}`;
  if (n <= caben * 2) { for (let i = a + 1; i <= b; i++) d += `L${x(i).toFixed(1)} ${y(v[i]).toFixed(1)}`; return d; }
  for (let k = 0; k < caben; k++) {
    const i0 = a + Math.floor((k * n) / caben), i1 = a + Math.floor(((k + 1) * n) / caben);
    let lo = i0, hi = i0;
    for (let i = i0; i < i1; i++) { if (v[i] < v[lo]) lo = i; if (v[i] > v[hi]) hi = i; }
    [Math.min(lo, hi), Math.max(lo, hi)].forEach((i) => { d += `L${x(i).toFixed(1)} ${y(v[i]).toFixed(1)}`; });
  }
  return `${d}L${x(b).toFixed(1)} ${y(v[b]).toFixed(1)}`;
}

// La línea se enciende según cuánto se le puede creer a cada tramo
const TRAMO = { IS: ["Diseñada", "var(--t1)", "con estos años se creó"], OOS: ["Comprobada", "var(--t2)", "años para comprobarla"], CIEGO: ["Nunca vista", "var(--t3)", "años que no se usaron para crearla"], PAPEL: ["En papel", "var(--vivo)", "simulada en vivo, día a día"] };
const RANGOS = [["todo", "Todo"], ["3a", "3 años"], ["1a", "1 año"], ["papel", "Papel"]];

/* La curva de dinero: el número grande sigue al dedo. Nada se vuelve a dibujar al moverlo. */
export const CurvaViva = memo(function CurvaViva({ fechas, equity, periodos, papel, alta, alto = 340, inicio = "todo", cabeza }) {
  const [ref, w] = useAncho();
  const [ran, setRan] = useState(inicio);
  const hayPapel = papel?.length > 1;
  const r = ran === "papel" && !hayPapel ? "todo" : ran;
  const m = { l: 0, r: 54, t: 30, b: 24 }, hc = 58;
  const c = useMemo(() => {
    if (r === "papel") {
      let s = 0;
      const v = [0, ...papel.map((p) => (s += p.pnl))], f = [papel[0].t, ...papel.map((p) => p.t)];
      return { f, v, tr: [["PAPEL", 0, v.length - 1]], g: papel.map((p, i) => [i + 1, p.pnl]).filter((q) => q[1]) };
    }
    const n = fechas.length, i0 = r === "todo" ? 0 : Math.max(0, n - (r === "1a" ? 252 : 756)), b = i0 ? equity[i0 - 1] : 0;
    const f = fechas.slice(i0), v = equity.slice(i0).map((q) => q - b), ip = hayPapel ? f.findIndex((t) => t >= alta) : -1, fin = ip > 0 ? ip : v.length - 1;
    const tr = Object.entries(periodos).map(([k, [a, z]]) => { const i = f.findIndex((t) => t >= a); let j = f.findIndex((t) => t > z); if (j < 0) j = f.length - 1; return [k, i, Math.min(j, fin)]; }).filter(([, i, j]) => i >= 0 && j > i);
    if (ip > 0) tr.push(["PAPEL", ip, v.length - 1]);
    return { f, v, tr };
  }, [fechas, equity, periodos, papel, alta, r]);
  const n = c.v.length;
  const dd = useMemo(() => { let mx = 0; return c.v.map((v) => { mx = Math.max(mx, v); return v - mx; }); }, [c]);
  const h = alto - hc;
  const g = useMemo(() => {
    if (!w) return null;
    let lo = 0, hi = 1, pi = 0;
    c.v.forEach((v, i) => { if (v < lo) lo = v; if (v > hi) hi = v; if (dd[i] < dd[pi]) pi = i; });
    const x = esc(0, n - 1, m.l, w - m.r), y = esc(lo, hi, h - m.b, m.t), yd = esc(0, Math.min(dd[pi], -1), h + 8, alto - 6);
    const anios = [];
    if (r === "papel" || r === "1a") { let u = 0; c.f.forEach((t, i) => { const q = Math.floor(t / 100); if (i && q !== u) anios.push([i, fecha(q * 100 + 1, false).split(" ")[1]]); u = q; }); }
    else c.f.forEach((t, i) => { const a = Math.floor(t / 10000); if (i && a !== Math.floor(c.f[i - 1] / 10000)) anios.push([i, a]); });
    const cada = Math.ceil((anios.length * 46) / (w - m.r)) || 1;
    return { x, y, yd, pi, ejes: cortes(lo, hi, h > 220 ? 5 : 3), anios: anios.filter((_, i) => i % cada === 0),
      l: c.tr.map(([k, a, b]) => [k, trazo(c.v, a, b, x, y, x(b) - x(a)), x(a), x(b)]),
      area: `${trazo(c.v, 0, n - 1, x, y, w - m.r)}L${x(n - 1)} ${y(lo)}L${x(0)} ${y(lo)}z`, cd: `${trazo(dd, 0, n - 1, x, yd, w - m.r)}L${x(n - 1)} ${yd(0)}L${x(0)} ${yd(0)}z` };
  }, [c, dd, w, alto]);

  const R = { v: useRef(null), s: useRef(null), g: useRef(null), p: useRef(null) };
  const reposo = r === "papel" ? `en papel desde el ${fecha(c.f[0])}` : r === "todo" ? `simulado desde ${Math.floor(c.f[0] / 10000)}, con 1 micro` : `simulado en ${r === "1a" ? "el último año" : "los últimos 3 años"}, con 1 micro`;
  const mover = (e) => {
    if (!g) return;
    const q = e.currentTarget.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - q.left) / (w - m.r)) * (n - 1))));
    const k = [...c.tr].reverse().find(([, a]) => i >= a)?.[0] || "IS";
    R.v.current.textContent = usd(c.v[i], { signo: true });
    R.s.current.textContent = `${fecha(c.f[i])} · ${TRAMO[k][0].toLowerCase()}${dd[i] < 0 ? ` · ${usd(dd[i])} desde su máximo` : " · en su máximo"}`;
    R.g.current.style.cssText = `opacity:1;transform:translateX(${g.x(i)}px)`;
    R.p.current.style.cssText = `opacity:1;transform:translate(${g.x(i)}px,${g.y(c.v[i])}px);background:${TRAMO[k][1]}`;
  };
  const salir = () => { R.v.current.textContent = usd(c.v[n - 1], { signo: true }); R.s.current.textContent = reposo; R.g.current.style.opacity = 0; R.p.current.style.opacity = 0; };
  const ult = c.tr.at(-1)?.[0] || "CIEGO";
  return (
    <div className="viva">
      <div className="viva-c">
        <div>{cabeza}<b className="viva-v" ref={R.v}>{usd(c.v[n - 1], { signo: true })}</b><span className="viva-s" ref={R.s}>{reposo}</span></div>
        <Elegir etiqueta="Periodo" valor={r} onChange={setRan} opciones={RANGOS.filter(([k]) => k !== "papel" || hayPapel)} />
      </div>
      <div ref={ref} className="graf" style={{ height: alto }} onPointerMove={mover} onPointerDown={mover} onPointerLeave={salir}>
        {g && (
          <svg width={w} height={alto} role="img" aria-label={`Dinero acumulado: ${usd(c.v[n - 1], { signo: true })}, ${reposo}. Peor caída ${usd(dd[g.pi])}`}>
            {g.ejes.map((v) => <g key={v}><path d={`M0 ${g.y(v)}H${w - m.r}`} className={v === 0 ? "cero" : "eje"} />{(ult !== "PAPEL" || r === "papel" || Math.abs(g.y(v) - g.y(c.v[n - 1])) > 13) && <text x={w - m.r + 8} y={g.y(v) + 4}>{cortoUsd(v)}</text>}</g>)}
            {g.anios.map(([i, a]) => <text key={`${i}`} x={Math.min(g.x(i), w - m.r - 26)} y={h - 5}>{a}</text>)}
            {g.l.map(([k, , a, b], i) => { const cabe = (k === "CIEGO" ? w - m.r : b) - a > 70; return k !== "PAPEL" && r !== "papel" && <g key={k}>{i > 0 && <path d={`M${a} ${cabe ? 8 : m.t}V${h - m.b}`} className="linde" />}{cabe && <text x={a + (i ? 7 : 0)} y={18} className="tramo" style={{ fill: k === "IS" ? "var(--gris)" : TRAMO[k][1] }}>{TRAMO[k][0]}</text>}</g>; })}
            <g key={r + c.f.length + c.v[n - 1]} className="descubre">
              <path d={g.area} className="area" />
              {g.l.map(([k, d]) => <path key={k} d={d} fill="none" stroke={TRAMO[k][1]} strokeWidth={k === "PAPEL" ? 2.8 : 2} strokeLinejoin="round" strokeLinecap="round" />)}
              {c.g && w > 0 && c.g.map(([i, p]) => <circle key={i} cx={g.x(i)} cy={g.y(c.v[i])} r="3.4" fill={p > 0 ? "var(--sube)" : "var(--siena)"} stroke="var(--papel)" strokeWidth="1.5" />)}
              <path d={g.cd} className="caida" />
            </g>
            <circle cx={g.x(n - 1)} cy={g.y(c.v[n - 1])} r="5" fill={TRAMO[ult][1]} stroke="var(--papel)" strokeWidth="2" />
            {ult === "PAPEL" && r !== "papel" && <text x={w - m.r + 8} y={g.y(c.v[n - 1]) + 4} className="tramo" style={{ fill: "var(--vivo)" }}>Papel</text>}
            <text x={g.x(g.pi) > (w - m.r) / 2 ? g.x(g.pi) - 8 : g.x(g.pi) + 8} y={alto - 8} textAnchor={g.x(g.pi) > (w - m.r) / 2 ? "end" : "start"} className="tramo" style={{ fill: "var(--siena)" }}>Peor caída {usd(dd[g.pi])}</text>
          </svg>
        )}
        <i className="guia" ref={R.g} /><i className="punto" ref={R.p} />
      </div>
    </div>
  );
});

/* Minicurva para las listas: gris la historia, encendido lo que lleva en papel */
export const Mini = memo(function Mini({ x, w = 76, h = 28 }) {
  if (!x.q) return null;
  const [v, ip] = x.q, lo = Math.min(...v), hi = Math.max(...v), X = esc(0, v.length - 1, 1, w - 4), Y = esc(lo, hi, h - 3, 3);
  const l = (a, b) => v.slice(a, b + 1).map((q, i) => `${i ? "L" : "M"}${X(a + i).toFixed(1)} ${Y(q).toFixed(1)}`).join("");
  const color = x.g === "alerta" ? "var(--siena)" : "var(--vivo)", n = v.length - 1;
  return <svg className="mini" width={w} height={h} aria-hidden="true"><path d={l(0, ip)} stroke="var(--t2)" /><path d={l(ip, n)} stroke={color} strokeWidth="2.2" /><circle cx={X(n)} cy={Y(v[n])} r="2.4" fill={color} /></svg>;
});
