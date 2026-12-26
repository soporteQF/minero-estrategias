import { useMemo, useState } from "react";
import { useAncho } from "../lib/datos";
import { useVisto } from "../lib/motor";
import { fecha, num, usd } from "../lib/fmt";
import { Elegir } from "./piezas";
import { cortes, cortoUsd, esc } from "../lib/ejes";

const MAX = 120;
// Un intento con los cierres de cada día: sube el límite cuando sube la cuenta, como en las reglas de la firma
function intento(dia, i0, micros, r) {
  const v = [0], lim = [-r.dd];
  let pico = 0, mejor = 0;
  const tope = () => { const q = (r.sigue ? pico : 0) - r.dd; return r.lock != null ? Math.min(q, r.lock) : q; };
  for (let i = i0; i < dia.length && v.length <= MAX; i++) {
    let g = dia[i] * micros;
    if (r.dia && g < -r.dia) { if (r.dia_quema) { v.push(v.at(-1) - r.dia); lim.push(tope()); return { v, lim, fin: "quema" }; } g = -r.dia; }
    const b = v.at(-1) + g, l = tope();
    v.push(b); mejor = Math.max(mejor, g);
    if (b <= l) { lim.push(l); return { v, lim, fin: "quema" }; }
    pico = Math.max(pico, b); lim.push(tope());
    if (b >= r.obj && v.length - 1 >= (r.min || 0) && (!r.cons || mejor <= r.cons * b)) return { v, lim, fin: "pasa" };
  }
  return { v, lim, fin: v.length > MAX ? "tiempo" : "sigue" };
}
const FIN = { pasa: ["Pasó", "var(--sube)"], quema: ["Se quemó", "var(--siena)"], tiempo: ["No llegó", "var(--gris)"], sigue: ["En curso", "var(--gris)"] };

