import { memo, useMemo, useRef, useState } from "react";
import { useAncho } from "../lib/datos";
import { useVisto } from "../lib/motor";
import { usd, num, fecha, MESES_CORTOS } from "../lib/fmt";

const esc = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
function cortes(a, b, n) {
  const p = 10 ** Math.floor(Math.log10((b - a) / n || 1)), r = (b - a) / n / p;
  const s = p * (r >= 7 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1);
  const o = [];
  for (let v = Math.ceil(a / s) * s; v <= b + s * 1e-6; v += s) o.push(Math.abs(v) < s * 1e-6 ? 0 : v);
  return o;
}
const cortoUsd = (v) => (Math.abs(v) >= 1000 ? `${v < 0 ? "−" : ""}$${num(Math.abs(v) / 1000, Math.abs(v) % 1000 ? 1 : 0)} k` : usd(v));

// En vez de 2.486 puntos se dibuja el mínimo y el máximo de cada 2 píxeles: se ve igual y pesa diez veces menos
function trazo(vals, x, y, w) {
  const n = vals.length, caben = Math.max(40, Math.floor(w / 2));
  if (n <= caben * 2) return vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  let d = "";
  for (let k = 0; k < caben; k++) {
    const a = Math.floor((k * n) / caben), b = Math.floor(((k + 1) * n) / caben);
    let lo = a, hi = a;
    for (let i = a; i < b; i++) { if (vals[i] < vals[lo]) lo = i; if (vals[i] > vals[hi]) hi = i; }
    [Math.min(lo, hi), Math.max(lo, hi)].forEach((i) => { d += `${d ? "L" : "M"}${x(i).toFixed(1)} ${y(vals[i]).toFixed(1)}`; });
  }
  return `${d}L${x(n - 1).toFixed(1)} ${y(vals[n - 1]).toFixed(1)}`;
}

/* El puntero mueve la guía y el texto sin volver a dibujar el gráfico */
function useGuia(n, m, w, texto) {
  const linea = useRef(null), caja = useRef(null);
  const mover = (e) => {
    const r = e.currentTarget.getBoundingClientRect(), iw = w - m.l - m.r;
    const i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - m.l) / iw) * (n - 1))));
    const px = m.l + (i / (n - 1 || 1)) * iw;
    linea.current.style.transform = `translateX(${px}px)`; linea.current.style.opacity = 1;
    caja.current.textContent = texto(i); caja.current.style.opacity = 1;
    const cw = caja.current.offsetWidth;
    caja.current.style.transform = `translateX(${Math.max(0, Math.min(w - cw, px - cw / 2))}px)`;
  };
  const salir = () => { linea.current.style.opacity = 0; caja.current.style.opacity = 0; };
  return { ev: { onPointerMove: mover, onPointerDown: mover, onPointerLeave: salir }, nodos: <><i ref={linea} className="guia" /><span ref={caja} className="guia-t" /></> };
}

const TRAMOS = { IS: "Diseñada", OOS: "Comprobada", CIEGO: "Nunca vista" };

