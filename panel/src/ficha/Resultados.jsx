import { useMemo, useState } from "react";
import { Curva, Horas, Meses, Puntos, UnAnio } from "../ui/Graficos";
import { Bloque, Elegir, Palabra, Tabla } from "../ui/piezas";
import { colorDe } from "../lib/etapas";
import { fecha, num, pct, usd } from "../lib/fmt";

const TRAMOS = [["IS", "2017 a 2021", "con estos años se diseñó"], ["OOS", "2022 y 2023", "con estos se comprobó"], ["CIEGO", "2024 en adelante", "nunca usados para elegir"]];
export const RANGOS = [["todo", "Todo"], ["3a", "3 años"], ["1a", "1 año"], ["papel", "Papel"]];
export function desdeDe(rango, fechas, alta) {
  if (rango === "todo") return 0;
  if (rango === "papel") return Math.max(0, fechas.findIndex((t) => t >= alta) - 20);
  return Math.max(0, fechas.findIndex((t) => t >= fechas.at(-1) - (rango === "3a" ? 3 : 1) * 10000));
}

export default function Resultados({ x, s, b, fechas, periodos }) {
  const [rango, setRango] = useState("todo");
  const V = s ? s.validacion || {} : b.resumen;
  const series = useMemo(() => s && [{ t: s.titulo, v: s.equity, color: colorDe(x.s), g: 2.4 }], [s, x.s]);
  const filas = TRAMOS.filter(([k]) => V[k]).map(([k, t, d]) => ({ k, t, d, ...V[k] }));
  if (s) filas.push({ k: "PAPEL", t: "Papel", d: `desde el ${fecha(s.alta, false)}`, ...s.papel_stats, ops: s.papel.reduce((a, p) => a + p.ops, 0) });
  return (
    <>
      {s && (
        <Bloque t="Dinero acumulado" d="Con 1 micro y costos. Debajo, cuánto llegó a estar por debajo de su mejor momento.">
          <Elegir etiqueta="Periodo" valor={rango} onChange={setRango} opciones={RANGOS} />
          <Curva fechas={fechas} series={series} periodos={rango === "papel" ? null : periodos} papelDesde={s.alta} desde={desdeDe(rango, fechas, s.alta)} alto={300} />
        </Bloque>
      )}
      <Bloque t="Por tramos" d="La misma estrategia medida en años distintos. Si solo ganara en los años con que se diseñó, no serviría.">
        <Tabla clave={(f) => f.k} filas={filas} cols={[
          ["t", "Tramo", (f) => <>{f.t}<small>{f.d}</small></>],
          ["neto", "Ganado", (f) => usd(f.neto, { signo: true })],
          ["neto_anual", "Al año", (f) => (f.neto_anual != null ? usd(f.neto_anual) : "—")],
          ["pf", <Palabra key="g" k="gana1">Por cada $1</Palabra>, (f) => num(f.pf, 2), "Por cada $1"],
          ["dd", "Peor caída", (f) => usd(f.dd)],
          ["sharpe", <Palabra key="r" k="riesgo">Por riesgo</Palabra>, (f) => num(f.sharpe, 2), "Por riesgo"],
          s && ["acierto", "Acierta", (f) => (f.acierto != null ? pct(f.acierto, 0) : "—")],
          ["ops", "Operaciones", (f) => num(f.ops)],
        ].filter(Boolean)} />
      </Bloque>
      {s && (
        <>
          <Bloque t="Mes a mes"><Meses meses={s.meses} /></Bloque>
          <div className="par">
            <Bloque t="Un año cualquiera" d={`${num(2000)} años armados al azar con sus propios días. Pierde en ${pct(s.mc_anual.prob_perdida, 1)} de ellos.`}><UnAnio mc={s.mc_anual} /></Bloque>
            <Bloque t="A qué hora entra" d="Resultado total por hora de Nueva York."><Horas datos={s.por_hora} /></Bloque>
          </div>
          <Bloque t="Cuánto aguanta cada operación" d="Cada punto es una operación: a la izquierda lo peor que estuvo, arriba lo mejor. Negro si ganó, rojo si perdió."><Puntos p={s.dispersion} /></Bloque>
        </>
      )}
    </>
  );
}
