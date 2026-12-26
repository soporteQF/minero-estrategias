import { usd } from "../lib/fmt";

// trama de los años que perdieron: la pérdida se distingue sin depender del color
export const Trama = () => (
  <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
    <pattern id="perdida" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--papel)" /><path d="M0 0V5" stroke="var(--siena)" strokeWidth="2.6" /></pattern>
  </svg>
);

/* Lo ganado cada año, con su cifra */
export function PorAnio({ x, anios }) {
  const filas = x.y ? x.y.map((v, i) => [anios[i], v, 1]) : (x.y3 || []).map((v, i) => [["2017 a 2021", "2022 y 2023", "2024 en adelante"][i], v, [2.6, 1.4, 1.9][i]]);
  const max = Math.max(...filas.map((f) => Math.abs(f[1] || 0)), 1);
  return (
    <figure className={`grande ${x.y ? "" : "tramos"}`}>
      <figcaption>{x.y ? "Lo que habría ganado cada año con 1 micro" : "Lo que habría ganado al año con 1 micro, por tramo"}</figcaption>
      {filas.map(([a, v, k], i) => (
        <div key={a} style={{ "--k": k }}>
          <span>{a}</span>
          <i><b className={v < 0 ? "pierde" : ""} style={{ width: `${Math.max(1, (100 * Math.abs(v || 0)) / max)}%`, background: v < 0 ? undefined : "var(--sube)", animationDelay: `${i * 25}ms` }} /></i>
          <em>{usd(v, { signo: true })}</em>
        </div>
      ))}
    </figure>
  );
}

