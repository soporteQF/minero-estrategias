import { memo } from "react";
import { colorDe } from "../lib/etapas";
import { usd } from "../lib/fmt";

// trama de los años que perdieron: la pérdida se distingue sin depender del color
export const Trama = () => (
  <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
    <pattern id="perdida" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--papel)" /><path d="M0 0V5" stroke="var(--siena)" strokeWidth="2.6" /></pattern>
  </svg>
);

const largo = (v, max, w) => Math.max(1.5, Math.sqrt(Math.min(1, Math.abs(v) / max)) * w);

/* Un testigo: cada capa es un año y su largo es lo que ganó o perdió */
export const Testigo = memo(function Testigo({ x, max, w = 44, h = 17, hueco = 1 }) {
  // las guardadas solo tienen tres tramos; cada uno ocupa los años que cubre
  const capas = x.y ? x.y.map((v, i) => [v, i * h, h]) : (x.y3 || []).map((v, i) => [v, [0, 5, 7][i] * h, [5, 2, 3][i] * h]);
  let bien = "";
  const mal = [];
  capas.forEach(([v, y, a]) => {
    if (v === null) return;
    const l = largo(v, max, w).toFixed(1);
    if (v >= 0) bien += `M0 ${y}h${l}v${a - hueco}h-${l}z`;
    else mal.push([l, y, a]);
  });
  return (
    <svg className="testigo" width={w} height={h * 10} viewBox={`0 0 ${w} ${h * 10}`} preserveAspectRatio="none" aria-hidden="true">
      <path d={bien} fill={colorDe(x.s)} />
      {mal.map(([l, y, a]) => <rect key={y} x="0" y={y} width={l} height={a - hueco} fill={h > 6 ? "url(#perdida)" : "var(--siena)"} />)}
    </svg>
  );
});

/* El mismo testigo, grande y con sus cifras */
export function TestigoGrande({ x, anios }) {
  const filas = x.y ? x.y.map((v, i) => [anios[i], v, 1]) : (x.y3 || []).map((v, i) => [["2017 a 2021", "2022 y 2023", "2024 en adelante"][i], v, [2.6, 1.4, 1.9][i]]);
  const max = Math.max(...filas.map((f) => Math.abs(f[1] || 0)), 1);
  return (
    <figure className={`grande ${x.y ? "" : "tramos"}`}>
      <figcaption>{x.y ? "Lo que habría ganado cada año con 1 micro" : "Lo que habría ganado al año con 1 micro, por tramo"}</figcaption>
      {filas.map(([a, v, k], i) => (
        <div key={a} style={{ "--k": k }}>
          <span>{a}</span>
          <i><b className={v < 0 ? "pierde" : ""} style={{ width: `${Math.max(1, (100 * Math.abs(v || 0)) / max)}%`, background: v < 0 ? undefined : colorDe(x.s), animationDelay: `${i * 25}ms` }} /></i>
          <em>{usd(v, { signo: true })}</em>
        </div>
      ))}
    </figure>
  );
}

export const topeDe = (lista) => Math.max(...lista.flatMap((e) => (e.y || e.y3 || []).map((v) => Math.abs(v || 0))), 1);
