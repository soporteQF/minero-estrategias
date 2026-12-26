import { memo, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useAncho } from "../lib/datos";
import { cortes, cortoUsd, esc } from "../lib/ejes";
import { MESES_CORTOS, num, usd } from "../lib/fmt";
import { anima, useVisto } from "../lib/motor";

const VERDE = "#06c54b", ROJO = "#f7525f";

/* De miles a unas pocas: el chorro se angosta en cada filtro. El ancho sigue la raíz del número, para que las últimas se vean */
export function Embudo({ pasos }) {
  const [ref, w] = useAncho(), [caja, visto] = useVisto(), tapa = useRef(null);
  const n = pasos.length, alza = w < 820, H = alza ? n * 82 : 360, eje = alza ? w * 0.23 : 188, g = alza ? w * 0.19 : 92;
  const largo = alza ? H : w, paso = largo / n, r = (v) => Math.max(v ? 2.5 : 0.6, g * Math.sqrt(v / Math.max(1, pasos[0][2])));
  const cuerpo = useMemo(() => {
    if (!w) return "";
    const P = (p, y) => (alza ? `${(eje + y).toFixed(1)} ${p.toFixed(1)}` : `${p.toFixed(1)} ${(eje + y).toFixed(1)}`), e = paso * 0.2;
    const T = pasos.map(([, , v], i) => ({ a: i * paso, b: (i + 0.62) * paso, c: (i + 1) * paso, k: r(v), z: r(pasos[Math.min(n - 1, i + 1)][2]) }));
    const ida = T.map((q) => `L${P(q.b, -q.k)}C${P(q.b + e, -q.k)} ${P(q.c - e, -q.z)} ${P(q.c, -q.z)}`).join(""), vuelta = [...T].reverse().map((q) => `L${P(q.c, q.z)}C${P(q.c - e, q.z)} ${P(q.b + e, q.k)} ${P(q.b, q.k)}L${P(q.a, q.k)}`).join("");
    return `M${P(0, -T[0].k)}${ida}${vuelta}Z`;
  }, [w, pasos]); // eslint-disable-line
  useLayoutEffect(() => { if (!w || !visto) return; return anima(900, (k) => tapa.current?.setAttribute(alza ? "height" : "width", (alza ? H : w) * k)); }, [w, visto, pasos]); // eslint-disable-line
  return (
    <div ref={caja}><div ref={ref} className="embudo" style={{ height: H }}>
      {w > 0 && <svg width={w} height={H} role="img" aria-label={pasos.map(([t, , v]) => `${t}: ${num(v)}`).join(". ")}>
        <defs><linearGradient id="chorro" x1="0" y1="0" x2={alza ? 1 : 0} y2={alza ? 0 : 1}><stop offset="0" stopColor="#04803a" /><stop offset=".32" stopColor="#4fe888" /><stop offset=".62" stopColor={VERDE} /><stop offset="1" stopColor="#035a27" /></linearGradient><clipPath id="corta"><rect ref={tapa} width={alza ? w : 0} height={alza ? 0 : H} /></clipPath></defs>
        {pasos.map((p, i) => i > 0 && <path key={p[0]} d={alza ? `M0 ${i * paso}H${w}` : `M${i * paso} 0V${H}`} stroke="#2b3032" />)}
        <path d={cuerpo} transform="translate(0 7)" fill="rgba(0,0,0,.55)" clipPath="url(#corta)" /><path d={cuerpo} fill="url(#chorro)" clipPath="url(#corta)" />
        {pasos.map(([t, s, v], i) => { const x = alza ? w * 0.47 : i * paso + (i ? 18 : 26), y = alza ? i * paso + 34 : 56; return <g key={t}><text className="e-n" x={x} y={y}>{num(v)}</text><text className="e-t" x={x} y={alza ? y + 21 : H - 34}>{t}</text><text x={x} y={alza ? y + 38 : H - 13}>{s}</text></g>; })}
      </svg>}
    </div></div>
  );
}

