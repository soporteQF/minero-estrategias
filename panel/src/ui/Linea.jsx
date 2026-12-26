import { memo, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useAncho } from "../lib/datos";
import { anima } from "../lib/motor";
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

// La línea se enciende según cuánto se le puede creer a cada tramo; el papel va en verde
const TRAMO = { IS: ["Diseñada", "var(--t1)"], OOS: ["Comprobada", "var(--t2)"], CIEGO: ["Nunca vista", "var(--t3)"], PAPEL: ["En papel", "var(--vivo)"] };
const RANGOS = [["todo", "Todo"], ["3a", "3 años"], ["1a", "1 año"], ["papel", "Papel"]];
const M = { l: 14, r: 56, t: 34, b: 24 }, HC = 58;
// en velas, cada una junta un tramo de días: abre donde cerró la anterior
const JUNTA = { todo: [(t) => Math.floor(t / 100), "un mes"], "3a": [(t, i) => Math.floor(i / 10), "dos semanas"], "1a": [(t, i) => Math.floor(i / 5), "una semana"], papel: [(t, i) => i, "un día"] };
let gusto = null; // línea o velas: lo que eligió se mantiene al cambiar de estrategia

/* La curva de dinero: se dibuja al abrir, el número grande cuenta con ella y luego sigue al dedo.
   Mientras corre solo se mueven un recorte y un punto; React no vuelve a dibujar nada. */
