import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { pedir, useAncho } from "../lib/datos";
import { GRUPOS, aLaVista } from "../lib/etapas";
import { fecha, partesNombre, usd } from "../lib/fmt";
import { anima } from "../lib/motor";
import { cortes, cortoUsd } from "../lib/ejes";
import { Elegir } from "../ui/piezas";

// el verde es la que miras; las que se comparan van en azul y blanco: se distinguen también sin ver bien el color
const TONO = ["#06c54b", "#3f7bff", "#e9efef"], CLARO = ["#8dffb4", "#a9c4ff", "#ffffff"];
const RANGOS = [["todo", "Todo", 0], ["3a", "3 años", 756], ["1a", "1 año", 252], ["papel", "En papel", -1]];
const nom = (n) => partesNombre(n).titulo;
const entre = (a, b, k) => a + (b - a) * k;

// que la curva y sus caídas quepan en la primera pantalla
export const altoPantalla = (varias) => (innerWidth < 640 ? 284 : Math.max(varias ? 310 : 340, Math.min(560, innerHeight - (varias ? 560 : 490))));

/* El mínimo y el máximo de cada tramo de pantalla: se ve igual que con los 2.486 días y pesa mucho menos */
function camino(cx, v, i0, i1, X, Y, grano = 1.6) {
  const n = i1 - i0 + 1, caben = Math.max(2, Math.ceil(Math.abs(X(i1) - X(i0)) / grano));
  cx.moveTo(X(i0), Y(v(i0)));
  if (n <= caben * 2) { for (let i = i0 + 1; i <= i1; i++) cx.lineTo(X(i), Y(v(i))); return; }
  for (let k = 0; k < caben; k++) {
    const a = i0 + Math.floor((k * n) / caben), b = i0 + Math.floor(((k + 1) * n) / caben);
    let lo = a, hi = a;
    for (let i = a; i < b; i++) { if (v(i) < v(lo)) lo = i; if (v(i) > v(hi)) hi = i; }
    const p = Math.min(lo, hi), q = Math.max(lo, hi);
    cx.lineTo(X(p), Y(v(p))); if (q !== p) cx.lineTo(X(q), Y(v(q)));
  }
  cx.lineTo(X(i1), Y(v(i1)));
}
const correl = (a, b, i0) => {
  let n = 0, sa = 0, sb = 0, ab = 0, aa = 0, bb = 0;
  for (let i = Math.max(1, i0 + 1); i < a.length; i++) { const p = a[i] - a[i - 1], q = b[i] - b[i - 1]; n++; sa += p; sb += q; ab += p * q; aa += p * p; bb += q * q; }
  return (n * ab - sa * sb) / Math.sqrt((n * aa - sa * sa) * (n * bb - sb * sb) || 1);
};

/* La pantalla de vidrio: hasta tres curvas en la misma escala, cada una con su franja de caídas.
   Al cambiar de periodo o de estrategia la vista se desplaza de una a otra; nada salta.
   series: { n, t, v, alta, tenue }; las tenues van detrás, en gris, solo como contexto */