/* Tres tramos: con cuáles años se diseñó, con cuáles se comprobó y los que nunca vio */
export function Tramos({ y3 }) {
  const mx = Math.max(...y3.map((v) => Math.abs(v || 0)), 1), T = [["2017 a 2021", "con estos se diseñó"], ["2022 y 2023", "con estos se comprobó"], ["Desde 2024", "nunca los vio"]];
  return <div className="tramos" role="img" aria-label={y3.map((v, i) => `${T[i][0]}: ${usd(v, { signo: true })} al año`).join(". ")}>{y3.map((v, i) => <div key={i}><p><strong>{usd(v, { signo: true })}</strong></p><i><u className={v < 0 ? "q" : ""} style={{ height: `${Math.max(1.5, (100 * Math.abs(v || 0)) / mx)}%`, animationDelay: `${i * 90}ms` }} /></i><b>{T[i][0]}</b><small>{T[i][1]}</small></div>)}</div>;
}

/* Mes a mes: sube en verde, baja en rojo; el largo es lo que ganó o perdió */
export const Meses = memo(function Meses({ meses }) {
  const [sel, setSel] = useState(null);
  const { anios, por, max } = useMemo(() => {
    const p = {}; meses.forEach(([ym, v]) => { (p[Math.floor(ym / 100)] ||= {})[ym % 100] = v; });
    return { por: p, anios: Object.keys(p).map(Number).filter((a) => a >= 2017), max: Math.max(...meses.map((x) => Math.abs(x[1])), 1) };
  }, [meses]);
  const todos = anios.flatMap((a) => Object.values(por[a])), gana = todos.filter((v) => v > 0).length;
  const toca = (e) => { const d = e.target.closest?.("[data-m]"); if (d) setSel(d.dataset.m); };
  const dice = sel && (() => { const [a, k] = sel.split("-").map(Number); return `${MESES_CORTOS[k - 1]} ${a}: ${por[a][k] === undefined ? "sin operaciones" : usd(por[a][k], { signo: true })}`; })();
  return (
    <div className="vidrio hundido">
      <p className="lee" aria-live="polite">{dice || `Ganó ${gana} de ${todos.length} meses. Toca uno para ver su cifra.`}</p>
      <div className="meses" onPointerOver={toca} onClick={toca}>
        <span />{MESES_CORTOS.map((x) => <span key={x}>{x[0].toUpperCase()}</span>)}<span>Año</span>
        {anios.map((a) => [<span key={a}>{a}</span>, ...MESES_CORTOS.map((_, k) => { const v = por[a][k + 1], id = `${a}-${k + 1}`; return <i key={id} data-m={id} className={sel === id ? "on" : ""}>{v !== undefined && <u className={v < 0 ? "q" : ""} style={{ height: `${Math.max(5, 50 * Math.sqrt(Math.abs(v) / max))}%` }} />}</i>; }), <em key={`t${a}`}>{usd(Object.values(por[a]).reduce((s, v) => s + v, 0), { signo: true })}</em>])}
      </div>
    </div>
  );
});

