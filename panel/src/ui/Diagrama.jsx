import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useAncho } from "../lib/datos";
import { anima, useVisto } from "../lib/motor";
import { num } from "../lib/fmt";
import { opera } from "../lib/opera";
import { Elegir } from "./piezas";
import { esc } from "../lib/ejes";

// Velas inventadas para explicar la regla. 0 es la entrada y −1 el stop; cada una abre donde cerró la anterior.
const ANTES = {
  zona: [-1.35, [-1.1, -0.75, -0.55, 0]], ruptura: [-1.3, [-0.95, -1.1, -0.62, 0]],
  retesteo: [-1.5, [-0.7, 0.25, -0.1, -0.42, 0]], cruce: [-0.75, [-1.0, -1.25, -0.8, -0.45, 0]], barrido: [0.05, [-0.2, -0.45, -0.72, 0]],
};
const SIGUE = { bien: [0.12, 0.07, 0.27, 0.45, 0.4, 0.6, 0.77, 0.72, 1], mal: [-0.34, -1.05, -1.3, -1.12, -1.5, -1.42, -1.7, -1.55, -1.8] };
const MECHA = [[0.1, 0.13], [0.16, 0.07], [0.07, 0.16], [0.09, 0.08], [0.15, 0.1], [0.06, 0.14], [0.12, 0.06]];
function dibuja(f, caso, meta) {
  const [ini, pre] = ANTES[f];
  let a = ini;
  return [...pre, ...SIGUE[caso].map((v) => (caso === "bien" ? v * meta : v))].map((c, i) => {
    const e = i === pre.length - 1, [u, d] = MECHA[i % MECHA.length], ab = a; a = c;
    const baja = f === "barrido" && i === pre.length - 1 ? 0.24 : d; // la mecha del barrido
    return [ab, Math.max(ab, c) + (e ? 0.05 : u), Math.min(ab, c) - baja, c];
  });
}

export const hayDiagrama = (s) => !!opera(s);