export const CurvaViva = memo(function CurvaViva({ fechas, equity, periodos, papel, alta, alto = 340, inicio = "todo", cabeza }) {
  const [ref, w] = useAncho();
  const [ran, setRan] = useState(inicio), [tipo, setTipo] = useState(gusto);
  const id = useId().replace(/\W/g, "");
  const hayPapel = papel?.length > 1;
  const r = ran === "papel" && !hayPapel ? "todo" : ran, enVelas = (tipo || (r === "papel" ? "velas" : "linea")) === "velas";
  const c = useMemo(() => {
    if (r === "papel") {
      let s = 0;
      const v = [0, ...papel.map((p) => (s += p.pnl))], f = [papel[0].t, ...papel.map((p) => p.t)];
      return { f, v, tr: [["PAPEL", 0, v.length - 1]] };
    }
    const n = fechas.length, i0 = r === "todo" ? 0 : Math.max(0, n - (r === "1a" ? 252 : 756)), b = i0 ? equity[i0 - 1] : 0;
    const f = fechas.slice(i0), v = equity.slice(i0).map((q) => q - b), ip = hayPapel ? f.findIndex((t) => t >= alta) : -1, fin = ip > 0 ? ip : v.length - 1;
    const tr = Object.entries(periodos).map(([k, [a, z]]) => { const i = f.findIndex((t) => t >= a); let j = f.findIndex((t) => t > z); if (j < 0) j = f.length - 1; return [k, i, Math.min(j, fin)]; }).filter(([, i, j]) => i >= 0 && j > i);
    if (ip > 0) tr.push(["PAPEL", ip, v.length - 1]);
    return { f, v, tr };
  }, [fechas, equity, periodos, papel, alta, r]);
  const n = c.v.length;
  const dd = useMemo(() => { let mx = 0; return c.v.map((v) => { mx = Math.max(mx, v); return v - mx; }); }, [c]);
  const h = alto - HC;
  const g = useMemo(() => {
    if (!w) return null;
    let lo = 0, hi = 1, pi = 0;
    c.v.forEach((v, i) => { if (v < lo) lo = v; if (v > hi) hi = v; if (dd[i] < dd[pi]) pi = i; });
    const x = esc(0, n - 1, M.l, w - M.r), y = esc(lo, hi, h - M.b, M.t), yd = esc(0, Math.min(dd[pi], -1), h + 8, alto - 8);
    const anios = [];
    if (r === "papel" || r === "1a") { let u = 0; c.f.forEach((t, i) => { const q = Math.floor(t / 100); if (i && q !== u) anios.push([i, fecha(q * 100 + 1, false).split(" ")[1]]); u = q; }); }
    else c.f.forEach((t, i) => { const a = Math.floor(t / 10000); if (i && a !== Math.floor(c.f[i - 1] / 10000)) anios.push([i, a]); });
    const cada = Math.ceil((anios.length * 46) / (w - M.r)) || 1, ancho = w - M.r - M.l;
    const o = { x, y, yd, pi, ejes: cortes(lo, hi, h > 220 ? 5 : 3), anios: anios.filter((_, i) => i % cada === 0),
      tr: c.tr.map(([k, a, b]) => [k, x(a), x(b)]), cd: `${trazo(dd, 0, n - 1, x, yd, ancho)}L${x(n - 1)} ${yd(0)}L${x(0)} ${yd(0)}z` };
    if (enVelas) {
      const ks = []; let ant = null, prev = 0;
      const clave = JUNTA[r][0];
      c.v.forEach((v, i) => { const q = clave(c.f[i], i); if (q !== ant) { ks.push([i, i, prev, Math.max(prev, v), Math.min(prev, v), v]); ant = q; } else { const z = ks.at(-1); z[1] = i; z[3] = Math.max(z[3], v); z[4] = Math.min(z[4], v); z[5] = v; } prev = v; });
      const an = Math.max(1.6, Math.min(11, (ancho / ks.length) * 0.66));
      const d = { m: "", sube: "", baja: "" };
      ks.forEach(([a, b, ab, mx, mi, ci]) => {
        const cx = x((a + b) / 2), yy = y(Math.max(ab, ci)), al = Math.max(1, Math.abs(y(ab) - y(ci)));
        d.m += `M${cx.toFixed(1)} ${y(mx).toFixed(1)}V${y(mi).toFixed(1)}`;
        d[ci >= ab ? "sube" : "baja"] += `M${(cx - an / 2).toFixed(1)} ${yy.toFixed(1)}h${an.toFixed(1)}v${al.toFixed(1)}h-${an.toFixed(1)}z`;
      });
      o.velas = d;
    } else {
      o.l = c.tr.map(([k, a, b]) => { const d = trazo(c.v, a, b, x, y, x(b) - x(a)); return [k, d, `${d}L${x(b).toFixed(1)} ${h - M.b}L${x(a).toFixed(1)} ${h - M.b}z`]; });
    }
    return o;
  }, [c, dd, w, alto, enVelas]);

  const R = { v: useRef(null), s: useRef(null), g: useRef(null), p: useRef(null), rec: useRef(null), fin: useRef(null) };
  const parar = useRef(null), dicho = useRef(0);
  const reposo = r === "papel" ? `en papel desde el ${fecha(c.f[0])}` : r === "todo" ? `simulado desde ${Math.floor(c.f[0] / 10000)}, con 1 micro` : `simulado en ${r === "1a" ? "el último año" : "los últimos 3 años"}, con 1 micro`;
  const listo = !!g;
  useLayoutEffect(() => {
    if (!listo) return;
    const de = dicho.current, a = c.v[n - 1], anc = w - M.r - M.l;
    const pon = (k) => {
      const i = Math.round(k * (n - 1)), px = g.x(i), py = g.y(c.v[i]);
      R.rec.current.setAttribute("width", k === 1 ? w : M.l + anc * k);
      R.fin.current.style.transform = `translate(${px}px,${py}px)`;
      dicho.current = de + (a - de) * k;
      R.v.current.textContent = usd(Math.round(dicho.current), { signo: true });
    };
    R.fin.current.classList.remove("late");
    pon(0);
    parar.current = anima(850, pon, () => { parar.current = null; R.fin.current?.classList.add("late"); });
    return () => { parar.current?.(); };
  }, [g]);
  const terminar = () => {
    if (!parar.current) return;
    parar.current(); parar.current = null; dicho.current = c.v[n - 1];
    R.rec.current.setAttribute("width", w);
    R.fin.current.style.transform = `translate(${g.x(n - 1)}px,${g.y(c.v[n - 1])}px)`;
  };
  const mover = (e) => {
    if (!g) return;
    terminar();
    const q = e.currentTarget.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - q.left - M.l) / (w - M.r - M.l)) * (n - 1))));
    const k = [...c.tr].reverse().find(([, a]) => i >= a)?.[0] || "IS";
    R.v.current.textContent = usd(c.v[i], { signo: true });
    R.s.current.textContent = `${fecha(c.f[i])} · ${TRAMO[k][0].toLowerCase()}${dd[i] < 0 ? ` · ${usd(dd[i])} desde su máximo` : " · en su máximo"}`;
    R.g.current.style.cssText = `opacity:1;transform:translateX(${g.x(i)}px)`;
    R.p.current.style.cssText = `opacity:1;transform:translate(${g.x(i)}px,${g.y(c.v[i])}px);background:${TRAMO[k][1]}`;
  };
  const salir = () => { if (!g) return; terminar(); R.v.current.textContent = usd(c.v[n - 1], { signo: true }); R.s.current.textContent = reposo; R.g.current.style.opacity = 0; R.p.current.style.opacity = 0; };
  const ult = c.tr.at(-1)?.[0] || "CIEGO", izq = g && g.x(g.pi) > (w - M.r) / 2;
  return (
    <div className="viva">
      <div className="viva-c">
        <div className="viva-n">{cabeza}<b className={`viva-v ${c.v[n - 1] < 0 ? "pierde-t" : ""}`} ref={R.v}>{usd(c.v[n - 1], { signo: true })}</b><span className="viva-s" ref={R.s}>{reposo}</span></div>
        <div className="viva-m">
          <Elegir etiqueta="Periodo" valor={r} onChange={setRan} opciones={RANGOS.filter(([k]) => k !== "papel" || hayPapel)} />
          <Elegir etiqueta="Dibujo" valor={enVelas ? "velas" : "linea"} onChange={(q) => { gusto = q; setTipo(q); }} opciones={[["linea", <IconoLinea key="l" />], ["velas", <IconoVelas key="v" />]]} />
        </div>
      </div>
      <div ref={ref} className="graf pozo" style={{ height: alto }} onPointerMove={mover} onPointerDown={mover} onPointerLeave={salir}>
        {g && (
          <svg width={w} height={alto} role="img" aria-label={`Dinero acumulado: ${usd(c.v[n - 1], { signo: true })}, ${reposo}. Peor caída ${usd(dd[g.pi])}`}>
            <defs>
              <clipPath id={`${id}c`}><rect ref={R.rec} x="0" y="0" width={w} height={alto} /></clipPath>
              <linearGradient id={`${id}h`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".2" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
              <linearGradient id={`${id}p`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--vivo)" stopOpacity=".42" /><stop offset="1" stopColor="var(--vivo)" stopOpacity="0" /></linearGradient>
            </defs>
            {g.ejes.map((v) => <g key={v}><path d={`M0 ${g.y(v)}H${w - M.r}`} className={v === 0 ? "cero" : "eje"} />{(ult !== "PAPEL" || r === "papel" || Math.abs(g.y(v) - g.y(c.v[n - 1])) > 13) && <text x={w - M.r + 10} y={g.y(v) + 4}>{cortoUsd(v)}</text>}</g>)}
            {g.anios.map(([i, a]) => <text key={`${i}`} x={Math.min(g.x(i), w - M.r - 26)} y={h - 5}>{a}</text>)}
            {g.tr.map(([k, a, b], i) => { const cabe = (k === "CIEGO" ? w - M.r : b) - a > 70; return k !== "PAPEL" && r !== "papel" && <g key={k}>{i > 0 && <path d={`M${a} ${cabe ? 10 : M.t}V${h - M.b}`} className="linde" />}{cabe && <text x={a + (i ? 8 : 0)} y={21} className="tramo" style={{ fill: k === "IS" ? "var(--gris)" : TRAMO[k][1] }}>{TRAMO[k][0]}</text>}</g>; })}
            <g clipPath={`url(#${id}c)`}>
              {g.l?.map(([k, , d]) => <path key={k} d={d} fill={`url(#${id}${k === "PAPEL" ? "p" : "h"})`} />)}
              {g.l?.map(([k, d]) => <g key={k} fill="none" stroke={TRAMO[k][1]} strokeLinejoin="round" strokeLinecap="round"><path d={d} strokeWidth="8" opacity=".1" /><path d={d} strokeWidth={k === "PAPEL" ? 2.8 : 2.1} /></g>)}
              {g.velas && <><path d={g.velas.m} stroke="var(--mecha)" fill="none" /><path d={g.velas.sube} fill="var(--sube)" /><path d={g.velas.baja} fill="var(--baja)" /></>}
              <path d={g.cd} className="caida" />
            </g>
            {ult === "PAPEL" && r !== "papel" && <text x={w - M.r + 10} y={g.y(c.v[n - 1]) + 4} className="tramo" style={{ fill: "var(--vivo)" }}>Papel</text>}
            <text x={g.x(g.pi) + (izq ? -8 : 8)} y={alto - 9} textAnchor={izq ? "end" : "start"} className="tramo" style={{ fill: "var(--siena)" }}>Peor caída {usd(dd[g.pi])}</text>
          </svg>
        )}
        <i className="guia" ref={R.g} /><i className="punta" ref={R.fin} style={{ color: TRAMO[ult][1] }} /><i className="punto" ref={R.p} />
      </div>
      {enVelas && <p className="viva-k">Cada vela es {JUNTA[r][1]}: verde si ganó, blanca si perdió.</p>}
    </div>
  );
});
const IconoLinea = () => <svg width="20" height="20" viewBox="0 0 20 20" role="img" aria-label="Línea"><path d="M2 15l5-6 4 3 7-8" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" /></svg>;
const IconoVelas = () => <svg width="20" height="20" viewBox="0 0 20 20" role="img" aria-label="Velas"><path d="M5 3v14M14 2v14" stroke="currentColor" strokeWidth="1.4" /><path d="M2.5 7h5v7h-5zM11.5 5h5v7h-5z" fill="currentColor" /></svg>;