export function Pantalla({ f, series, alto, clave, titulo, rangos = RANGOS, reposo, mando, dice, sumar, quitar, mal, unidad = ", con 1 micro" }) {
  const [ran, setRan] = useState("todo");
  const c = useMemo(() => {
    if (!series) return null;
    const N = f.length, k = RANGOS.find((r) => r[0] === ran)[2], fijas = series.filter((s) => !s.tenue);
    const a = k === 0 ? 0 : k > 0 ? Math.max(0, N - 1 - k) : Math.max(0, f.findIndex((t) => t >= fijas[0].alta) - 1);
    let lo = 0, hi = 1, hondo = -1;
    const T = series.filter((s) => s.tenue).map((q) => { const b = a ? q.v[a] : 0; for (let i = a; i < N; i++) { const v = q.v[i] - b; if (v < lo) lo = v; if (v > hi) hi = v; } return { ...q, b, fin: q.v[N - 1] - b }; });
    const S = fijas.map((q, j) => {
      const b = a ? q.v[a] : 0, dd = new Float64Array(N); let mx = -1e18, pi = a;
      for (let i = a; i < N; i++) { const v = q.v[i] - b; if (v > mx) mx = v; dd[i] = v - mx; if (dd[i] < dd[pi]) pi = i; if (v < lo) lo = v; if (v > hi) hi = v; }
      hondo = Math.min(hondo, dd[pi]);
      return { ...q, b, dd, pi, j, fin: q.v[N - 1] - b };
    });
    return { f, N, a, lo, hi, hondo, S, T, ciego: f.findIndex((t) => t >= 20240101) };
  }, [f, series, ran]);
  const cifras = useRef([]), cuando = useRef(null), m = c?.S.length || 1;
  const quieta = reposo || `${ran === "todo" ? "Simulado desde 2017" : ran === "papel" ? `En papel desde el ${c ? fecha(c.S[0].alta) : ""}` : `Simulado en ${ran === "1a" ? "el último año" : "los últimos 3 años"}`}${unidad}`;
  const veredicto = c && dice?.(c), H = alto + (m - 1) * (innerWidth < 640 ? 22 : 34);
  return (
    <section className={`vidrio pantalla n${m}`} style={{ "--alto": `${H}px` }}>
      <div className="p-alto">
        <div className="p-t"><h2>{titulo}</h2><p ref={cuando}>{quieta}</p></div>
        {mando || (rangos && <Elegir etiqueta="Periodo" valor={ran} onChange={setRan} opciones={rangos.map(([k, t]) => [k, t])} />)}
      </div>
      <div className="claves">
        {(c?.S || []).map((s, j) => (
          <div key={s.n} className="clave" style={{ "--c": TONO[j] }}>
            <b>{s.t}</b>
            <strong ref={(e) => { cifras.current[j] = e; }}>{usd(s.fin, { signo: true })}</strong>
            {quitar && j > 0 && <button aria-label={`Quitar ${s.t}`} onClick={() => quitar(s.n)}>Quitar</button>}
          </div>))}
        {c && sumar}
      </div>
      {veredicto && <p className="veredicto">{veredicto}</p>}
      {mal ? <p className="veredicto">No se pudo cargar esta curva. Recarga la página en un momento.</p> : <Lienzo c={c} alto={H} cifras={cifras} cuando={cuando} reposo={quieta} clave={clave} />}
    </section>
  );
}