/* Dinero acumulado, con los tramos marcados y la caída debajo */
export const Curva = memo(function Curva({ fechas, series, periodos, desde = 0, alto = 260, caida = true, papelDesde }) {
  const [ref, w] = useAncho();
  const m = { l: 14, r: 56, t: 32, b: 24 };
  const c = useMemo(() => {
    const f = fechas.slice(desde);
    const ss = series.map((s) => { const b = desde ? s.v[desde - 1] || 0 : 0; return { ...s, v: s.v.slice(desde).map((x) => x - b) }; });
    let mx = 0;
    const dd = ss[0].v.map((v) => { mx = Math.max(mx, v); return v - mx; });
    return { f, ss, dd };
  }, [fechas, series, desde]);
  const n = c.f.length, hc = caida ? 54 : 0, h = alto - hc;
  const guia = useGuia(n, m, w, (i) => `${fecha(c.f[i])}: ${c.ss.map((s) => (c.ss.length > 1 ? `${s.t} ` : "") + usd(s.v[i], { signo: true })).join(" · ")}${caida ? ` · caída ${usd(c.dd[i])}` : ""}`);
  const dib = useMemo(() => {
    if (!w) return null;
    let lo = 0, hi = 1;
    c.ss.forEach((s) => s.v.forEach((v) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
    const x = esc(0, n - 1, m.l, w - m.r), y = esc(lo, hi, h - m.b, m.t);
    const pd = Math.min(...c.dd, -1), yd = esc(0, pd, alto - hc + 6, alto - 4);
    const anios = [];
    c.f.forEach((t, i) => { const a = Math.floor(t / 10000); if (i && a !== Math.floor(c.f[i - 1] / 10000)) anios.push([i, a]); });
    const salto = Math.ceil((anios.length * 44) / (w - m.r)) || 1;
    const tr = periodos ? Object.entries(periodos).map(([k, [a, b]]) => { const i = c.f.findIndex((t) => t >= a); let j = c.f.findIndex((t) => t > b); if (j < 0) j = n; return [k, i, j - 1]; }).filter(([, i, j]) => i >= 0 && j > i) : [];
    const ip = papelDesde ? c.f.findIndex((t) => t >= papelDesde) : -1;
    return { x, y, yd, pd, ejes: cortes(lo, hi, 4), anios: anios.filter((_, i) => i % salto === 0), tr, ip, t: c.ss.map((s) => trazo(s.v, x, y, w)).reverse(), cd: caida && `${trazo(c.dd, x, yd, w)}L${x(n - 1)} ${yd(0)}L${x(0)} ${yd(0)}z` };
  }, [c, w, alto]);
  return (
    <div ref={ref} className="graf pozo" style={{ height: alto }} {...guia.ev}>
      {dib && (
        <svg width={w} height={alto} role="img" aria-label={`Dinero acumulado de ${fecha(c.f[0])} a ${fecha(c.f[n - 1])}: ${usd(c.ss[0].v[n - 1], { signo: true })}`}>
          {dib.tr.map(([k, i, j], q) => <g key={k}>{q % 2 === 1 && <rect x={dib.x(i)} y={m.t - 20} width={dib.x(j) - dib.x(i)} height={h - m.b - m.t + 20} fill="var(--roca)" opacity=".6" />}{dib.x(j) - dib.x(i) > 74 && <text x={dib.x(i) + 6} y={22}>{TRAMOS[k]}</text>}</g>)}
          {dib.ejes.map((v) => <g key={v}><path d={`M0 ${dib.y(v)}H${w - m.r}`} className={v === 0 ? "cero" : "eje"} /><text x={w - m.r + 6} y={dib.y(v) + 4}>{cortoUsd(v)}</text></g>)}
          {dib.anios.map(([i, a]) => <text key={a} x={dib.x(i)} y={h - 5}>{a}</text>)}
          {dib.ip > 0 && <path d={`M${dib.x(dib.ip)} ${m.t - 6}V${h - m.b}`} className="hito" />}
          <g className="traza-a" key={`${c.f[0]}${c.ss.length}`}>{dib.t.map((d, i) => { const s = c.ss[c.ss.length - 1 - i]; return <path key={s.t} d={d} fill="none" stroke={s.color} strokeWidth={s.g || 2} strokeLinejoin="round" strokeDasharray={s.d} />; })}</g>
          {dib.cd && <><path d={dib.cd} fill="url(#perdida)" /><text x={w - m.r + 6} y={alto - 6}>{cortoUsd(dib.pd)}</text></>}
        </svg>
      )}
      {guia.nodos}
    </div>
  );
});

/* Papel contra el abanico de lo esperable */
export const Abanico = memo(function Abanico({ banda, papel, alto = 250 }) {
  const [ref, w] = useAncho(), [caja, visto] = useVisto();
  const m = { l: 14, r: 56, t: 16, b: 26 };
  const c = useMemo(() => {
    let s = 0;
    const con0 = (k) => [0, ...banda[k]];
    const p1 = con0("p1"), p5 = con0("p5"), p25 = con0("p25"), p50 = con0("p50");
    const esp = (p) => p50.map((v, i) => v + (v - p[i]));
    return { ac: [0, ...papel.map((p) => (s += p.pnl))], p1, p5, p25, p50, p75: esp(p25), p95: esp(p5) };
  }, [banda, papel]);
  const N = c.p50.length;
  const guia = useGuia(N, m, w, (i) => `Sesión ${i}: ${c.ac[i] !== undefined ? `lleva ${usd(c.ac[i], { signo: true })}, ` : ""}lo esperado ${usd(c.p50[i], { signo: true })}, límite ${usd(c.p1[i])}`);
  if (!w || !visto) return <div ref={caja}><div ref={ref} className="graf pozo" style={{ height: alto }} /></div>;
  const lo = Math.min(...c.p1, ...c.ac), hi = Math.max(...c.p95, ...c.ac);
  const x = esc(0, N - 1, m.l, w - m.r), y = esc(lo, hi, alto - m.b, m.t);
  const linea = (v) => v.map((q, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(q).toFixed(1)}`).join("");
  const banda2 = (a, b) => `${linea(a)}${[...b].map((q, i) => [q, i]).reverse().map(([q, i]) => `L${x(i).toFixed(1)} ${y(q).toFixed(1)}`).join("")}z`;
  const k = c.ac.length - 1;
  return (
    <div ref={caja}><div ref={ref} className="graf pozo" style={{ height: alto }} {...guia.ev}>
      <svg width={w} height={alto} role="img" aria-label={`En ${k} sesiones de papel lleva ${usd(c.ac[k], { signo: true })}; lo esperado era ${usd(c.p50[k])}`}>
        <path d={banda2(c.p1, c.p5)} fill="url(#perdida)" opacity=".75" />
        <path d={banda2(c.p5, c.p95)} fill="var(--roca)" /><path d={banda2(c.p25, c.p75)} fill="var(--roca2)" />
        {cortes(lo, hi, 4).map((v) => <g key={v}><path d={`M0 ${y(v)}H${w - m.r}`} className={v === 0 ? "cero" : "eje"} /><text x={w - m.r + 6} y={y(v) + 4}>{cortoUsd(v)}</text></g>)}
        {cortes(0, N - 1, w < 500 ? 4 : 8).filter((t) => t && Number.isInteger(t)).map((t) => <text key={t} x={x(t)} y={alto - 5} textAnchor="middle">{t === cortes(0, N - 1, w < 500 ? 4 : 8).find((q) => q > 0) ? `sesión ${t}` : t}</text>)}
        <path d={linea(c.p50)} fill="none" stroke="var(--gris)" strokeWidth="1.5" strokeDasharray="4 4" />
        <text x={x(N - 1) - 6} y={y(c.p50[N - 1]) - 7} textAnchor="end">Lo esperado</text>
        <text x={x(N - 1) - 6} y={y(c.p95[N - 1]) + 18} textAnchor="end">Rango normal</text>
        <text x={x(N - 1) - 6} y={y(c.p1[N - 1]) - 6} textAnchor="end" style={{ fill: "var(--siena)" }}>Alerta</text>
        {k > 0 && <g className="traza"><path pathLength="1" className="tz" d={linea(c.ac)} fill="none" stroke="var(--vivo)" strokeWidth="2.8" strokeLinejoin="round" /><circle className="tz-f" cx={x(k)} cy={y(c.ac[k])} r="5" fill="var(--vivo)" stroke="var(--papel)" strokeWidth="2" />
          <text className="tramo tz-f" x={x(k) + 9} y={y(c.ac[k]) + 5} style={{ fill: "var(--vivo)" }}>{usd(c.ac[k], { signo: true })}</text></g>}
      </svg>
      {guia.nodos}
    </div></div>
  );
});

/* Barras con su cifra: horas, meses del simulador */
export function Horas({ datos }) {
  const max = Math.max(...datos.map((d) => Math.abs(d[1])), 1);
  return (
    <div className="horas">{datos.map(([h, v, n]) => (
      <div key={h}><span>{h}:00</span><i><b className={v < 0 ? "pierde" : ""} style={{ width: `${Math.max(1, (100 * Math.abs(v)) / max)}%` }} /></i><em>{usd(v, { signo: true })}</em><small>{num(n)} op.</small></div>
    ))}</div>
  );
}

/* Mes a mes: la cantidad de tinta es el tamaño y la trama es pérdida */
export const Meses = memo(function Meses({ meses }) {
  const [sel, setSel] = useState(null);
  const { anios, por, max } = useMemo(() => {
    const p = {};
    meses.forEach(([ym, v]) => { const a = Math.floor(ym / 100); (p[a] ||= {})[ym % 100] = v; });
    return { por: p, anios: Object.keys(p).map(Number).filter((a) => a >= 2017), max: Math.max(...meses.map((x) => Math.abs(x[1])), 1) };
  }, [meses]);
  const tocar = (e) => { const d = e.target.closest?.("[data-m]"); if (d) setSel(d.dataset.m); };
  const dice = sel && (() => { const [a, k] = sel.split("-").map(Number); return `${MESES_CORTOS[k - 1]} ${a}: ${por[a][k] === undefined ? "sin operaciones" : usd(por[a][k], { signo: true })}`; })();
  return (
    <>
      <div className="meses" onPointerOver={tocar} onClick={tocar}>
        <span />{MESES_CORTOS.map((x) => <span key={x}>{x[0]}</span>)}<span>Año</span>
        {anios.map((a) => [
          <span key={a}>{a}</span>,
          ...MESES_CORTOS.map((_, k) => {
            const v = por[a][k + 1], t = v === undefined ? 0 : Math.sqrt(Math.abs(v) / max);
            return <i key={`${a}${k}`} data-m={`${a}-${k + 1}`} className={sel === `${a}-${k + 1}` ? "on" : ""}>{v !== undefined && <b className={v < 0 ? "pierde" : ""} style={{ height: `${Math.max(8, t * 100)}%` }} />}</i>;
          }),
          <em key={`t${a}`}>{usd(Object.values(por[a]).reduce((s, v) => s + v, 0), { signo: true })}</em>,
        ])}
      </div>
      <p className="lee" aria-live="polite">{dice || "Toca un mes para ver su cifra."}</p>
    </>
  );
});

/* Cómo puede salir un año cualquiera */
export function UnAnio({ mc }) {
  const [ref, w] = useAncho();
  const alto = 170, n = mc.hist.length, paso = (mc.hasta - mc.desde) / n, mx = Math.max(...mc.hist);
  const x = esc(mc.desde, mc.hasta, 0, w);
  let bien = "", mal = "";
  mc.hist.forEach((c, i) => {
    const a = mc.desde + i * paso, h = (c / mx) * (alto - 60), d = `M${(x(a) + 0.5).toFixed(1)} ${alto - 22}v${-h.toFixed(1)}h${Math.max(1, x(a + paso) - x(a) - 1).toFixed(1)}v${h.toFixed(1)}z`;
    if (a + paso <= 0) mal += d; else bien += d;
  });
  return (
    <div ref={ref} className="graf pozo" style={{ height: alto }}>
      {w > 0 && (
        <svg width={w} height={alto} role="img" aria-label={`Un año normal gana ${usd(mc.p50)}; uno malo ${usd(mc.p5)}; uno bueno ${usd(mc.p95)}`}>
          <path d={bien} fill="var(--roca3)" /><path d={mal} fill="url(#perdida)" />
          {[[mc.p5, "malo", "start"], [mc.p50, "normal", "middle"], [mc.p95, "bueno", "end"]].map(([v, t, an]) => <g key={t}><path d={`M${x(v)} 32V${alto - 22}`} className="hito" /><text className="fuerte" x={x(v)} y="12" textAnchor={an}>{usd(v)}</text><text x={x(v)} y="26" textAnchor={an}>{t}</text></g>)}
          {cortes(mc.desde, mc.hasta, w < 500 ? 3 : 6).map((t) => <text key={t} x={x(t)} y={alto - 5} textAnchor={x(t) < 20 ? "start" : x(t) > w - 20 ? "end" : "middle"}>{cortoUsd(t)}</text>)}
        </svg>
      )}
    </div>
  );
}

/* Cuánto sufre y cuánto llega a ganar: 600 puntos en dos trazos */
export const Puntos = memo(function Puntos({ p }) {
  const [ref, w] = useAncho();
  const alto = 240, m = { l: 50, r: 8, t: 10, b: 24 };
  const lx = Math.min(...p.map((q) => q[0]), -1), hy = Math.max(...p.map((q) => q[1]), 1);
  const x = esc(lx, 0, m.l, w - m.r), y = esc(0, hy, alto - m.b, m.t);
  const d = (f) => p.filter(f).map((q) => `M${x(q[0]).toFixed(1)} ${y(q[1]).toFixed(1)}h0`).join("");
  return (
    <div ref={ref} className="graf pozo" style={{ height: alto }}>
      {w > 0 && (
        <svg width={w} height={alto} role="img" aria-label="Cada punto es una operación">
          {cortes(0, hy, 4).map((t) => <g key={t}><path d={`M${m.l} ${y(t)}H${w - m.r}`} className={t ? "eje" : "cero"} /><text x={m.l - 6} y={y(t) + 4} textAnchor="end">{cortoUsd(t)}</text></g>)}
          {cortes(lx, 0, w < 500 ? 3 : 5).map((t) => <text key={t} x={x(t)} y={alto - 5} textAnchor={t ? "middle" : "end"}>{cortoUsd(t)}</text>)}
          <path d={d((q) => q[2] < 0)} stroke="var(--siena)" strokeWidth="5" strokeLinecap="square" opacity=".55" />
          <path d={d((q) => q[2] >= 0)} stroke="var(--tinta)" strokeWidth="5" strokeLinecap="round" opacity=".5" />
        </svg>
      )}
    </div>
  );
});

/* Qué pasa si se mueve un número: meseta o pico */
export function Vecinos({ d }) {
  const [ref, w] = useAncho();
  const [i, setI] = useState(null);
  const alto = 78, k = i ?? d.centro, malo = d.forma === "pico" || d.forma === "fragil";
  const lo = Math.min(0, ...d.y), hi = Math.max(...d.y, 0.1) * 1.1;
  const x = esc(0, d.x.length - 1, 5, w - 5), y = esc(lo, hi, alto - 5, 5);
  const l = d.y.map((v, j) => `${j ? "L" : "M"}${x(j).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const mover = (e) => { const r = e.currentTarget.getBoundingClientRect(); setI(Math.max(0, Math.min(d.x.length - 1, Math.round(((e.clientX - r.left - 5) / (w - 10)) * (d.x.length - 1))))); };
  const dec = d.unidad === "puntos" ? 1 : Number.isInteger(d.x[k]) ? 0 : 2;
  const F = { meseta: "Aguanta: moverlo un poco casi no cambia nada", irregular: "Aguanta, con altibajos", pico: "Delicado: solo ese número funciona", fragil: "Frágil: en ese número no gana" };
  return (
    <div className="vecinos">
      <b>{d.que}: {num(d.x[k], dec)} {d.unidad}{k === d.centro ? " (el que usa)" : ""}</b><span>ganancia por riesgo {num(d.y[k], 2)}</span>
      <div ref={ref} onPointerMove={mover} onPointerDown={mover} onPointerLeave={() => setI(null)} style={{ height: alto }}>
        {w > 0 && <svg width={w} height={alto} aria-hidden="true"><path d={`${l}L${x(d.x.length - 1)} ${y(0)}L${x(0)} ${y(0)}z`} fill={malo ? "url(#perdida)" : "var(--roca)"} /><path d={l} fill="none" stroke="var(--tinta)" strokeWidth="2" /><path d={`M0 ${y(0)}H${w}`} className="cero" /><path d={`M${x(k)} 0V${alto}`} className="hito" /><rect x={x(k) - 4} y={y(d.y[k]) - 4} width="8" height="8" fill="var(--tinta)" /></svg>}
      </div>
      <small>{F[d.forma] || F.irregular}</small>
    </div>
  );
}

/* Mapa de parecidos: 5 trazos en vez de 729 celdas */
export const Parecidas = memo(function Parecidas({ nombres, matriz, corto }) {
  const [ref, w] = useAncho();
  const [s, setS] = useState(null);
  const n = nombres.length, lado = Math.min(w, 560), c = lado / n;
  const t = useMemo(() => {
    const g = ["", "", "", "", ""];
    matriz.forEach((f, i) => f.forEach((v, j) => { if (i === j) return; const k = v > 0.6 ? 4 : v > 0.4 ? 3 : v > 0.2 ? 2 : v > 0 ? 1 : 0; g[k] += `M${(j * c).toFixed(1)} ${(i * c).toFixed(1)}h${(c - 1).toFixed(1)}v${(c - 1).toFixed(1)}h-${(c - 1).toFixed(1)}z`; }));
    return g;
  }, [matriz, c]);
  const mover = (e) => { const r = e.currentTarget.getBoundingClientRect(), j = Math.floor((e.clientX - r.left) / c), i = Math.floor((e.clientY - r.top) / c); if (i >= 0 && j >= 0 && i < n && j < n) setS(i === j ? null : [i, j]); };
  return (
    <div ref={ref}>
      {w > 0 && <svg width={lado} height={lado} onPointerMove={mover} onPointerDown={mover} role="img" aria-label="Cuánto se mueven juntas, de dos en dos">
        {t.map((d, k) => <path key={k} d={d} fill={["var(--roca)", "var(--roca2)", "var(--roca3)", "var(--gris)", "var(--siena)"][k]} />)}
        {s && <rect x={s[1] * c} y={s[0] * c} width={c - 1} height={c - 1} fill="none" stroke="var(--tinta)" strokeWidth="2.5" />}
      </svg>}
      <p className="lee">{s ? `${corto(nombres[s[0]])} y ${corto(nombres[s[1]])}: ${num(matriz[s[0]][s[1]], 2)}` : "Toca un cuadro para ver qué dos son. En rojo, por encima de 0.60."}</p>
    </div>
  );
});
