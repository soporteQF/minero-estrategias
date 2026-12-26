import { useEffect, useRef, useState } from "react";
import { usd } from "../lib/fmt";
import { anima } from "../lib/motor";
import { Avisos, Hacer, Lista, Nav, Nombre, Periodo, cel, desde, leFalta, mes, miles, pasos, quieto, reloj, serie, useHoy, useTam } from "./comun";
import "./uno.css";

/* Relieve de velas: tiempo × estrategia × dinero. Referencia: la curva de tipos en 3D del New York Times */
const mezcla = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k), css = (c, l = 1) => `rgb(${c.map((v) => Math.min(255, Math.round(v * l))).join()})`;
const FONDO = [8, 30, 38], SUBE = [6, 197, 75], BAJA = [219, 219, 219], VIEJO = [21, 78, 96], NUEVO = [38, 122, 142];

// Se proyecta a mano sobre un lienzo normal: anda igual en cualquier equipo, sin tarjeta gráfica
function motor3d(lienzo, etiquetas) {
  const cx = lienzo.getContext("2d"), G = 0.05;
  const S = { filas: [], esc: 1, marca: -1, crece: 1, frente: 0, px: 0, sy: 0, W: 1, H: 1, d: 1 };
  return {
    S,
    filas(lista, sel) {
      const antes = S.filas; let k = 0;
      S.filas = lista.map(({ n, c }) => {
        const es = n === sel, z1 = es ? 0 : -(0.18 + k++ * 0.05), N = c.v.length, cada = es ? 1 : Math.max(1, Math.round(N / 30)), v = [];
        for (let i = cada - 1; i < N; i += cada) v.push(c.v[i][1]);
        return { n, c, es, v, z1, z: antes.find((f) => f.n === n)?.z ?? z1 };
      }).sort((a, b) => a.z1 - b.z1);
    },
    // devuelve true mientras algo se mueve
    pinta() {
      let vivo = false;
      for (const f of S.filas) { const d = f.z1 - f.z; if (Math.abs(d) > 0.0008) { f.z += d * 0.16; vivo = true; } else f.z = f.z1; }
      const { W, H } = S, movil = W < 820, fr = S.frente, k = 1 - fr;
      const yaw = (movil ? 0.4 : 0.46) * k - S.px * 0.24 * (0.3 + 0.7 * k), alza = (movil ? 0.3 : 0.27) * k + 0.03 + S.sy * 0.3, D = movil ? 2.3 : 2.5;
      const cy = Math.cos(yaw), sy = Math.sin(yaw), ca = Math.cos(alza), sa = Math.sin(alza);
      const ex = W * (movil ? 0.86 : 0.76) * D, ox = W * (movil ? 0.455 : 0.485), oy = H * (movil ? 0.81 : 0.77), alto = (H * (movil ? 0.6 : 0.56) * D) / ex / S.esc;
      const P = (x, y, z) => { const a = x - 0.5, X = a * cy + z * sy, Z = -a * sy + z * cy, Y = y * alto, q = ex / (D - (Y * sa + Z * ca)); return [ox + X * q, oy - (Y * ca - Z * sa) * q]; };
      const cara = (...p) => { cx.moveTo(p[0][0], p[0][1]); for (let i = 1; i < p.length; i++) cx.lineTo(p[i][0], p[i][1]); cx.closePath(); };
      cx.setTransform(S.d, 0, 0, S.d, 0, 0); cx.clearRect(0, 0, W, H);
      const lado = sy > 0; // qué costado de las columnas queda a la vista
      for (const f of S.filas) {
        if (f.es) continue;
        const lej = Math.min(0.93, 0.34 + (-f.z / 1.5) * 0.62), n = f.v.length, z0 = f.z - G * 0.7, z1 = f.z;
        const col = mezcla([30, 104, 122], FONDO, lej), frente = [], techo = [];
        for (let i = 0; i < n; i++) { const y = Math.max(0, f.v[i]), x = i / (n - 1); frente.push(P(x, y, z1)); techo.push(P(x, y, z0)); }
        cx.beginPath(); cara(P(0, 0, z1), ...frente, P(1, 0, z1));
        const g = cx.createLinearGradient(0, frente[n - 1][1], 0, oy); g.addColorStop(0, css(col, 0.92)); g.addColorStop(1, css(mezcla(col, FONDO, 0.7))); cx.fillStyle = g; cx.fill();
        cx.beginPath(); cara(...frente, ...techo.reverse()); cx.fillStyle = css(col, 1.55); cx.fill();
      }
      // las del fondo se pierden hacia arriba, para que el titular se lea
      const velo = cx.createLinearGradient(0, 0, 0, H * 0.34); velo.addColorStop(0, "#000"); velo.addColorStop(1, "rgba(0,0,0,0)"); cx.globalCompositeOperation = "destination-out"; cx.fillStyle = velo; cx.fillRect(0, 0, W, H * 0.34); cx.globalCompositeOperation = "source-over";
      const s = S.filas.find((f) => f.es); if (!s) return vivo;
      const { v, ciego } = s.c, N = v.length, w = 1 / N, za = s.z - G, zb = s.z, gr = (i) => { const q = Math.max(0, Math.min(1, S.crece * 1.7 - (i / N) * 0.7)); return 1 - (1 - q) ** 3; };
      // sombra que la fila echa sobre el piso, hacia atrás
      cx.beginPath(); cara(P(0, 0, za), ...v.map(([, z], i) => P((i + 0.5) * w + Math.max(0, z) * alto * 0.35, 0, za - Math.max(0, z) * gr(i) * alto * 0.5)), P(1, 0, za)); cx.fillStyle = "rgba(0,8,12,.42)"; cx.fill();
      const caja = (i, a, b, c, marca) => {
        const x0 = i * w + w * 0.07, x1 = x0 + w * 0.86, l = marca ? 1.35 : 1, xs = lado ? x0 : x1;
        const A = P(x0, a, zb), B = P(x1, a, zb), C = P(x1, b, zb), D2 = P(x0, b, zb);
        cx.beginPath(); cara(P(xs, a, zb), P(xs, a, za), P(xs, b, za), P(xs, b, zb)); cx.fillStyle = css(c, 0.5 * l); cx.fill();
        cx.beginPath(); cara(D2, C, P(x1, b, za), P(x0, b, za)); cx.fillStyle = css(mezcla(c, [255, 255, 255], 0.3), l); cx.fill();
        cx.beginPath(); cara(A, B, C, D2); cx.fillStyle = css(c, 0.9 * l); cx.fill();
      };
      // los pilares van de una vez, por color; encima, las velas una a una
      for (const [de, a2, c] of [[0, Math.min(N, Math.max(0, ciego)), VIEJO], [Math.max(0, ciego), N, NUEVO]]) {
        cx.beginPath();
        for (let i = de; i < a2; i++) { const lo = Math.min(v[i][0], v[i][1]) * gr(i); if (lo <= 0) continue; const x0 = i * w + w * 0.07, x1 = x0 + w * 0.86; cara(P(x0, 0, zb), P(x1, 0, zb), P(x1, lo, zb), P(x0, lo, zb)); }
        cx.fillStyle = css(c, 0.9); cx.fill();
      }
      for (let j = 0; j < N; j++) {
        const i = lado ? N - 1 - j : j, [a, z, h, l] = v[i], q = gr(i), lo = Math.min(a, z) * q, hi = Math.max(a, z) * q, m = S.marca === i;
        if (m && lo > 0) caja(i, 0, lo, i >= ciego ? NUEVO : VIEJO, m);
        if (h * q > hi || l * q < lo) { const x = (i + 0.5) * w, y1 = P(x, h * q, (za + zb) / 2), y0 = P(x, hi, (za + zb) / 2); cx.beginPath(); cx.moveTo(...y1); cx.lineTo(...y0); cx.strokeStyle = "#7f9399"; cx.lineWidth = movil ? 0.8 : 1.4; cx.stroke(); }
        caja(i, lo, Math.max(hi, lo + S.esc * 0.004), z >= a ? SUBE : BAJA, m);
      }
      etiquetas(P);
      return vivo;
    },
    tam(w, h, d) { S.W = w; S.H = h; S.d = d; lienzo.width = Math.round(w * d); lienzo.height = Math.round(h * d); },
  };
}