/* La curva de una estrategia, y hasta otras dos para compararla. Con «juntas» muestra esas y no deja sumar */
export function Curvas({ base, x, alto, titulo, juntas, dice = diceCual }) {
  const [otras, setOtras] = useState([]), [listas, setListas] = useState(null), [mal, setMal] = useState(false);
  const pide = (juntas || [x.n, ...otras]).join("|");
  useEffect(() => setOtras([]), [x?.n]);
  useEffect(() => {
    let vivo = true; setMal(false);
    const ns = pide.split("|");
    Promise.all(ns.map((n) => pedir(`e/${n}.json`))).then((ds) => vivo && setListas({ f: ds[0].fechas, s: ds.map((d, k) => ({ n: ns[k], t: nom(ns[k]), v: d.activa.equity, alta: d.activa.alta })) }), () => vivo && setMal(true));
    return () => { vivo = false; };
  }, [pide]);
  const libres = juntas ? [] : GRUPOS.map((g) => [g, base.lista.filter((e) => aLaVista(e) && e.g === g.k && e.g !== "guardada" && e.g !== "retirada" && e.n !== x.n && !otras.includes(e.n))]).filter(([, xs]) => xs.length);
  const sumar = !juntas && otras.length < 2 && (
    <label className="sumar"><span>{otras.length ? "Sumar otra" : "Comparar con otra"}</span>
      <select value="" onChange={(e) => { const n = e.target.value; if (n) setOtras((o) => [...o, n]); }}>
        <option value="" disabled>Elige una estrategia</option>
        {libres.map(([g, xs]) => <optgroup key={g.k} label={g.t}>{xs.map((e) => <option key={e.n} value={e.n}>{e.t}</option>)}</optgroup>)}
      </select></label>);
  return <Pantalla f={listas?.f} series={listas?.s} alto={alto} clave={juntas ? "juntas" : x.n} titulo={!juntas && listas?.s.length > 1 ? "¿Cuál habría ganado más?" : titulo || "¿Cuánto habría ganado?"} dice={(c) => (c.S.length > 1 ? dice(c) : null)} sumar={sumar} quitar={juntas ? null : (n) => setOtras((o) => o.filter((q) => q !== n))} mal={mal} />;
}
export const parecido = (c) => correl(c.S[0].v, c.S[1].v, c.a);
function diceCual(c) {
  const m = [...c.S].sort((a, b) => b.fin - a.fin)[0], q = [...c.S].sort((a, b) => b.dd[b.pi] - a.dd[a.pi])[0];
  const t = m === q ? `Gana más ${m.t}, y además es la que menos cae.` : `Gana más ${m.t} y la que menos cae es ${q.t}.`;
  if (c.S.length > 2) return t;
  const r = parecido(c);
  return `${t} ${r > 0.6 ? "Suelen ganar y perder los mismos días: juntas reparten poco el riesgo." : r > 0.2 ? "Coinciden solo algunos días: juntas reparten algo el riesgo." : "Ganan y pierden en días distintos: juntas reparten el riesgo."}`;
}

