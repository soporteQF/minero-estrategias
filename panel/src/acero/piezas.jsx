import { useMemo } from "react";
import { pedir, useDatos } from "../lib/datos";
import { duracion, partesNombre, usd } from "../lib/fmt";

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
