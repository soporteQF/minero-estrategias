import { useLayoutEffect, useMemo, useRef } from "react";
import { SELLOS } from "../lib/etapas";
import { pedir, useAncho, useDatos } from "../lib/datos";
import { anima, useVisto } from "../lib/motor";
import { duracion, partesNombre, usd } from "../lib/fmt";
import { leFalta } from "../lib/lee";
import { cortes, cortoUsd, esc } from "../lib/ejes";

/* Los cuatro pasos hasta el dinero real, como un canal que se llena */
export function Pasos({ x }) {
  const [ex, an, pa, de] = x.se, meta = pa === 1 ? 90 : 30, alto = x.g === "micro" || x.g === "escalar";
  const L = [
    [ex === 1 ? 1 : 0, ex === 1 ? "Aprobado" : "No aprobado"],
    [an === 1 ? 1 : an === 0.5 ? 0.5 : 0, an === 1 ? "Funcionó" : an === 0.5 ? "En duda" : an === -1 ? "No funcionó" : an === null ? "No hay datos" : "Falta probarla"],
    [Math.min(1, (x.evo || 0) / meta), `${x.evo || 0} de ${meta} operaciones`],
    [de === 1 ? 1 : x.d ? Math.min(1, x.d[0] / x.d[1]) : 0, de === 1 ? "Cuadra" : x.d ? `${x.d[0]} de ${x.d[1]} sesiones` : alto ? "No hizo falta" : "Sin empezar"],
  ];
  return (
    <div className="camino">
      <h2>¿Qué le falta?</h2><p>{leFalta(x)}</p>
      <ol>{SELLOS.map((s, i) => <li key={s.k}><i><u style={{ transform: `scaleX(${L[i][0]})` }} /></i><b>{s.t}</b><span>{L[i][1]}</span></li>)}</ol>
    </div>
  );
}