function Lienzo({ c, alto, cifras, cuando, reposo, clave }) {
  const [ref, w] = useAncho(), tela = useRef(null), est = useRef(null), para = useRef(null), geo = useRef(null);
  const raya = useRef(null), puntos = useRef([]), brillo = useRef(null);
  const chico = w < 640, L = { l: chico ? 12 : 26, r: chico ? 16 : c?.S.length > 1 ? 200 : 40, t: 22, hd: (c?.S.length || 1) > 1 ? c.S.length * (chico ? 34 : 46) + 10 : chico ? 62 : 92 };
  const H = alto, yb = H - L.hd - 34; // pie de la curva; debajo van los años y las caídas

  useLayoutEffect(() => {
    if (!c || !w) return;
    const d = Math.min(chico ? 2 : 1.5, devicePixelRatio || 1), t = tela.current, cx = t.getContext("2d");
    if (t.width !== Math.round(w * d) || t.height !== Math.round(H * d)) { t.width = Math.round(w * d); t.height = Math.round(H * d); }
    const e0 = est.current, nueva = !e0 || e0.clave !== clave;
    const todas = [...c.T, ...c.S], meta = { a: c.a, lo: c.lo, hi: c.hi, hondo: c.hondo, r: L.r, clave, s: Object.fromEntries(todas.map((s) => [s.n, { b: s.b, k: 1 }])) };
    const ini = nueva ? { ...meta, s: Object.fromEntries(todas.map((s) => [s.n, { b: s.b, k: 0 }])) } : { ...e0, s: Object.fromEntries(todas.map((s) => [s.n, e0.s[s.n] || { b: s.b, k: 0 }])) };
    const cifra0 = nueva ? c.S.map(() => 0) : c.S.map((s) => e0.cif?.[s.n] ?? 0);
    const pinta = (k) => {
      const q = { a: entre(ini.a, meta.a, k), lo: entre(ini.lo, meta.lo, k), hi: entre(ini.hi, meta.hi, k), hondo: entre(ini.hondo, meta.hondo, k), r: entre(ini.r, meta.r, k), clave, s: {}, cif: {} };
      for (const s of todas) q.s[s.n] = { b: entre(ini.s[s.n].b, s.b, k), k: entre(ini.s[s.n].k, 1, k) };
      est.current = q;
      c.S.forEach((s, j) => { q.cif[s.n] = entre(cifra0[j], s.fin, k); if (cifras.current[j]) cifras.current[j].textContent = usd(Math.round(q.cif[s.n]), { signo: true }); });
      cx.setTransform(d, 0, 0, d, 0, 0); geo.current = dibuja(cx, w, H, yb, L, c, q, chico, k === 1);
    };
    if (nueva && brillo.current) { brillo.current.classList.remove("pasa"); void brillo.current.offsetWidth; brillo.current.classList.add("pasa"); }
    let vivo = true;
    const arranca = () => { if (vivo) para.current = anima(nueva ? 1150 : 620, pinta, () => { para.current = null; }); };
    if (document.fonts.check("500 14px Acero")) arranca(); else document.fonts.load("500 14px Acero").finally(arranca);
    return () => { vivo = false; para.current?.(); };
  }, [c, w, alto]); // eslint-disable-line

  const lee = (i) => {
    const g = geo.current; if (!g || para.current) return;
    i = Math.max(c.a, Math.min(c.N - 1, i)); g.i = i;
    raya.current.style.cssText = `opacity:1;transform:translateX(${g.X(i)}px)`;
    c.S.forEach((s, j) => { const p = puntos.current[j]; if (p) p.style.cssText = `opacity:1;background:${TONO[j]};transform:translate(${g.X(i)}px,${g.Y(s.v[i] - s.b)}px)`; if (cifras.current[j]) cifras.current[j].textContent = usd(s.v[i] - s.b, { signo: true }); });
    const dd = c.S[0].dd[i];
    cuando.current.textContent = `${fecha(c.f[i])}${c.S.length === 1 ? (dd < 0 ? `, ${usd(-dd)} por debajo de su máximo` : ", en su máximo") : ""}`;
  };
  const mueve = (e) => { const g = geo.current; if (g) lee(Math.round(g.I(e.clientX - e.currentTarget.getBoundingClientRect().left))); };
  const sale = () => {
    if (!raya.current) return;
    raya.current.style.opacity = 0; puntos.current.forEach((p) => p && (p.style.opacity = 0));
    if (!para.current && c) c.S.forEach((s, j) => { if (cifras.current[j]) cifras.current[j].textContent = usd(s.fin, { signo: true }); });
    cuando.current.textContent = reposo; if (geo.current) geo.current.i = null;
  };
  const tecla = (e) => { const p = { ArrowLeft: -5, ArrowRight: 5 }[e.key]; if (!p || !geo.current) return; e.preventDefault(); lee((geo.current.i ?? c.N - 1) + p); };
  return (
    <div ref={ref} className="lienzo" style={{ height: H }} tabIndex={0} role="img" onKeyDown={tecla} onBlur={sale} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={sale} onPointerCancel={sale}
      aria-label={c ? `Dinero acumulado. ${c.S.map((s) => `${s.t}: ${usd(s.fin, { signo: true })}, peor caída ${usd(s.dd[s.pi])}`).join(". ")}` : "Cargando la curva"}>
      <canvas ref={tela} style={{ width: w || "100%", height: H }} />
      <i className="raya" ref={raya} style={{ height: H - 16 }} />
      {[0, 1, 2].map((j) => <i key={j} className="bola" ref={(e) => { puntos.current[j] = e; }} />)}
      <i className="brillo" ref={brillo} />
    </div>
  );
}