/* Cómo opera, dibujado con sus reglas. La operación se arma vela por vela. */
export function Diagrama({ s, irReglas, alto = 320 }) {
  const [ref, w] = useAncho(), [caja, visto] = useVisto();
  const [k, setK] = useState("bien"), [vez, setVez] = useState(0);
  const O = useMemo(() => opera(s), [s]), bien = k === "bien";
  const meta = Math.min(3.2, Math.max(1.2, O.r || 2.4)), V = useMemo(() => dibuja(O.f, k, meta), [O, k, meta]);
  const e = ANTES[O.f][1].length - 1, sale = bien ? V.length - 1 : O.vuelve ? e + 1 : e + 2, m = { l: 12, r: 14, t: 34, b: 30 };
  const x = esc(-0.6, V.length - 0.4, m.l, w - m.r), y = esc(-2.05, Math.max(2.4, meta) + 0.15, alto - m.b, m.t), an = Math.max(6, (x(1) - x(0)) * 0.62);
  const ps = bien ? meta : O.vuelve ? V[sale][3] : -1, seg = (i) => i * 0.085, dib = useRef(null);
  const li = (g, a = 0, b = V.length - 1) => { let d = ""; for (let i = a; i <= b; i++) d += `${i === a ? "M" : "L"}${x(i).toFixed(1)} ${y(g(i)).toFixed(1)}`; return d; };
  // la línea contra la que se mide la entrada
  const ref0 = { zona: (i) => -0.62 + 0.42 * Math.sqrt((i + 1) / 4), ruptura: () => -0.34, retesteo: (i) => -0.6 + 0.06 * i, cruce: (i) => -0.62 + 0.035 * i, barrido: () => -0.6 }[O.f];
  let em = V[0][3] - 0.25;
  const ema = O.f === "cruce" ? V.map((q) => (em += (q[3] - em) * 0.42)) : null;
  const yn = O.f === "zona" ? alto - m.b - 9 : Math.min(alto - m.b - 8, y(ref0(V.length - 1)) + 17);
  const ac = s.rachas?.acierto, veces = ac && s.stats ? (s.stats.pf * (100 - ac)) / ac : null;
  const cambia = (q) => { setK(q); setVez((v) => v + 1); };
  // un solo reloj mueve todas las piezas: con una animación por vela el navegador guardaba una capa de cada una y se frenaba
  useLayoutEffect(() => {
    if (!visto || !dib.current) return;
    const P = [...dib.current.querySelectorAll("[data-t]")].map((n) => ({ n, t: +n.dataset.t, d: +n.dataset.d, ox: n.dataset.x, oy: n.dataset.y, u: -1 }));
    const total = Math.max(...P.map((q) => q.t + q.d));
    return anima(total * 1000, (a) => P.forEach((q) => {
      const u = Math.max(0, Math.min(1, (a * total - q.t) / q.d)); if (u === q.u) return; q.u = u;
      if (q.oy) q.n.setAttribute("transform", `translate(0 ${q.oy * (1 - u)}) scale(1 ${u})`);
      else if (q.ox) q.n.setAttribute("transform", `translate(${q.ox * (1 - u)} 0) scale(${u} 1)`);
      if (!q.ox) q.n.setAttribute("opacity", q.oy ? Math.min(1, u * 3) : u);
    }), null, true);
  }, [k, vez, visto, w, V]);
  return (
    <div className="diagrama" ref={caja}>
      <div className="mandos-l"><Elegir etiqueta="Ejemplo" valor={k} onChange={cambia} opciones={[["bien", "Sale bien"], ["mal", "Sale mal"]]} />
        <button className="boton sec corto" onClick={() => setVez((v) => v + 1)}>Repetir</button></div>
      <div ref={ref} className="graf pozo quieto" style={{ height: alto }}>
        {w > 0 && (
          <svg ref={dib} key={`${k}${vez}${visto}`} className={visto ? "arma" : "espera-v"} width={w} height={alto} role="img" aria-label={`Ejemplo de una compra que sale ${k}: entrada, stop y salida`}>
            {[-1.5, -0.5, 0.5, 1.5, 2.5].map((v) => y(v) > m.t && <path key={v} d={`M0 ${y(v)}H${w}`} className="eje" />)}
            {O.f === "zona" && <path d={`${li(ref0)}L${x(V.length - 1)} ${alto - m.b}L${x(0)} ${alto - m.b}z`} fill="var(--tinta)" opacity=".045" />}
            <path d={li(ref0)} className="nivel-l" />
            {ema && <path d={li((i) => ema[i])} fill="none" stroke="var(--azul2)" strokeWidth="1.8" />}
            <rect className="caja-op" x={x(e)} y={y(Math.max(0, ps))} width={Math.max(0, x(sale) - x(e))} height={Math.abs(y(0) - y(ps))} fill={bien ? "var(--sube)" : "var(--siena)"} data-t={seg(e + 1)} data-d={seg(sale - e)} data-x={x(e)} />
            <g className="sale-v" data-t={seg(e + 1)} data-d=".22">
              <path d={`M${x(e)} ${y(0)}H${x(sale)}`} stroke="var(--azul2)" strokeWidth="1.4" />
              <path d={`M${x(e)} ${y(-1)}H${x(sale)}`} stroke="var(--siena)" strokeWidth="1.6" strokeDasharray="5 4" /><text x={x(sale) - 2} y={y(-1) + (bien ? 15 : -6)} textAnchor="end" className="tramo" style={{ fill: "var(--siena)" }}>Stop</text>
              {bien && O.r && <><path d={`M${x(e)} ${y(meta)}H${x(sale)}`} stroke="var(--sube)" strokeWidth="1.6" /><text x={x(e) + 6} y={y(meta) - 7} className="tramo" style={{ fill: "var(--sube)" }}>Objetivo, {num(O.r, 1).replace(/\.0$/, "")} veces el riesgo{O.r > meta ? ", sin escala" : ""}</text></>}
            </g>
            {V.map((q, i) => { const sube = q[3] >= q[0], ya = y(Math.max(q[0], q[3])); return (
              <g key={i} opacity={i > sale ? 0.3 : 1}><g className="vela" data-t={seg(i)} data-d=".24" data-y={y(q[0]).toFixed(1)}>
                <path d={`M${x(i)} ${y(q[1])}V${y(q[2])}`} stroke="var(--mecha)" strokeWidth="1.4" /><rect x={x(i) - an / 2} y={ya} width={an} height={Math.max(2, Math.abs(y(q[0]) - y(q[3])))} fill={sube ? "var(--sube)" : "var(--baja)"} stroke="var(--mecha)" strokeWidth=".6" /></g></g>); })}
            <g className="sale-v" data-t={seg(e + 1)} data-d=".22"><Flecha x={x(e)} y={y(V[e][2]) + 9} c="var(--azul)" /><text x={x(e) - 13} y={y(V[e][2]) + 25} textAnchor="end" className="tramo" style={{ fill: "var(--azul2)" }}>Entra</text></g>
            <g className="sale-v" data-t={seg(sale + 1)} data-d=".22"><Flecha x={x(sale)} y={y(V[sale][1]) - 9} c="var(--siena)" abajo /><text x={x(sale) - 13} y={y(V[sale][1]) - 13} textAnchor="end" className="tramo" style={{ fill: "var(--siena)" }}>Sale</text></g>
            <text x={O.f === "zona" ? x(-0.35) : x(V.length - 1) + 4} y={yn} textAnchor={O.f === "zona" ? "start" : "end"} style={{ fill: "var(--ambar)" }}>{O.nivel}</text>
            <text x={x(e)} y={alto - 9} textAnchor="middle">{O.desde} a {O.hasta}</text><text x={w - m.r} y={alto - 9} textAnchor="end">{O.cierre}</text>
          </svg>
        )}
      </div>
      <dl className="pasos">
        <div className="p-e"><dt>Entra</dt><dd>{O.entra}</dd></div><div className="p-s"><dt>Stop</dt><dd>{O.stop}</dd></div><div className="p-f"><dt>Sale</dt><dd>{O.sale}</dd></div>
      </dl>
      <p className="sub">{ac ? `Acierta ${num(ac, 0)} de cada 100${veces ? `, y cuando acierta gana unas ${num(veces, 1)} veces lo que pierde` : ""}. ` : ""}Las velas son un ejemplo dibujado, no un día real.{O.otras > 0 && irReglas && <> <button className="enlace" onClick={irReglas}>{O.otras === 1 ? "Pide una condición más" : `Pide ${O.otras} condiciones más`}</button></>}</p>
    </div>
  );
}
const Flecha = ({ x, y, c, abajo }) => <path d={abajo ? `M${x} ${y - 17}V${y}M${x - 5} ${y - 5.5}L${x} ${y}L${x + 5} ${y - 5.5}` : `M${x} ${y + 17}V${y}M${x - 5} ${y + 5.5}L${x} ${y}L${x + 5} ${y + 5.5}`} stroke={c} strokeWidth="2.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />;
