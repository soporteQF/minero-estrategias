import { useEffect, useMemo, useRef, useState } from "react";
import { SELLOS } from "../lib/etapas";
import { usd } from "../lib/fmt";
import { anima } from "../lib/motor";
import { Avisos, Hacer, Lista, Nav, Nombre, Periodo, cel, desde, leFalta, mes, miles, pasos, quieto, reloj, useHoy, useTam } from "./comun";
import "./tres.css";

/* Grabado de billete: la curva es la cresta de una montaña hecha solo de líneas que engordan en la sombra */
const TINTA = "#0c3a33";
const cotas = (W, H, c) => { const m = W < 820, x0 = m ? 0 : W * 0.03, x1 = m ? W - 50 : W * 0.93, piso = H * (m ? 0.66 : 0.68), techo = H * (m ? 0.13 : 0.2), lo = Math.min(0, c.bajo); return { x0, x1, piso, y: (v) => piso - ((v - lo) / (c.alto - lo)) * (piso - techo), X: (f) => x0 + (x1 - x0) * f }; };

function graba(cx, W, H, c, t, luz) {
  const { x0, x1, piso, y, X } = cotas(W, H, c), N = c.v.length, movil = W < 820;
  cx.clearRect(0, 0, W, H);
  const P = movil ? 130 : 260, z = new Float32Array(P + 1), dz = new Float32Array(P + 1);
  const val = (f) => { const q = f * N, i = Math.min(N - 1, Math.floor(q)), [a, b] = c.v[i]; return a + (b - a) * (q - i); };
  for (let j = 0; j <= P; j++) { const f = j / P; z[j] = Math.max(0, (piso - y(val(Math.min(0.9999, f)))) * Math.max(0, Math.min(1, t * 1.7 - f * 0.7))); }
  for (let j = 0; j <= P; j++) dz[j] = (z[Math.min(P, j + 2)] - z[Math.max(0, j - 2)]) / 4 / ((x1 - x0) / P);
  const filas = movil ? 32 : 54, hondo = H * 0.27;
  // la ladera baja hacia quien mira, con pliegues que nacen de los meses malos
  for (let r = 0; r <= filas; r++) {
    const d = r / filas, base = piso + d * hondo, pf = Math.pow(1 - d, 1.55), pp = 1.55 * Math.pow(1 - d, 0.55);
    const alto = new Float32Array(P + 1);
    for (let j = 0; j <= P; j++) { const s = Math.round(j + Math.sin(d * 5 + j * 0.05) * d * 9), k = Math.max(0, Math.min(P, s)); alto[j] = base - z[k] * pf - Math.max(0, dz[k]) * Math.sin(d * Math.PI) * 13; }
    cx.beginPath(); cx.moveTo(x0, alto[0]); for (let j = 1; j <= P; j++) cx.lineTo(X(j / P), alto[j]); cx.lineTo(x1, H); cx.lineTo(x0, H); cx.closePath(); cx.fillStyle = "#dde6e1"; cx.fill();
    cx.beginPath();
    const g = [];
    for (let j = 0; j <= P; j++) { const k = Math.max(0, Math.min(P, Math.round(j + Math.sin(d * 5 + j * 0.05) * d * 9))), nx = -dz[k] * 1.5, ny = pp * z[k] / hondo * 0.75, l = Math.hypot(nx, ny, 1), lam = (nx * luz[0] + ny * luz[1] + 0.55) / l; g[j] = (movil ? 0.45 : 0.4) + Math.max(0, Math.min(1, 0.7 - lam * 0.72)) * (movil ? 3.3 : 4.8) * (0.35 + 0.65 * Math.min(1, z[k] / 50)); }
    cx.moveTo(x0, alto[0]); for (let j = 0; j <= P; j++) cx.lineTo(X(j / P), alto[j] - g[j] / 2); for (let j = P; j >= 0; j--) cx.lineTo(X(j / P), alto[j] + g[j] / 2); cx.closePath(); cx.fillStyle = TINTA; cx.fill();
  }
  // la cresta es el dato: verde si el mes sumó, tinta si restó
  cx.lineWidth = movil ? 3.2 : 4.6; cx.lineCap = "round";
  for (let i = 0; i < N; i++) { const [a, b] = c.v[i], q = Math.max(0, Math.min(1, t * 1.7 - (i / N) * 0.7)); cx.beginPath(); cx.moveTo(X(i / N), piso - (piso - y(a)) * q); cx.lineTo(X((i + 1) / N), piso - (piso - y(b)) * q); cx.strokeStyle = b >= a ? "#06a840" : "#0a1f1c"; cx.stroke(); }
}
function Billete({ h, i, setI }) {
  const { c, sel } = h, caja = useRef(), lienzo = useRef(), tam = useTam(caja), L = useRef({ x: -0.7, y: 0.5, tx: -0.7, t: 0 }), rj = useRef();
  const N = c.v.length, q = tam && cotas(tam.w, tam.h, c), vi = Math.min(i ?? N - 1, N - 1);
  useEffect(() => {
    if (!tam) return;
    const d = Math.min(cel() ? 2 : 1.6, devicePixelRatio), cx = lienzo.current.getContext("2d"), s = L.current; lienzo.current.width = tam.w * d; lienzo.current.height = tam.h * d;
    const r = rj.current = reloj(() => { s.x += (s.tx - s.x) * 0.13; cx.setTransform(d, 0, 0, d, 0, 0); graba(cx, tam.w, tam.h, c, s.t, [s.x, s.y]); return Math.abs(s.tx - s.x) > 0.004; });
    let para; if (quieto()) { s.t = 1; r.pide(); } else { s.t = 0; para = anima(1300, (t) => { s.t = t; r.pide(); }); }
    const sc = () => { if (cel() && !quieto() && scrollY < tam.h * 1.3) { s.tx = -0.7 + Math.min(1.5, scrollY / 260); r.pide(); } }; addEventListener("scroll", sc, { passive: true });
    return () => { para?.(); r.para(); removeEventListener("scroll", sc); };
  }, [c, tam]);
  const mueve = (e) => { const b = caja.current.getBoundingClientRect(), x = e.clientX - b.left; if (e.pointerType === "mouse" && !quieto()) { L.current.tx = (x / b.width - 0.5) * 2.2; rj.current?.pide(); } setI(Math.max(0, Math.min(N - 1, Math.floor(((x - q.x0) / (q.x1 - q.x0)) * N)))); };
  const cada = N > 14 ? (N > 40 && cel() ? 36 : 12) : 3;
  return (
    <div className="billete" ref={caja} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={() => setI(null)}>
      <canvas ref={lienzo} role="img" aria-label={`Curva de capital de ${sel.t} grabada como la cresta de una montaña`} />
      {q && <div className="cotas" aria-hidden="true">
        {pasos(0, c.alto, cel() ? 3 : 4).filter((v) => v > 0).map((v) => <span key={v} style={{ top: q.y(v), left: q.x1 + 8 }}>{miles(v)}</span>)}
        {c.m.map((m, k) => (N > 14 ? m % 100 === 1 && k % cada === 0 : k % cada === 0) && <span key={m} className="an" style={{ left: q.X(k / N) + 4 }}>{N > 14 ? Math.floor(m / 100) : mes(m).slice(0, 3)}</span>)}
        <span className={`punta ${(vi + 0.5) / N > 0.6 ? "izq" : ""}`} style={{ left: q.X((vi + 1) / N), top: q.y(c.v[vi][1]) }}><b>{usd(c.v[vi][1], { signo: true })}</b>{mes(c.m[vi])}</span>
      </div>}
    </div>
  );
}
// roseta de seguridad: densa si el sello está puesto, apenas un trazo si falta
function Roseta({ v, k }) {
  const d = useMemo(() => { let o = ""; const n = 7 + k * 2, capas = v === 1 ? 7 : v === 0.5 ? 3 : 1; for (let c = 0; c < capas; c++) { for (let j = 0; j <= 180; j++) { const a = (j / 180) * Math.PI * 2, r = 30 + 14 * Math.cos(n * a + c * 0.45) * (1 - c * 0.05) - c * 1.6; o += `${j ? "L" : "M"}${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`; } } return o; }, [v, k]);
  return <svg viewBox="-48 -48 96 96" aria-hidden="true"><path d={d} fill="none" stroke={v === 1 ? "#0a7a37" : TINTA} strokeWidth={v ? 0.9 : 0.7} opacity={v ? 1 : 0.55} /></svg>;
}
function Raya({ v }) {
  const p = v.filter((_, k) => k % 3 === 2).map((q) => q[0]), m = Math.max(...p, 1), n = p.length;
  const f = (e) => p.map((q, k) => `${k ? "L" : "M"}${((k / (n - 1)) * 150).toFixed(1)} ${(40 - (Math.max(0, q) / m) * 36 * e + (1 - e) * 7).toFixed(1)}`).join("");
  return <svg viewBox="0 0 150 50" preserveAspectRatio="none" aria-hidden="true">{[0.85, 0.7, 0.55, 0.4, 0.25, 0.1].map((e) => <path key={e} d={f(e)} strokeWidth=".8" />)}<path d={f(1)} className="cr" strokeWidth="2.2" /></svg>;
}
export default function Tres({ base, M }) {
  const h = useHoy(base, M), { sel, c, ran } = h, [i, setI] = useState(null);
  useEffect(() => setI(null), [sel, ran]);
  return (
    <div className="tres">
      <Nav />
      <h1>{h.titulo}</h1>
      <Billete h={h} i={i} setI={setI} />
      <div className="franja"><Nombre x={sel} /><Hacer x={sel} /><Periodo h={h} /></div>
      <section className="bajo">
        <ul className="rosetas">{SELLOS.map((s, k) => <li key={s.k}><Roseta v={sel.se[k]} k={k} /><b>{s.t}</b><small>{sel.se[k] === 1 ? "Aprobado" : sel.se[k] === 0.5 ? "En duda" : k === 2 && sel.ops ? `${sel.ops} de 30` : "Falta"}</small></li>)}</ul>
        <p className="cuenta">{leFalta(sel)} Su peor caída fue de {usd(M.dd[sel.n])}. {sel.ops ? `En papel lleva ${usd(sel.pap, { signo: true })} en ${sel.ops} operaciones. ` : ""}<span>El borde verde es un mes que sumó; el oscuro, uno que restó. Resultado {desde(ran, c)}.</span></p>
      </section>
      <Lista h={h} dibujo={(x) => <Raya v={M.e[x.n]} />} />
      <Avisos h={h} />
    </div>
  );
}