/* Qué habría pasado empezando una evaluación cada mes desde 2024 */
export function Evaluacion({ s, fechas, reglas, alto = 330 }) {
  const [ref, w] = useAncho(), [caja, visto] = useVisto();
  const lista = useMemo(() => (s.prop?.cuentas || []).filter((c) => reglas[c.regla] && c.mercado === "futuros").sort((a, b) => (b.ciego?.pasa_pct || 0) - (a.ciego?.pasa_pct || 0)), [s, reglas]);
  const [id, setId] = useState(lista[0]?.regla), [mic, setMic] = useState(1), [sel, setSel] = useState(null);
  const c = lista.find((q) => q.regla === id), r = reglas[id];
  const xs = useMemo(() => {
    if (!r) return [];
    const dia = s.equity.map((v, i) => v - (i ? s.equity[i - 1] : 0)), o = [];
    fechas.forEach((f, i) => { if (f >= 20240101 && i && Math.floor(f / 100) !== Math.floor(fechas[i - 1] / 100)) o.push({ f, ...intento(dia, i, mic, r) }); });
    return o;
  }, [s, fechas, r, mic]);
  if (!c || !xs.length) return null;
  const n = (k) => xs.filter((q) => q.fin === k).length, cerr = xs.length - n("sigue"), m = { l: 14, r: 58, t: 34, b: 46 };
  let k = sel ?? xs.findLastIndex((q) => q.fin !== "sigue");
  k = Math.max(0, Math.min(xs.length - 1, k));
  const q = xs[k], lo = Math.min(-r.dd, ...xs.flatMap((z) => z.v)) * 1.04, x = esc(0, MAX, m.l, w - m.r), y = esc(lo, r.obj * 1.12, alto - m.b, m.t);
  const li = (v) => v.map((z, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(Math.min(z, r.obj * 1.12)).toFixed(1)}`).join("");
  const P = q.v.length - 1;
  const toca = (e) => { const b = e.currentTarget.getBoundingClientRect(); setSel(Math.max(0, Math.min(xs.length - 1, Math.floor(((e.clientX - b.left) / b.width) * xs.length)))); };
  return (
    <div className="evalua" ref={caja}>
      <p className="dice"><b className="sube-t">{n("pasa")} pasaron</b>, <b className="pierde-t">{n("quema")} se {n("quema") === 1 ? "quemó" : "quemaron"}</b> y {n("tiempo")} no {n("tiempo") === 1 ? "llegó" : "llegaron"} en {MAX} sesiones, de {cerr} intentos ya cerrados.</p>
      <div className="mandos-l">
        <select aria-label="Firma" value={id} onChange={(e) => { setId(e.target.value); setSel(null); }}>{lista.map((z) => <option key={z.regla} value={z.regla}>{z.firma} · {z.programa}</option>)}</select>
        <Elegir etiqueta="Tamaño" valor={mic} onChange={(v) => { setMic(v); setSel(null); }} opciones={[[1, "1 micro"], [2, "2"], [3, "3"]]} />
      </div>
      <div ref={ref} className="graf quieto pozo" style={{ height: alto }}>
        {w > 0 && visto && (
          <svg width={w} height={alto} role="img" aria-label={`Intento que empezó el ${fecha(q.f)}: ${FIN[q.fin][0]} en ${P} sesiones`}>
            {cortes(lo, r.obj, 5).filter((v) => v !== r.obj).map((v) => <g key={v}><path d={`M0 ${y(v)}H${w - m.r}`} className={v === 0 ? "cero" : "eje"} /><text x={w - m.r + 8} y={y(v) + 4}>{cortoUsd(v)}</text></g>)}
            <path d={`M0 ${y(r.obj)}H${w - m.r}`} stroke="var(--sube)" strokeWidth="2" /><text x={w - m.r} y={y(r.obj) - 9} textAnchor="end" className="tramo" style={{ fill: "var(--sube)" }}>Meta {usd(r.obj, { signo: true })}</text>
            {xs.map((z, i) => i !== k && <path key={z.f} d={li(z.v)} fill="none" stroke={FIN[z.fin][1]} strokeWidth="1.2" opacity={w < 500 ? 0.14 : 0.17} />)}
            <g key={`${id}${mic}${k}`} className="traza"><path d={li(q.lim)} fill="none" stroke="var(--siena)" strokeWidth="2" strokeDasharray="5 4" /><text x={m.l} y={y(-r.dd) + 17} className="tramo" style={{ fill: "var(--siena)" }}>Límite de pérdida</text>
            <path pathLength="1" className="tz" d={li(q.v)} fill="none" stroke="var(--tinta)" strokeWidth="2.6" strokeLinejoin="round" />
            <circle cx={x(P)} cy={y(Math.min(q.v[P], r.obj * 1.12))} r="6" fill={FIN[q.fin][1]} stroke="var(--papel)" strokeWidth="2" className="tz-f" /></g>
            {[0, 20, 40, 60, 80, 100, 120].filter((t) => w > 500 || t % 40 === 0).map((t) => <text key={t} x={x(t)} y={alto - 5} textAnchor={t ? (t === 120 ? "end" : "middle") : "start"}>{t ? `${t}` : "Día 0"}</text>)}
          </svg>
        )}
      </div>
      <div className="tira-m" aria-hidden="true" onPointerDown={toca} onPointerMove={(e) => e.buttons && toca(e)}>
        {xs.map((z, i) => <i key={z.f} className={`f-${z.fin} ${i === k ? "on" : ""}`}>{Math.floor(z.f / 100) % 100 === 1 && <small>{Math.floor(z.f / 10000)}</small>}</i>)}
      </div>
      <div className="paso-a">
        <button className="boton sec" aria-label="Intento anterior" disabled={k === 0} onClick={() => setSel(k - 1)}>←</button>
        <p aria-live="polite"><b>{FIN[q.fin][0]}{q.fin === "pasa" || q.fin === "quema" ? ` en ${P} sesiones` : ""}</b><small>Empezando el {fecha(q.f)}: {usd(q.v[P], { signo: true })}</small></p>
        <button className="boton sec" aria-label="Intento siguiente" disabled={k === xs.length - 1} onClick={() => setSel(k + 1)}>→</button>
      </div>
      <p className="sub">Cada barra es un mes en el que habrías empezado: verde pasó, roja se quemó, gris no llegó. Tócala para ver su camino, hecho con el cierre de cada día.{c.ciego && <> Con {c.eval.micros} {c.eval.micros === 1 ? "micro" : "micros"}{c.eval.meta_dia ? ` y parando al ganar ${usd(c.eval.meta_dia)} en el día` : ""}, el minero calcula que pasa {num(c.ciego.pasa_pct, 0)} de cada 100, en unas {num(c.ciego.ses_pasar_med, 0)} sesiones.</>}</p>
    </div>
  );
}