/* Papel contra lo esperable: un canal fresado en el acero. Dentro del canal, va normal */
export function Canal({ banda, papel }) {
  const [ref, w] = useAncho(), [caja, visto] = useVisto();
  const c = useMemo(() => {
    let s = 0; const con0 = (k) => [0, ...banda[k]], p1 = con0("p1"), p5 = con0("p5"), p50 = con0("p50"), ac = [0, ...papel.map((p) => (s += p.pnl))];
    const N = Math.min(p50.length, Math.max(ac.length + 12, Math.round(ac.length * 1.35)));
    return { ac: ac.slice(0, N), p1: p1.slice(0, N), p5: p5.slice(0, N), p50: p50.slice(0, N), p95: p50.map((v, i) => 2 * v - p5[i]).slice(0, N), N };
  }, [banda, papel]);
  const rec = useRef(null), lee = useRef(null), pt = useRef(null), chico = w < 640, alto = chico ? 300 : 400, m = { l: chico ? 58 : 52, r: chico ? 14 : 190, t: 34, b: 34 };
  const lo = Math.min(...c.p1, ...c.ac) * (chico ? 1.18 : 1), hi = Math.max(...c.p95, ...c.ac) * 1.04, X = esc(0, c.N - 1, m.l, w - m.r), Y = esc(lo, hi, alto - m.b, m.t), k = c.ac.length - 1;
  const li = (v) => v.map((q, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(q).toFixed(1)}`).join("");
  const zona = `${li(c.p95)}${[...c.p5].map((q, i) => [q, i]).reverse().map(([q, i]) => `L${X(i).toFixed(1)} ${Y(q).toFixed(1)}`).join("")}z`;
  useLayoutEffect(() => { if (!w || !visto || !rec.current) return; return anima(1100, (q) => rec.current?.setAttribute("width", q === 1 ? w : X(k * q) + 6)); }, [w, visto]); // eslint-disable-line
  const reposo = `${k} sesiones en papel: lleva ${usd(c.ac[k], { signo: true })} y lo esperado era ${usd(c.p50[k], { signo: true })}.`;
  const mueve = (e) => { const i = Math.max(0, Math.min(k, Math.round(((e.clientX - e.currentTarget.getBoundingClientRect().left - m.l) / (w - m.r - m.l)) * (c.N - 1)))); lee.current.textContent = `Sesión ${i}: llevaba ${usd(c.ac[i], { signo: true })} y lo esperado era ${usd(c.p50[i], { signo: true })}.`; pt.current.style.cssText = `opacity:1;transform:translate(${X(i)}px,${Y(c.ac[i])}px)`; };
  const sale = () => { lee.current.textContent = reposo; pt.current.style.opacity = 0; };
  const fin = c.N - 1, rot = chico ? { x: X(fin) - 4, anchor: "end" } : { x: X(fin) + 14, anchor: "start" };
  return (
    <div ref={caja} className="canal"><p ref={lee} className="lee">{reposo}</p>
      <div ref={ref} className="lienzo" style={{ height: alto }} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={sale}>
        {w > 0 && <svg width={w} height={alto} role="img" aria-label={reposo}>
          <defs><linearGradient id="fresa" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6f787a" /><stop offset="1" stopColor="#a9b2b4" /></linearGradient><clipPath id="corre"><rect ref={rec} width={0} height={alto} /></clipPath></defs>
          {cortes(lo, hi, 4).map((v) => <g key={v}><path d={`M0 ${Y(v)}H${w}`} stroke={v ? "rgba(20,24,26,.13)" : "rgba(20,24,26,.5)"} /><text x={chico ? 12 : 0} y={Y(v) - 6}>{cortoUsd(v)}</text></g>)}
          <path d={zona} fill="url(#fresa)" /><path d={li(c.p95)} className="borde-s" /><path d={li(c.p5)} className="borde-l" />
          <path d={li(c.p50)} stroke="#1b2022" strokeWidth="1.5" strokeDasharray="2 6" strokeLinecap="round" fill="none" />
          <path d={li(c.p1)} stroke="#a30f1c" strokeWidth="1.8" fill="none" />
          <g clipPath="url(#corre)"><path d={li(c.ac)} transform="translate(0 4)" stroke="rgba(0,0,0,.35)" strokeWidth="5" fill="none" strokeLinejoin="round" /><path d={li(c.ac)} stroke="#0c0e0f" strokeWidth="4" fill="none" strokeLinejoin="round" strokeLinecap="round" /></g>
          <circle cx={X(k)} cy={Y(c.ac[k])} r="7" fill="#06c54b" stroke="#0c0e0f" strokeWidth="3" />
          <text className="f" x={X(k)} y={Y(c.ac[k]) - 17} textAnchor="middle">{usd(c.ac[k], { signo: true })}</text>
          <text className="f" x={rot.x} y={chico ? (Y(c.p50[fin]) + Y(c.p5[fin])) / 2 + 4 : Y(c.p95[fin]) + 6} textAnchor={rot.anchor}>{chico ? "Zona normal" : "Lo normal, hasta aquí"}</text>
          <text className="f" x={rot.x} y={Y(c.p50[fin]) + (chico ? -8 : 5)} textAnchor={rot.anchor}>Lo esperado</text>
          <text className="f" x={rot.x} y={Y(c.p1[fin]) + (chico ? 21 : 5)} textAnchor={rot.anchor} style={{ fill: "#8d0b17" }}>Aquí salta la alerta</text>
          {cortes(0, fin, chico ? 3 : 7).filter((t) => t && Number.isInteger(t) && X(t) < w - m.r - 24).map((t, i) => <text key={t} x={X(t)} y={alto - 8} textAnchor="middle">{i ? t : `sesión ${t}`}</text>)}
        </svg>}
        <i className="bola negra" ref={pt} />
      </div></div>
  );
}

/* Curva chica para la lista: una línea grabada en el acero */
function Grabada({ v }) {
  const d = useMemo(() => { const p = v.filter((_, i) => i % 2 === 1).map((q) => q[0]), lo = Math.min(0, ...p), hi = Math.max(...p, 1); return p.map((q, i) => `${i ? "L" : "M"}${((i / (p.length - 1)) * 92 + 4).toFixed(1)} ${(40 - ((q - lo) / (hi - lo)) * 34).toFixed(1)}`).join(""); }, [v]);
  return <svg viewBox="0 0 100 46" width="100" height="46" aria-hidden="true"><path className="g-l" d={d} transform="translate(0 1.4)" /><path className="g-n" d={d} /></svg>;
}

/* Las guardadas no tienen curva de cada día: tres barras grabadas, lo que ganaron al año en cada tramo */
export function Figura({ x }) {
  const [M] = useDatos("meses.json");
  if (M?.e[x.n]) return <Grabada v={M.e[x.n]} />;
  const y = x.y3 || [], mx = Math.max(...y.map(Math.abs), 1), cero = y.some((v) => v < 0) ? 28 : 40;
  return <svg viewBox="0 0 100 46" width="100" height="46" aria-hidden="true">{y.map((v, i) => { const h = Math.max(2, (Math.abs(v || 0) / mx) * (v < 0 ? 12 : cero - 8)); return <g key={i}><rect className="g-b" x={14 + i * 26} y={v < 0 ? cero + 1.4 : cero - h + 1.4} width="18" height={h} /><rect className="g-r" x={14 + i * 26} y={v < 0 ? cero : cero - h} width="18" height={h} /></g>; })}</svg>;
}
const corto = (x) => (x.g === "guardada" ? `${usd(x.y3?.[2], { signo: true })} al año desde 2024` : x.g === "demo" ? `demo: ${duracion(x.px)}` : x.ops ? `${usd(x.pap, { signo: true })} en papel` : "sin operar aún");
const baja = (n) => pedir(`e/${n}.json`).catch(() => {});

/* La lista con su curva grabada. Con «elige» cambia la pantalla de arriba; sin él, lleva a la ficha */
export function Lista({ xs, sel, elige }) {
  const veces = {}; xs.forEach((x) => { const t = partesNombre(x.n).titulo; veces[t] = (veces[t] || 0) + 1; });
  return <ul>{xs.map((x) => {
    const p = partesNombre(x.n), dentro = <><Figura x={x} /><span><b>{p.titulo}</b><small>{veces[p.titulo] > 1 && p.detalle ? `${p.detalle}, ` : ""}{corto(x)}</small></span></>;
    return <li key={x.n}>{elige ? <button aria-pressed={x === sel} onPointerEnter={() => baja(x.n)} onClick={() => elige(x)}>{dentro}</button> : <a href={`#estrategias/${x.n}`} onPointerEnter={() => baja(x.n)}>{dentro}</a>}</li>;
  })}</ul>;
}

/* Las reglas en el orden en que pasan: cuándo mira, qué pide para entrar y cómo sale */
export const Reglas = ({ r }) => <ol className="reglas">{[["Cuándo mira", [r.mercado, r.horario].filter(Boolean)], ["Entra si se cumple todo", r.entrada], ["Sale así", r.salida]].map(([t, xs]) => <li key={t}><h3>{t}</h3><ul>{xs.map((q) => <li key={q}>{q}</li>)}</ul></li>)}</ol>;