/* Cómo puede salir un año cualquiera: una loma, no barras sueltas */
export function UnAnio({ mc }) {
  const [ref, w] = useAncho(), alto = 250, n = mc.hist.length, paso = (mc.hasta - mc.desde) / n, mx = Math.max(...mc.hist);
  const x = esc(mc.desde, mc.hasta, 0, w), y = esc(0, mx, alto - 30, 64), P = mc.hist.map((c, i) => [x(mc.desde + (i + 0.5) * paso), y(c)]);
  const s = P.map((p, i) => [p[0], (P[Math.max(0, i - 1)][1] + 2 * p[1] + P[Math.min(n - 1, i + 1)][1]) / 4]), li = s.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(""), area = `${li}L${s.at(-1)[0]} ${alto - 30}L${s[0][0]} ${alto - 30}Z`, cero = Math.max(0, x(0));
  return (
    <div ref={ref} className="graf vidrio hundido" style={{ height: alto }}>
      {w > 0 && <svg width={w} height={alto} role="img" aria-label={`Un año normal gana ${usd(mc.p50)}; uno malo ${usd(mc.p5)}; uno bueno ${usd(mc.p95)}`}>
        <defs><linearGradient id="loma" x1="0" y1="0" x2={w} y2="0" gradientUnits="userSpaceOnUse"><stop offset={cero / w} stopColor={ROJO} /><stop offset={cero / w} stopColor={VERDE} /></linearGradient></defs>
        <path d={area} fill="url(#loma)" opacity=".3" /><path d={li} fill="none" stroke="url(#loma)" strokeWidth="2.6" strokeLinejoin="round" /><path d={`M0 ${alto - 30}H${w}`} className="cero" />
        {[[mc.p5, "Año malo", "start", 6], [mc.p50, "Normal", "middle", 0], [mc.p95, "Año bueno", "end", 0]].map(([v, t, an, dx]) => <g key={t}><path d={`M${x(v)} 50V${alto - 30}`} className="nivel-l" /><text className="tramo" x={x(v) + (an === "end" ? 10 : an === "start" ? -10 : 0) + dx} y="20" textAnchor={an}>{usd(v, { signo: true })}</text><text x={x(v) + (an === "end" ? 10 : an === "start" ? -10 : 0) + dx} y="39" textAnchor={an}>{t}</text></g>)}
        {cortes(mc.desde, mc.hasta, w < 500 ? 3 : 6).map((t) => <text key={t} x={x(t)} y={alto - 9} textAnchor={x(t) < 24 ? "start" : x(t) > w - 24 ? "end" : "middle"}>{cortoUsd(t)}</text>)}
      </svg>}
    </div>
  );
}

/* A qué hora gana: ranuras que se llenan */
export function Horas({ datos }) {
  const max = Math.max(...datos.map((d) => Math.abs(d[1])), 1);
  return <ul className="horas">{datos.map(([h, v, n]) => <li key={h}><b>{h}:00</b><i className="ranura"><u className={v < 0 ? "q" : ""} style={{ transform: `scaleX(${Math.max(0.01, Math.abs(v) / max)})` }} /></i><strong>{usd(v, { signo: true })}</strong><small>{num(n)} operaciones</small></li>)}</ul>;
}

