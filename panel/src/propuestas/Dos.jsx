import { useEffect, useMemo, useRef, useState } from "react";
import { SELLOS } from "../lib/etapas";
import { usd } from "../lib/fmt";
import { anima } from "../lib/motor";
import { Avisos, Hacer, Lista, Nav, Nombre, Periodo, cel, desde, leFalta, mes, miles, pasos, quieto, reloj, useHoy, useTam } from "./comun";
import "./dos.css";

/* Una esfera de reloj: la curva da la vuelta y se abre hacia afuera cuando gana. Referencia: Ressence Type 3 */
const A0 = -220, A1 = 40, R0 = 0.44, R1 = 0.86, G = Math.PI / 180;
const ang = (f) => (A0 + (A1 - A0) * f) * G;
const LUZ = "#06c54b", ACERO = "#dbdbdb";

function esfera(cx, T, c, t) {
  const k = T / 2, C = (r, a) => [k + Math.cos(a) * r * k, k + Math.sin(a) * r * k], N = c.v.length, lo = Math.min(0, c.bajo), R = (v) => R0 + ((v - lo) / (c.alto - lo)) * (R1 - R0);
  const surco = (r, a, b, g, col, dy = 0) => { cx.beginPath(); cx.arc(k, k + dy, r * k, a, b); cx.lineWidth = g; cx.strokeStyle = col; cx.stroke(); };
  cx.clearRect(0, 0, T, T);
  // surcos grabados: sombra arriba, filo de luz abajo
  const ps = pasos(lo, c.alto, 3).filter((v) => v >= 0 && R(v) < 0.88);
  cx.font = `500 ${T * (cel() ? 0.032 : 0.021)}px Dos`; cx.textAlign = "center"; cx.textBaseline = "middle";
  ps.forEach((v) => { const g = T * 0.0042; surco(R(v), ang(0), ang(1), g, "#000"); surco(R(v), ang(0), ang(1), g * 0.35, "rgba(255,255,255,.26)", g * 0.7); });
  // años en el borde
  c.m.forEach((q, i) => {
    const anio = N > 14 ? q % 100 === 1 : true; if (!anio) return;
    const a = ang(i / N), [x, y] = C(0.885, a), [x2, y2] = C(0.925, a);
    if (i) { cx.beginPath(); cx.moveTo(x, y); cx.lineTo(x2, y2); cx.lineWidth = T * 0.003; cx.strokeStyle = "#8d9698"; cx.stroke(); }
    const f = (i + (N > 14 ? 6 : 0.5)) / N; if (f > 1) return;
    const [tx, ty] = C(0.945, ang(f)); cx.save(); cx.translate(tx, ty); const b = ang(f), abajo = Math.sin(b) > 0.35; cx.rotate(b + (abajo ? -Math.PI / 2 : Math.PI / 2)); cx.fillStyle = "#c5cccd"; cx.fillText(N > 14 ? (N > 40 && cel() ? `’${String(Math.floor(q / 100)).slice(2)}` : Math.floor(q / 100)) : mes(q).slice(0, 3), 0, 0); cx.restore();
  });
  // láminas: cada mes es una pieza que sale del centro
  const tonos = new Map(), n = Math.ceil(N * t), paso = (A1 - A0) / N * G;
  for (let i = 0; i < n; i++) {
    const [a, z] = c.v[i], a0 = ang(i / N) + paso * 0.09, a1 = a0 + paso * 0.82, r1 = R(Math.min(a, z)), r2 = R(Math.max(a, z)), nunca = i >= c.ciego;
    const cuna = (p, q) => { cx.beginPath(); cx.arc(k, k, p * k, a0, a1); cx.arc(k, k, q * k, a1, a0, true); cx.closePath(); };
    const m = (a0 + a1) / 2, luz = 0.5 + 0.5 * Math.cos(m + 2.2);
    cuna(R0 - 0.005, r1); const b = Math.round(((nunca ? 62 : 36) + luz * (nunca ? 40 : 26)) / 8) * 8; let g = tonos.get(b);
    if (!g) { g = cx.createRadialGradient(k, k, R0 * k, k, k, R1 * k); g.addColorStop(0, "#0b0d0e"); g.addColorStop(1, `rgb(${b},${b + 5},${b + 6})`); tonos.set(b, g); }
    cx.fillStyle = g; cx.fill();
    cuna(r1, Math.max(r2, r1 + 0.015)); cx.fillStyle = z >= a ? LUZ : ACERO; cx.fill();
    cx.beginPath(); cx.arc(k, k, Math.max(r2, r1 + 0.015) * k, a0, a1); cx.lineWidth = T * 0.0016; cx.strokeStyle = "rgba(255,255,255,.65)"; cx.stroke();
  }
  // cifras del dinero, al pie de la abertura
  cx.fillStyle = "#c5cccd"; cx.textAlign = "right";
  ps.forEach((v) => { const [x, y] = C(R(v), ang(0) + 0.0); cx.fillText(miles(v), x - T * 0.004, y + T * 0.024); });
}

