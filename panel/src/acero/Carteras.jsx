import { useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { grupoDe } from "../lib/etapas";
import { duracion, horaLima, manejo, nombreBonito, num, partesNombre, usd } from "../lib/fmt";
import { Bloque, Cifra, Elegir, Palabra, Pares } from "../ui/piezas";
import { Curvas, Pantalla, altoPantalla, parecido } from "./Curvas";
import { Figura } from "./piezas";

const USOS = [["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"]];
const EXPLICA = {
  real: "La combinación que más ganó por el riesgo que corre de 2017 a 2023, sumando una a la vez y solo si se mueve distinto de las demás.",
  evaluacion: "Parte de la que mejor pasa una evaluación de 50K y suma otras solo si suben la probabilidad de pasar rápido en esa misma cuenta.",
  fondeada: "Parte de la que más cobra ya fondeada y suma otras solo si suben lo cobrado sin quemar más cuentas.",
};
const RANGOS = [["todo", "Todo"], ["3a", "3 años"], ["1a", "1 año"]];
const nom = (n) => partesNombre(n).titulo;

export default function Carteras({ base }) {
  const [d, mal] = useDatos("carteras.json"), [uso, setUso] = useState("real");
  const por = useMemo(() => Object.fromEntries(base.lista.map((x) => [x.n, x])), [base]);
  const C = d?.carteras, hay = USOS.filter(([v]) => C?.carteras?.some((k) => k.uso === v)), k = C?.carteras?.find((q) => q.uso === uso) || C?.carteras?.[0];
  return (
    <main className="lugar">
      <header><h1>¿Cuáles conviene juntar?</h1>{hay.length > 1 && <Elegir etiqueta="Para qué" valor={k.uso} onChange={setUso} opciones={hay} />}</header>
      {mal && <p className="nada">No se pudieron cargar las carteras. Recarga la página.</p>}
      {d && !k && <p className="nada">Las combinaciones se calculan en la próxima corrida completa.</p>}
      {k ? <Combinacion key={k.uso} k={k} C={C} d={d} por={por} /> : !d && !mal && <div className="espera vidrio" />}
      {d?.correlacion && <Parecidas c={d.correlacion} base={base} />}
    </main>
  );
}

const porCaida = (s) => s.fin / Math.max(1, -s.dd[s.pi]);
const diceJuntas = (c) => {
  const [a, b] = c.S; if (!b) return null;
  const p = porCaida(a), q = porCaida(b);
  return `Por cada $1 de su peor caída, juntas ganaron ${usd(p, { decimales: 2 })} y ${b.t} sola ${usd(q, { decimales: 2 })}. ${p > q ? "Juntarlas reparte el riesgo." : "En este periodo, sola rindió mejor por su riesgo."}`;
};

function Combinacion({ k, C, d, por }) {
  const ns = k.estrategias.filter((n) => d.curvas[n]), [mira, setMira] = useState(ns[0]);
  const series = useMemo(() => {
    const suma = d.fechas.map((_, i) => ns.reduce((t, n) => t + (d.curvas[n][i] || 0), 0));
    return [{ n: "juntas", t: "Juntas", v: suma }, ...ns.map((n) => ({ n, t: nom(n), v: d.curvas[n], tenue: n !== mira }))];
  }, [k, d, mira]); // eslint-disable-line
  const c = k.combinada || {}, sola = k.mejor_sola?.resultado || {}, ev = k.consistencia, etapa = ev?.etapa || 2;
  const falta = !ev ? null : ev.frenada_por?.length ? `En alerta: ${ev.frenada_por.map(nombreBonito).join(", ")}.` : ev.sin_papel?.length ? `${ev.sin_papel.length} de ${k.estrategias.length} todavía no operaron en papel.` : etapa >= 3 ? "Nada, se comporta como prometía." : `Llevan ${ev.ops} de ${ev.min_ops || 30} operaciones en papel entre todas.`;
  return (
    <>
      <Pantalla f={d.fechas} series={series} alto={altoPantalla()} clave={`cartera-${k.uso}`} titulo={`¿Qué ganas al juntar estas ${ns.length}?`} rangos={RANGOS} dice={diceJuntas} unidad=", con 1 micro de cada una" />
      <Bloque t="Las que van juntas" d="Toca una para compararla con el conjunto.">
        <ul className="juntas">{k.estrategias.map((n) => por[n] && (
          <li key={n}><button aria-pressed={n === mira} onClick={() => setMira(n)}><Figura x={por[n]} /><span><b>{nom(n)}</b><small>{grupoDe(por[n].g).corto}</small></span></button><a href={`#estrategias/${n}`}>Ver cómo opera</a></li>))}</ul>
        <p className="sub">{EXPLICA[k.uso]}{k.firma ? ` En ${k.firma.replace(/^(\S+) \1 /, "$1 ")}.` : ""} {C.nota === "solo con confirmadas" ? "Se arma solo con estrategias confirmadas." : `Mientras haya menos de 3 confirmadas, se arma con las ${C.candidatas} que están en papel.`} Calculada el {horaLima(C.calculado)}.</p>
      </Bloque>
      <Bloque t={k.uso === "real" ? "¿Cuánto capital pide y cuánto deja?" : k.uso === "evaluacion" ? "¿Cuántas evaluaciones pasa?" : "¿Cuánto cobra?"} d="Con datos de 2024 en adelante.">
        <div className="cifras">
          {k.uso === "real" && <>
            <Cifra v={usd(k.capital_para_1_micro)} t="de capital, para 1 micro de cada una" /><Cifra v={usd(k.ciego?.anual, { signo: true })} t="al año" /><Cifra v={usd(k.ciego?.dd)} t="su peor caída" />
          </>}
          {k.uso === "evaluacion" && <>
            <Cifra v={`${num(c.pasa_pct, 0)} de 100`} t="evaluaciones pasa" s={`la mejor sola, ${num(sola.pasa_pct, 0)}`} /><Cifra v={num(c.ses, 0)} t="sesiones para pasar" s={`la mejor sola, ${num(sola.ses, 0)}`} /><Cifra v={`${num(c.quema_pct, 0)} de 100`} t="cuentas quema" />
          </>}
          {k.uso === "fondeada" && <><Cifra v={usd(c.cobrado)} t="cobra por cuenta" s={`la mejor sola, ${usd(sola.cobrado)}`} /><Cifra v={`${num(c.quema_pct, 0)} de 100`} t="cuentas quema" /></>}
        </div>
        <Pares filas={[
          c.manejo && ["Cómo operarla", manejo(c.manejo)],
          falta && [`Qué falta para ${etapa >= 3 ? "subir el tamaño" : "ir con 1 micro"}`, falta, etapa < 4 && ev.sesiones_para_etapa3 ? `${duracion(ev.sesiones_para_etapa3)} a su ritmo, con ${num(ev.ops_por_sesion, 2)} operaciones por sesión` : null],
          k.uso === "real" && [<Palabra key="r" k="riesgo" />, num(k.ciego?.sharpe, 2), `de 2017 a 2023, ${num(k.entreno?.sharpe, 2)}; la mejor sola, ${num(Math.max(...(k.sola || []).map((q) => q.entreno?.sharpe || 0)), 2)}`],
          ev?.sesiones > 0 && [<Palabra key="p" k="parecida" />, `${num(100 * ev.p_consistencia, 0)} %`],
          [<Palabra key="j" k="juntas" />, `${num(k.correlacion_max, 2)} como mucho`],
        ]} />
      </Bloque>
    </>
  );
}

/* Dos que hacen casi lo mismo: se ven encima una de la otra */
function Parecidas({ c, base }) {
  const pares = useMemo(() => {
    const o = [];
    c.matriz.forEach((f, i) => f.forEach((v, j) => { if (j > i) o.push([v, c.nombres[i], c.nombres[j]]); }));
    return o.sort((a, b) => b[0] - a[0]);
  }, [c]);
  const altos = pares.filter((p) => p[0] > 0.6), ver = altos.length ? altos.slice(0, 8) : pares.slice(0, 5), [i, setI] = useState(0), p = ver[i];
  return (
    <section className="dobles">
      <div className="lado">
        <h2>¿Cuáles no conviene juntar?</h2>
        <p>Ganan y pierden casi los mismos días: juntas doblan el riesgo sin repartirlo.{altos.length > 8 ? ` Son las 8 más parecidas de ${altos.length} pares.` : ""} El número va de 0, nada que ver, a 1, iguales.</p>
        <ul>{ver.map(([v, a, b], j) => <li key={a + b}><button aria-pressed={j === i} onClick={() => setI(j)}><b>{num(v, 2)}</b><span>{nombreBonito(a)}<br />{nombreBonito(b)}</span></button></li>)}</ul>
      </div>
      <Curvas base={base} juntas={[p[1], p[2]]} alto={innerWidth < 640 ? 260 : 400} titulo="Casi la misma curva" dice={(q) => { const r = parecido(q); return r > 0.6 ? "Suben y caen a la vez. Elige una sola de las dos." : "En este periodo coinciden menos, pero en todo su historial se parecen mucho."; }} />
    </section>
  );
}
