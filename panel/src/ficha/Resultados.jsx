import { Horas, Meses, Aguante, UnAnio } from "../acero/Dibujos";
import { Bloque, Palabra, Tabla } from "../ui/piezas";
import { fecha, num, pct, usd } from "../lib/fmt";

const TRAMOS = [["IS", "2017 a 2021", "con estos años se diseñó"], ["OOS", "2022 y 2023", "con estos se comprobó"], ["CIEGO", "2024 en adelante", "nunca usados para elegir"]];
export default function Resultados({ s, b }) {
  const V = s ? s.validacion || {} : b.resumen;
  const filas = TRAMOS.filter(([k]) => V[k]).map(([k, t, d]) => ({ k, t, d, ...V[k] }));
  if (s) filas.push({ k: "PAPEL", t: "Papel", d: `desde el ${fecha(s.alta, false)}`, ...s.papel_stats, ops: s.papel.reduce((a, p) => a + p.ops, 0) });
  return (
    <>
      <Bloque t="¿Gana también en años que no vio?" d="La misma, medida en años distintos. Si solo ganara en los años con que se diseñó, no serviría.">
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
          <Bloque t="¿Qué meses ganó y cuáles perdió?" d="Con 1 micro. Verde hacia arriba, rojo hacia abajo."><Meses meses={s.meses} /></Bloque>
            <Bloque t="¿Cómo puede salir un año?" d={`${num(2000)} años armados al azar con sus propios días. Pierde en ${pct(s.mc_anual.prob_perdida, 1)} de ellos.`}><UnAnio mc={s.mc_anual} /></Bloque>
            <Bloque t="¿A qué hora le va mejor?" d="Lo ganado en total según la hora de entrada, en Nueva York."><Horas datos={s.por_hora} /></Bloque>
          <Bloque t="¿Se recupera cuando va perdiendo?" d={`Hecho con sus últimas ${num(s.dispersion.length)} operaciones: mientras más en contra llegó a ir, menos se recuperan. Desliza para ver cada punto.`}><Aguante p={s.dispersion} /></Bloque>
        </>
      )}
    </>
  );
}
