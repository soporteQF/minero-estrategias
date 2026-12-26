import { memo } from "react";
import { SELLOS } from "../lib/etapas";

const F = { ex: "M4 4h36v20c0 9-9 14-18 17C13 38 4 33 4 24z", an: "M12 6h20l9 16-9 16H12L3 22z", pa: "M22 3l19 19-19 19L3 22z", de: "M22 3a19 19 0 100 38 19 19 0 000-38z" };
// cada sello tiene su color, el mismo en todo el panel
const CO = { ex: "var(--oro)", an: "var(--rosa)", pa: "var(--naranja)", de: "var(--azulon)" };
const TX = { ex: "16", an: "14·16", pa: "30", de: "D" };
const dice = (v, s) => (v === 1 ? `${s.t}: conseguido` : v === 0.5 ? `${s.t}: en duda` : v === -1 ? `${s.t}: no pasó` : v === null ? `${s.t}: sin datos` : `${s.t}: falta`);

/* Lleno: ganado. Contorno: falta. Con ? quedó en duda, tachado no pasó. */
export const Sello = memo(function Sello({ i, v, tam = 30 }) {
  const s = SELLOS[i], si = v === 1;
  return (
    <svg className={`sello ${si ? "si" : ""}`} width={tam} height={tam} viewBox="0 0 44 44" role="img" aria-label={dice(v, s)} style={{ animationDelay: `${i * 55}ms` }}>
      <title>{dice(v, s)}</title>
      <path d={F[s.k]} fill={si ? CO[s.k] : "none"} stroke={CO[s.k]} strokeWidth={si ? 0 : 1.8} strokeDasharray={si ? undefined : "3.5 3"} />
      <text x="22" y={s.k === "ex" ? 27 : 28} textAnchor="middle" fontSize={v === 0.5 ? 20 : s.k === "an" ? 12 : 16} fontWeight="700" fill={si ? "#141414" : CO[s.k]}>{v === 0.5 ? "?" : TX[s.k]}</text>
      {v === -1 && <path d="M8 36L36 8" stroke="var(--siena)" strokeWidth="4" />}
    </svg>
  );
});

export const Sellos = ({ se, tam }) => <span className="sellos">{se.map((v, i) => <Sello key={i} i={i} v={v} tam={tam} />)}</span>;

export function SellosExplicados({ se }) {
  return (
    <ul className="sellos-x">
      {SELLOS.map((s, i) => (
        <li key={s.k}><Sello i={i} v={se[i]} tam={46} /><div><b>{s.t}</b><span>{se[i] === 1 ? s.d : se[i] === 0.5 ? s.duda : se[i] === -1 ? s.no || s.falta : se[i] === null ? s.sin : s.falta}</span></div></li>
      ))}
    </ul>
  );
}