/* Minicurva para las listas: gris la historia, verde lo que lleva en papel.
   Las guardadas no tienen curva diaria: van sus tres tramos como tres velas. */
export const Mini = memo(function Mini({ x, w = 76, h = 28 }) {
  if (!x.q) {
    if (!x.y3) return null;
    let s = 0;
    const ks = x.y3.map((v, i) => { const a = s; s += (v || 0) * [5, 2, 3][i]; return [a, s]; }), t = ks.flat(), Y = esc(Math.min(...t), Math.max(...t), h - 3, 3), an = Math.min(12, w / 5);
    return <svg className="mini" width={w} height={h} aria-hidden="true">{ks.map(([a, b], i) => { const cx = w * (0.2 + i * 0.3), y1 = Y(Math.max(a, b)), al = Math.max(1.5, Math.abs(Y(a) - Y(b))); return <g key={i}><path d={`M${cx} ${y1 - 2}V${y1 + al + 2}`} stroke="var(--mecha)" /><rect x={cx - an / 2} y={y1} width={an} height={al} fill={b >= a ? "var(--sube)" : "var(--baja)"} /></g>; })}</svg>;
  }
  const [v, ip] = x.q, lo = Math.min(...v), hi = Math.max(...v), X = esc(0, v.length - 1, 1, w - 4), Y = esc(lo, hi, h - 3, 3);
  const l = (a, b) => v.slice(a, b + 1).map((q, i) => `${i ? "L" : "M"}${X(a + i).toFixed(1)} ${Y(q).toFixed(1)}`).join("");
  const color = x.g === "alerta" ? "var(--siena)" : "var(--vivo)", n = v.length - 1;
  return <svg className="mini" width={w} height={h} aria-hidden="true"><path d={`${l(0, n)}L${X(n)} ${h}L${X(0)} ${h}z`} className="mini-a" /><path d={l(0, ip)} stroke="var(--t2)" /><path d={l(ip, n)} stroke={color} strokeWidth="2.2" /><circle cx={X(n)} cy={Y(v[n])} r="2.4" fill={color} /></svg>;
});