function Caratula({ h, i, setI }) {
  const { c, sel } = h, caja = useRef(), lienzo = useRef(), aguja = useRef(), capa = useRef(), brillo = useRef(), tam = useTam(caja), st = useRef({ x: 0, y: 0, tx: 0, ty: 0, a: null }), rj = useRef();
  const N = c.v.length, vi = Math.min(i ?? N - 1, N - 1);
  useEffect(() => {
    if (!tam) return;
    const T = Math.min(tam.w, tam.h), d = Math.min(cel() ? 2 : 1.5, devicePixelRatio); lienzo.current.width = lienzo.current.height = Math.round(T * d);
    const cx = lienzo.current.getContext("2d"), pinta = (t) => { cx.setTransform(d, 0, 0, d, 0, 0); esfera(cx, T, c, t); };
    let para, vivo = true;
    document.fonts.load("500 16px Dos").finally(() => { if (!vivo) return; if (quieto()) pinta(1); else para = anima(1200, pinta); });
    return () => { vivo = false; para?.(); };
  }, [c, tam?.w]); // eslint-disable-line
  useEffect(() => {
    const s = st.current, r = rj.current = reloj(() => {
      s.x += (s.tx - s.x) * 0.12; s.y += (s.ty - s.y) * 0.12; const da = (s.ta ?? 0) - (s.a ?? s.ta ?? 0); s.a = (s.a ?? s.ta ?? 0) + da * 0.2;
      capa.current.style.transform = `rotateX(${(-s.y * 11).toFixed(2)}deg) rotateY(${(s.x * 11).toFixed(2)}deg)`;
      brillo.current.style.transform = `translate3d(${(s.x * 70).toFixed(1)}px,${(s.y * 50).toFixed(1)}px,56px)`;
      aguja.current.style.transform = `translateZ(26px) rotate(${s.a.toFixed(2)}deg)`;
      return Math.abs(s.tx - s.x) + Math.abs(s.ty - s.y) > 0.002 || Math.abs(da) > 0.05;
    });
    if (quieto()) { r.pide(); return r.para; }
    const mv = (e) => { if (e.pointerType !== "mouse") return; s.tx = e.clientX / innerWidth - 0.5; s.ty = e.clientY / innerHeight - 0.5; r.pide(); };
    const sc = () => { if (!cel()) return; s.ty = Math.min(1, scrollY / 420) * 0.9; r.pide(); };
    addEventListener("pointermove", mv, { passive: true }); addEventListener("scroll", sc, { passive: true });
    return () => { r.para(); removeEventListener("pointermove", mv); removeEventListener("scroll", sc); };
  }, []);
  useEffect(() => { st.current.ta = A0 + (A1 - A0) * ((vi + 0.5) / N) + 90; rj.current.pide(); }, [vi, N]);
  const mueve = (e) => {
    const b = caja.current.getBoundingClientRect(), x = e.clientX - b.left - b.width / 2, y = e.clientY - b.top - b.height / 2, rr = Math.hypot(x, y) / (b.width / 2);
    if (rr < 0.3 || rr > 1.05) return; let a = Math.atan2(y, x) / G; if (a > 60) a -= 360; const f = (a - A0) / (A1 - A0);
    if (f > -0.04 && f < 1.04) setI(Math.max(0, Math.min(N - 1, Math.floor(f * N))));
  };
  const se = sel.se, meta = se[2] === 1 ? 90 : 30, pap = Math.min(1, (sel.ops || 0) / meta);
  return (
    <div className="reloj" ref={caja} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={() => setI(null)} role="img" aria-label={`Curva de capital de ${sel.t} dispuesta como la esfera de un reloj`}>
      <div className="capa" ref={capa}>
        <div className="cajon" /><canvas ref={lienzo} />
        <div className="aguja" ref={aguja}><i /></div>
        <div className="centro"><strong>{usd(c.v[vi][1], { signo: true })}</strong><span>{mes(c.m[vi])}</span></div>
        <div className="sub"><svg viewBox="-50 -50 100 100"><circle r="40" fill="none" stroke="#000" strokeWidth="7" /><circle r="40" fill="none" stroke={LUZ} strokeWidth="5" pathLength="100" strokeDasharray={`${pap * 100} 100`} transform="rotate(-90)" /></svg><b>{sel.ops || 0}</b><span>de {meta} en papel</span></div>
        <div className="vidrio" ref={brillo} />
      </div>
      <ul className="marcas">{SELLOS.map((s, k) => <li key={s.k} className={se[k] === 1 ? "si" : se[k] === 0.5 ? "duda" : ""}><i />{s.t}<span className="oc">{se[k] === 1 ? ": hecho" : ": falta"}</span></li>)}</ul>
    </div>
  );
}
function Chico({ v }) {
  const d = useMemo(() => { const p = v.filter((_, k) => k % 4 === 3).map((q) => q[0]), m = Math.max(...p, 1); return p.map((q, k) => { const a = ang((k + 0.5) / p.length), r = 12 + (Math.max(0, q) / m) * 30; return `M${(Math.cos(a) * 12).toFixed(1)} ${(Math.sin(a) * 12).toFixed(1)}L${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`; }).join(""); }, [v]);
  return <svg viewBox="-50 -50 100 100" aria-hidden="true"><circle r="48" fill="#15181a" /><path d={d} stroke="currentColor" strokeWidth="3.6" /></svg>;
}
export default function Dos({ base, M }) {
  const h = useHoy(base, M), { sel, c, ran } = h, [i, setI] = useState(null);
  useEffect(() => setI(null), [sel, ran]);
  return (
    <div className="dos">
      <Nav />
      <main>
        <div className="texto">
          <h1>{h.titulo}</h1>
          <Nombre x={sel} />
          <Hacer x={sel} />
          <p className="cuenta">La curva da la vuelta de izquierda a derecha y se abre cuando gana. Verde, el mes sumó; acero, restó. Resultado {desde(ran, c)}. Su peor caída fue de {usd(M.dd[sel.n])}. {sel.ops ? `En papel lleva ${usd(sel.pap, { signo: true })}. ` : ""}{leFalta(sel)}</p>
        </div>
        <div className="pieza"><Caratula h={h} i={i} setI={setI} /><Periodo h={h} /></div>
      </main>
      <Lista h={h} dibujo={(x) => <Chico v={M.e[x.n]} />} />
      <Avisos h={h} />
    </div>
  );
}