/* De las que llegaron a ir perdiendo tanto, cuántas terminaron ganando. Solo donde quedan 20 operaciones o más */
export const Aguante = memo(function Aguante({ p }) {
  const [ref, w] = useAncho(), [sel, setSel] = useState(null), alto = w < 640 ? 270 : 330, m = { l: 14, r: 20, t: 40, b: 36 };
  const L = useMemo(() => {
    const o = p.map((q) => [Math.max(0, -q[0]), q[2] > 0]).sort((a, b) => a[0] - b[0]), tope = o[Math.max(0, o.length - 20)][0], r = [];
    for (let k = 0; k <= 60; k++) { const x = (tope * k) / 60, q = o.filter((z) => z[0] >= x); r.push([x, (100 * q.filter((z) => z[1]).length) / q.length, q.length]); }
    return r;
  }, [p]);
  const k = sel ?? Math.max(1, L.findIndex((q) => q[2] <= p.length / 2)), hi = Math.max(...L.map((q) => q[1])) * 1.15, x = esc(0, L.at(-1)[0], m.l, w - m.r), y = esc(0, hi, alto - m.b, m.t), li = L.map((q, i) => `${i ? "L" : "M"}${x(q[0]).toFixed(1)} ${y(q[1]).toFixed(1)}`).join("");
  const mueve = (e) => { const r = e.currentTarget.getBoundingClientRect(); setSel(Math.max(0, Math.min(60, Math.round(((e.clientX - r.left - m.l) / (w - m.l - m.r)) * 60)))); };
  return (
    <>
      <p className="grito">{L[k][0] < 1 ? `De cada 100 operaciones, gana ${num(L[k][1])}` : `De las que llegaron a perder ${usd(L[k][0])} o más, terminaron ganando ${num(L[k][1])} de cada 100`}</p>
      <div ref={ref} className="graf vidrio hundido" style={{ height: alto }} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={() => setSel(null)}>
        {w > 0 && <svg width={w} height={alto} role="img" aria-label="Cuántas se recuperan según lo que llegaron a perder">
          <defs><linearGradient id="agua" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={VERDE} stopOpacity=".34" /><stop offset="1" stopColor={VERDE} stopOpacity="0" /></linearGradient></defs>
          {cortes(0, hi, 3).map((t) => <g key={t}><path d={`M0 ${y(t)}H${w}`} className={t ? "eje" : "cero"} />{t > 0 && <text x={w - m.r} y={y(t) - 6} textAnchor="end">{t} de 100</text>}</g>)}
          <path d={`${li}L${x(L.at(-1)[0])} ${y(0)}L${x(0)} ${y(0)}z`} fill="url(#agua)" /><path d={li} transform="translate(0 5)" stroke="rgba(0,0,0,.6)" strokeWidth="4" fill="none" /><path d={li} fill="none" stroke={VERDE} strokeWidth="3" strokeLinejoin="round" />
          <path d={`M${x(L[k][0])} ${m.t - 12}V${alto - m.b}`} className="nivel-l" /><circle cx={x(L[k][0])} cy={y(L[k][1])} r="7" fill="#fff" stroke="#0e1011" strokeWidth="3" />
          {cortes(0, L.at(-1)[0], w < 500 ? 3 : 6).map((t) => <text key={t} x={x(t)} y={alto - 11} textAnchor={t ? (x(t) > w - 40 ? "end" : "middle") : "start"}>{t ? `−${usd(t)}` : "$0"}</text>)}
        </svg>}
      </div>
    </>
  );
});

/* Qué pasa si se mueve un número: meseta o pico */
export function Vecinos({ d }) {
  const [ref, w] = useAncho(), [i, setI] = useState(null), alto = 120, k = i ?? d.centro, malo = d.forma === "pico" || d.forma === "fragil", col = malo ? ROJO : VERDE;
  const lo = Math.min(0, ...d.y), hi = Math.max(...d.y, 0.1) * 1.12, x = esc(0, d.x.length - 1, 0, w), y = esc(lo, hi, alto - 8, 10), l = d.y.map((v, j) => `${j ? "L" : "M"}${x(j).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const mueve = (e) => { const r = e.currentTarget.getBoundingClientRect(); setI(Math.max(0, Math.min(d.x.length - 1, Math.round(((e.clientX - r.left) / w) * (d.x.length - 1))))); };
  const dec = d.unidad === "puntos" ? 1 : Number.isInteger(d.x[k]) ? 0 : 2, F = { meseta: "Aguanta: moverlo un poco casi no cambia nada.", irregular: "Aguanta, con altibajos.", pico: "Delicado: solo ese número funciona.", fragil: "Frágil: en ese número no gana." };
  return (
    <div className="vecino"><b>{d.que}</b><p>{num(d.x[k], dec)} {d.unidad}{k === d.centro ? ", el que usa" : ""}: {num(d.y[k], 2)}</p>
      <div ref={ref} className="graf vidrio hundido" onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={() => setI(null)} style={{ height: alto }}>
        {w > 0 && <svg width={w} height={alto} aria-hidden="true"><path d={`${l}L${w} ${y(0)}L0 ${y(0)}z`} fill={col} opacity=".26" /><path d={l} fill="none" stroke={col} strokeWidth="2.4" /><path d={`M0 ${y(0)}H${w}`} className="cero" /><path d={`M${x(d.centro)} 0V${alto}`} className="nivel-l" /><circle cx={Math.max(7, Math.min(w - 7, x(k)))} cy={y(d.y[k])} r="6" fill="#fff" stroke="#0e1011" strokeWidth="2.5" /></svg>}
      </div><small>{F[d.forma] || F.irregular}</small></div>
  );
}