export default function Uno({ base, M }) {
  const h = useHoy(base, M), { sel, c, ran } = h;
  const [frente, setFrente] = useState(false);
  const zona = useRef(), lienzo = useRef(), rot = useRef(), m = useRef(), r = useRef(), est = useRef({});
  const tam = useTam(zona);
  est.current.c = c;
  useEffect(() => {
    const spans = [];
    m.current = motor3d(lienzo.current, (pr) => {
      const { c: q, i: k } = est.current; if (!q || !rot.current) return;
      const ps = [], N = q.v.length, movil = m.current.S.W < 820;
      pasos(0, q.alto, movil ? 3 : 4).filter((v) => v > 0).forEach((v) => ps.push([1.012, v, 0, miles(v), "d"]));
      const sal = N > 40 ? (movil ? 36 : 24) : N > 14 ? 12 : 3;
      q.m.forEach((f, j) => { if (N > 14 ? f % 100 === 1 && (j / 12) % (sal / 12) < 0.01 : j % sal === 0) ps.push([j / N, 0, 0.05, N > 14 ? String(Math.floor(f / 100)) : mes(f).slice(0, 3), "a"]); });
      const vi = Math.min(k ?? N - 1, N - 1); if (k != null || !movil) ps.push([(vi + 0.5) / N, q.v[vi][2], 0, `${usd(q.v[vi][1])}\n${mes(q.m[vi])}`, "v"]);
      while (spans.length < ps.length) { const s = document.createElement("span"); rot.current.append(s); spans.push(s); }
      spans.forEach((s, j) => { const p = ps[j]; s.hidden = !p; if (!p) return; if (s.t !== p[3]) { s.textContent = p[3]; s.t = p[3]; } if (s.k !== p[4]) { s.className = p[4]; s.k = p[4]; } const [x, y] = pr(p[0], p[1], p[2]); s.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; });
    });
    r.current = reloj(() => m.current.pinta());
    const S = m.current.S, f = () => { S.sy = Math.min(1, scrollY / innerHeight); r.current.pide(); };
    addEventListener("scroll", f, { passive: true });
    return () => { removeEventListener("scroll", f); r.current.para(); };
  }, []);
  useEffect(() => {
    if (!m.current) return;
    const S = m.current.S; S.esc = c.alto; S.marca = -1; est.current.i = null;
    m.current.filas(h.grupos.flatMap((g) => g.xs).map((x) => ({ n: x.n, c: serie(M, x.n, ran) })), sel.n);
    if (quieto()) { S.crece = 1; r.current.pide(); return; }
    S.crece = 0; return anima(1300, (t) => { S.crece = t; r.current.pide(); }, null, true);
  }, [sel, ran]); // eslint-disable-line
  useEffect(() => { if (tam && m.current) { m.current.tam(tam.w, tam.h, Math.min(devicePixelRatio, cel() ? 2 : 1.4)); r.current.pide(); } }, [tam]);
  useEffect(() => { if (!m.current) return; const S = m.current.S, a = S.frente, b = frente ? 1 : 0; if (a === b) return; if (quieto()) { S.frente = b; r.current.pide(); return; } return anima(800, (t) => { S.frente = a + (b - a) * t; r.current.pide(); }); }, [frente]);
  const mueve = (e) => {
    const b = zona.current.getBoundingClientRect(), x = (e.clientX - b.left) / b.width, izq = cel() ? 0.06 : 0.14, N = c.v.length;
    const k = Math.max(0, Math.min(N - 1, Math.floor(((x - izq) / (cel() ? 0.78 : 0.7)) * N)));
    est.current.i = k;
    if (m.current) { const S = m.current.S; S.marca = k; if (e.pointerType === "mouse" && !quieto()) S.px = x - 0.5; r.current.pide(); }
  };
  const sale = () => { est.current.i = null; if (m.current) { m.current.S.marca = -1; r.current.pide(); } };
  const caida = M.dd[sel.n];
  return (
    <div className="uno">
      <Nav />
      <header><h1>{h.titulo}</h1></header>
      <div className="relieve" ref={zona} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={sale} onPointerCancel={sale}>
        <canvas ref={lienzo} role="img" aria-label={`Curva de capital de ${sel.t} en velas de un mes, con las demás estrategias detrás`} />
        <div className="rot" ref={rot} aria-hidden="true" />
      </div>
      <div className="mando"><Periodo h={h} /><button className="ver" onClick={() => setFrente(!frente)}>{frente ? "Ver en relieve" : "Ver de frente"}</button></div>
      <div className="acto"><Nombre x={sel} /><Hacer x={sel} /></div>
      <section className="elegida">
        <p className="cifra"><strong>{usd(c.fin, { signo: true })}</strong> {desde(ran, c)}</p>
        <p className="cuenta">Cada columna es un mes. Verde si sumó, blanca si restó; las más claras son de 2024 en adelante, meses que el minero no usó para crearla. Su peor caída fue de {usd(caida)}. {sel.ops ? `En papel lleva ${usd(sel.pap, { signo: true })} en ${sel.ops} operaciones. ` : ""}{leFalta(sel)}</p>
      </section>
      <h2 className="tras">Las que van detrás en el relieve</h2>
      <Lista h={h} dibujo={(x) => <Perfil v={M.e[x.n]} />} />
      <Avisos h={h} />
    </div>
  );
}
// perfil macizo de cada una, como vista desde el costado
function Perfil({ v }) {
  const p = v.filter((_, k) => k % 3 === 2).map((q) => q[0]), a = Math.max(...p, 1), n = p.length;
  return <svg viewBox="0 0 120 34" aria-hidden="true">{p.map((q, k) => <rect key={k} x={(k * 120) / n} width={120 / n - 0.5} y={33 - (Math.max(0, q) / a) * 32} height={Math.max(1, (Math.max(0, q) / a) * 32)} fill={q >= (p[k - 1] ?? 0) ? "#2b7f8c" : "#cfe0e3"} />)}</svg>;
}
