import { useState } from "react";
import { useAncho } from "../lib/datos";
import { num, usd, velas } from "../lib/fmt";
import { Elegir } from "./piezas";
import { esc } from "./Linea";

const PUNTO = { NQ: 2, ES: 5, YM: 0.5 };
// velas inventadas para explicar la regla, en puntos desde la apertura: [abre, máximo, mínimo, cierra]
const DIBUJO = {
  bien: [[0, 34, -16, 22], [22, 58, 6, 46], [46, 72, 28, 60], [60, 118, 52, 108], [108, 142, 90, 131], [131, 146, 104, 120], [120, 172, 114, 160], [160, 196, 148, 186], [186, 204, 166, 176], [176, 226, 170, 214], [214, 252, 204, 240], [240, 256, 220, 232], [232, 276, 226, 266]],
  mal: [[0, 28, -20, 14], [14, 54, 4, 42], [42, 70, 26, 58], [58, 116, 50, 108], [108, 128, 74, 84], [84, 92, 18, 30], [30, 48, -8, 4], [4, 30, -22, 16], [16, 26, -34, -20], [-20, 4, -46, -30], [-30, -6, -52, -14], [-14, 6, -40, -26], [-26, -8, -56, -44]],
};
const zona = (t) => 38 + 17 * Math.sqrt(t);

/* Cómo opera, dibujado con sus reglas: zona normal del día, entrada, stop y salida */
export function hayDiagrama(s) { return !!s?.spec?.entrada_larga?.gt?.some?.((q) => q?.i === "noise_up") && !!s.spec.stop?.pts && s.tf === "M30"; }
export function Diagrama({ s }) {
  const [ref, w] = useAncho();
  const [k, setK] = useState("bien");
  const V = DIBUJO[k], alto = 300, m = { l: 0, r: 10, t: 14, b: 24 }, stop = s.spec.stop.pts, usdPt = PUNTO[s.simbolo] || 1;
  const x = esc(-0.6, V.length - 0.4, m.l, w - m.r), y = esc(-70, 290, alto - m.b, m.t), an = Math.max(5, (x(1) - x(0)) * 0.56);
  const e = 3, pe = V[e][3], sale = k === "bien" ? V.length - 1 : 5, ps = k === "bien" ? V[sale][3] : pe - stop;
  let ac = 0;
  const vw = V.map((q, i) => (ac += (q[1] + q[2] + q[3]) / 3) / (i + 1));
  const li = (f) => V.map((_, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(f(i)).toFixed(1)}`).join("");
  const ac1 = s.rachas?.acierto, veces = ac1 && s.stats ? (s.stats.pf * (100 - ac1)) / ac1 : null;
  const Num = ({ n, cx, cy, c }) => <g><circle cx={cx} cy={cy} r="11" fill={c} /><text x={cx} y={cy + 4.5} textAnchor="middle" className="num">{n}</text></g>;
  return (
    <div className="diagrama">
      <div className="mandos-l"><Elegir etiqueta="Ejemplo" valor={k} onChange={setK} opciones={[["bien", "Cuando sale bien"], ["mal", "Cuando sale mal"]]} /></div>
      <div ref={ref} className="graf quieto" style={{ height: alto }}>
        {w > 0 && (
          <svg width={w} height={alto} role="img" aria-label={`Ejemplo de una compra que sale ${k}: entra al cerrar fuera de la zona normal, con el stop a ${stop} puntos`}>
            <path d={`${li((i) => zona(i + 1))}${V.map((_, i) => V.length - 1 - i).map((i) => `L${x(i).toFixed(1)} ${y(-zona(i + 1)).toFixed(1)}`).join("")}z`} fill="var(--roca)" />
            <path d={li((i) => zona(i + 1))} className="borde" />
            <text x={x(-0.4)} y={y(-46)}>Zona normal del día</text>
            <path d={li((i) => vw[i])} fill="none" stroke="var(--pizarra)" strokeWidth="1.6" />
            <text x={x(12.2)} y={y(vw[12]) + (k === "bien" ? 17 : -8)} textAnchor="end" style={{ fill: "var(--pizarra)" }}>VWAP</text>
            <rect x={x(e)} y={y(Math.max(pe, ps))} width={x(sale) - x(e)} height={Math.abs(y(pe) - y(ps))} fill={k === "bien" ? "var(--sube)" : "var(--siena)"} opacity=".13" />
            <path d={`M${x(e)} ${y(pe)}H${x(sale)}`} stroke="var(--tinta)" strokeWidth="1.5" strokeDasharray="4 4" />
            <path d={`M${x(e)} ${y(pe - stop)}H${x(sale)}`} stroke="var(--siena)" strokeWidth="1.8" />
            {V.map((q, i) => { const sube = q[3] >= q[0], c = sube ? "var(--sube)" : "var(--siena)", fuera = i > sale; return <g key={i} opacity={fuera ? 0.28 : 1}><path d={`M${x(i)} ${y(q[1])}V${y(q[2])}`} stroke={c} strokeWidth="1.5" /><rect x={x(i) - an / 2} y={y(Math.max(q[0], q[3]))} width={an} height={Math.max(2, Math.abs(y(q[0]) - y(q[3])))} fill={c} rx="1" /></g>; })}
            <Num n="1" cx={x(e)} cy={y(V[e][1]) - 18} c="var(--tinta)" />
            <Num n="2" cx={x(e) - 18} cy={y(pe - stop)} c="var(--siena)" />
            {k === "bien" ? <Num n="3" cx={x(sale) - 24} cy={y(V[sale][1]) + 4} c="var(--sube)" /> : null}
            {[[1, "10:00"], [5, "12:00"], [9, "14:00"]].map(([i, t]) => <text key={t} x={x(i) + an / 2} y={alto - 5} textAnchor="middle">{t}</text>)}
          </svg>
        )}
      </div>
      <ol className="pasos">
        <li><b>Entra</b><span>cuando una vela de {velas(s.tf)} cierra fuera de la zona normal: lo que el precio suele moverse a esa hora. Hacia abajo es igual, en venta.</span></li>
        <li className="s"><b>Stop</b><span>a {num(stop)} puntos. Si lo toca, pierdes unos {usd(stop * usdPt)} con 1 micro.</span></li>
        <li className="g"><b>Sale</b><span>si una vela vuelve a cerrar dentro de la zona o del VWAP, el precio medio del día. Si no, a las {s.spec.sesion.cierre}.</span></li>
      </ol>
      {veces && <p className="sub">Acierta {num(ac1, 0)} de cada 100, y cuando acierta gana unas {num(veces, 1)} veces lo que pierde. Las velas son un ejemplo dibujado, no un día real.</p>}
    </div>
  );
}