function dibuja(cx, w, H, yb, L, c, q, chico, quieta) {
  const x0 = L.l, x1 = w - q.r, N = c.N, techo = q.hi + (q.hi - q.lo) * 0.03;
  const X = (i) => x0 + ((i - q.a) / (N - 1 - q.a)) * (x1 - x0), I = (p) => q.a + ((p - x0) / (x1 - x0)) * (N - 1 - q.a);
  const Y = (v) => yb - ((v - q.lo) / (techo - q.lo)) * (yb - L.t), M = c.S.length, franja = M > 1 ? (L.hd - 10) / M : L.hd, techoD = (j) => H - L.hd + 4 + j * franja, D = (v, j = 0) => techoD(j) + (v / q.hondo) * (M > 1 ? franja - 7 : L.hd - 20); // cada una cae en su franja, con la misma escala
  const i0 = Math.max(0, Math.floor(q.a)), letra = chico ? 13 : 15, grano = quieta || chico ? 1.6 : 3; // en movimiento, un trazo más liviano
  cx.clearRect(0, 0, w, H); cx.lineJoin = quieta ? "round" : "bevel"; cx.lineCap = quieta ? "round" : "butt"; cx.textBaseline = "alphabetic";
  const texto = (t, x, y, col, al = "left", peso = 500) => { cx.font = `${peso} ${letra}px Acero`; cx.textAlign = al; cx.lineWidth = 5; cx.strokeStyle = "rgba(12,14,15,.9)"; cx.strokeText(t, x, y); cx.fillStyle = col; cx.fillText(t, x, y); };
  // marcas de dinero, grabadas en el vidrio
  const ejes = cortes(q.lo, techo, chico ? 3 : 4).filter((v) => Y(v) > L.t + 8);
  ejes.forEach((v) => { const y = Math.round(Y(v)) + 0.5; cx.lineWidth = 1; cx.strokeStyle = v === 0 ? "#5d6668" : "#2b3032"; cx.beginPath(); cx.moveTo(0, y); cx.lineTo(w, y); cx.stroke(); });
  // desde aquí, años que no vio al diseñarse
  const xc = X(c.ciego), hayC = xc > x0 + 30 && xc < x1 - 40;
  if (hayC) { cx.setLineDash([2, 5]); cx.strokeStyle = "#7d878a"; cx.beginPath(); cx.moveTo(xc, chico ? 18 : 6); cx.lineTo(xc, H - 12); cx.stroke(); cx.setLineDash([]); }
  // curvas: sombra sobre el vidrio, cuerpo y filo de luz
  const cort = (k, f) => { if (k >= 1) return f(); cx.save(); cx.beginPath(); cx.rect(0, 0, x0 + (x1 - x0) * k, H); cx.clip(); f(); cx.restore(); };
  const sola = c.S.length === 1;
  c.T.forEach((s) => { const { b, k } = q.s[s.n]; cort(k, () => { cx.beginPath(); camino(cx, (i) => s.v[i] - b, i0, N - 1, X, Y, 3); cx.lineWidth = 1.3; cx.strokeStyle = "#747f82"; cx.stroke(); }); });
  [...c.S].reverse().forEach((s) => {
    const { b, k } = q.s[s.n], v = (i) => s.v[i] - b, l = new Path2D(); // un solo trazo sirve para sombra, cuerpo y filo
    camino(l, v, i0, N - 1, X, Y, grano);
    cort(k, () => {
      if (sola) { const f = new Path2D(l); f.lineTo(X(N - 1), yb); f.lineTo(X(i0), yb); f.closePath(); const g = cx.createLinearGradient(0, L.t, 0, yb); g.addColorStop(0, "rgba(6,197,75,.34)"); g.addColorStop(1, "rgba(6,197,75,0)"); cx.fillStyle = g; cx.fill(f); }
      cx.translate(0, chico ? 4 : 6); cx.lineWidth = chico ? 3 : 4; cx.strokeStyle = "rgba(0,0,0,.6)"; if (quieta || sola) cx.stroke(l); cx.translate(0, chico ? -4 : -6);
      cx.lineWidth = (s.j ? 2.2 : 3) * (chico ? 0.85 : 1); cx.strokeStyle = TONO[s.j]; cx.stroke(l);
      if (!s.j) { cx.lineWidth = 0.9; cx.strokeStyle = CLARO[0]; cx.stroke(l); }
      // caídas: cuelgan desde su último máximo
      const a = Math.max(i0, c.a), dd = (i) => s.dd[i];
      cx.beginPath(); camino(cx, dd, a, N - 1, X, (z) => D(z, s.j), grano);
      cx.lineWidth = 1.4; cx.strokeStyle = sola ? "#f7525f" : TONO[s.j]; cx.stroke(); cx.lineTo(X(N - 1), D(0, s.j)); cx.lineTo(X(a), D(0, s.j)); cx.closePath(); cx.fillStyle = sola ? "rgba(247,82,95,.32)" : `${TONO[s.j]}4d`; cx.fill();
    });
  });
  cx.lineWidth = 1; cx.strokeStyle = "#5d6668"; cx.beginPath(); c.S.forEach((s) => { cx.moveTo(0, D(0, s.j) - 0.5); cx.lineTo(w, D(0, s.j) - 0.5); }); cx.stroke();
  ejes.forEach((v) => texto(cortoUsd(v), x0, Y(v) - 6, "#aeb8ba"));
  if (hayC && (sola || !chico)) texto(chico ? "No vio estos años" : "Años que no vio al diseñarse", chico ? Math.min(xc + 6, w - 112) : xc + 10, chico ? 14 : 18, "#dfe5e6");
  // años o meses
  let ant = -99;
  for (let i = Math.ceil(q.a) + 1; i < N; i++) {
    const corto = N - q.a < 400, z = corto ? Math.floor(c.f[i] / 100) : Math.floor(c.f[i] / 10000), y = corto ? Math.floor(c.f[i - 1] / 100) : Math.floor(c.f[i - 1] / 10000);
    if (z === y) continue;
    const p = X(i); if (p - ant < (chico ? 44 : 60) || p > x1 - 20) continue; ant = p;
    texto(corto ? fecha(z * 100 + 1, false).split(" ")[1] : z, p, yb + 21, "#aeb8ba");
  }
  if (quieta) c.S.forEach((s) => { const xp = X(s.pi), izq = xp > w * 0.55; texto(`${sola || !s.j ? "Peor caída " : ""}${usd(s.dd[s.pi])}`, xp + (izq ? -10 : 10), sola ? H - 13 : D(0, s.j) + franja - 9, sola ? "#ff9aa3" : CLARO[s.j], izq ? "right" : "left", 600); });
  // cada línea lleva su nombre en la punta
  const pt = [...c.T, ...c.S].map((s) => ({ s, y: Y(s.fin + s.b - q.s[s.n].b) })).sort((a, b) => a.y - b.y);
  pt.forEach(({ s, y }) => { if (q.s[s.n].k < 0.98) return; cx.beginPath(); cx.arc(X(N - 1), y, s.tenue ? 3 : chico ? 4.5 : 6, 0, 7); cx.fillStyle = s.tenue ? "#747f82" : TONO[s.j]; cx.fill(); cx.lineWidth = 2.5; cx.strokeStyle = "#0e1011"; cx.stroke(); });
  if (!sola && !chico) { // en el celular los nombres ya están justo encima
    const paso = letra + 6; let y0 = -99;
    const ys = pt.map(({ y }) => (y0 = Math.max(y, y0 + paso)));
    const pasa = Math.max(0, ys.at(-1) - (yb - 4)); if (pasa) for (let k = ys.length - 1, tope = yb - 4; k >= 0; k--) { ys[k] = Math.min(ys[k], tope); tope = ys[k] - paso; }
    pt.forEach(({ s }, k) => {
      if (q.s[s.n].k < 0.98) return;
      let t = s.t; cx.font = `650 ${letra}px Acero`; const cabe = q.r - 22; while (cx.measureText(t).width > cabe && t.length > 4) t = `${t.replace(/…$/, "").slice(0, -1).trimEnd()}…`;
      texto(t, x1 + 16, ys[k] + 5, s.tenue ? "#aeb8ba" : CLARO[s.j], "left", s.tenue ? 500 : 650);
    });
  }
  return { X, I, Y };
}
