import { useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { grupoDe } from "../lib/etapas";
import { duracion, fecha, horaLima, manejo, mercado, nombreBonito, num, partesNombre, usd } from "../lib/fmt";
import { Mini } from "../ui/Linea";
import { desdeAqui } from "../lib/motor";
import { Curva, Parecidas } from "../ui/Graficos";
import { Bloque, Cifra, Elegir, Palabra, Pares } from "../ui/piezas";
import { RANGOS, desdeDe } from "../ficha/Resultados";

const USOS = [["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"]];
const EXPLICA = {
  real: "La combinación que más ganancia por riesgo dio de 2017 a 2023, sumando una estrategia a la vez y solo si se mueve distinto de las demás.",
  evaluacion: "Parte de la que mejor pasa una evaluación de 50K y suma otras solo si suben la probabilidad de pasar rápido en esa misma cuenta.",
  fondeada: "Parte de la que más cobra en una cuenta fondeada y suma otras solo si suben lo cobrado sin quemar más cuentas.",
};
const suma = (v) => { let s = 0; return v.map((x) => (s += x)); };

export default function Carteras({ base, ir }) {
  const [d, mal] = useDatos("carteras.json");
  const [uso, setUso] = useState("real");
  const por = useMemo(() => Object.fromEntries(base.lista.map((x) => [x.n, x])), [base]);
  if (mal) return <p className="fallo">No se pudieron cargar las carteras. Recarga la página.</p>;
  if (!d) return <><h1>Carteras</h1><div className="espera" /></>;
  const C = d.carteras, hay = USOS.filter(([v]) => C?.carteras?.some((k) => k.uso === v)), k = C?.carteras?.find((q) => q.uso === uso) || C?.carteras?.[0];
  return (
    <>
      <h1>Cuáles combinar</h1>
      {k ? <>
        <div className="mandos"><Elegir etiqueta="Para qué" ancho valor={k.uso} onChange={setUso} opciones={hay} /></div>
        <Combinacion key={k.uso} k={k} C={C} d={d} por={por} ir={ir} />
      </> : <p className="nada">Las combinaciones se calculan en la próxima corrida completa.</p>}
      {d.cartera && <Todas d={d} />}
      {d.correlacion && <Parecidos c={d.correlacion} />}
    </>
  );
}

function Combinacion({ k, C, d, por, ir }) {
  const es = k.estrategias.map((n) => por[n]).filter(Boolean), ev = k.consistencia;
  const series = useMemo(() => {
    const ns = k.estrategias.filter((n) => d.curvas[n]);
    if (!ns.length) return null;
    const juntas = d.curvas[ns[0]].map((_, i) => ns.reduce((t, n) => t + (d.curvas[n][i] || 0), 0));
    return [{ t: "Juntas", v: juntas, color: "var(--vivo)", g: 2.6 }, ...ns.map((n, i) => ({ t: partesNombre(n).titulo, v: d.curvas[n], color: ["var(--baja)", "var(--azul2)", "var(--ambar)", "var(--ocre2)"][i % 4], g: 1.6, d: i > 3 ? "6 3" : undefined }))];
  }, [k, d]);
  const c = k.combinada || {}, sola = k.mejor_sola?.resultado || {}, etapa = ev?.etapa || 2;
  const falta = !ev ? null : ev.frenada_por?.length ? `En alerta: ${ev.frenada_por.map(nombreBonito).join(", ")}.` : ev.sin_papel?.length ? `${ev.sin_papel.length} de ${k.estrategias.length} todavía no operaron en papel.` : etapa >= 3 ? "Nada, se comporta como prometía." : `Llevan ${ev.ops} de ${ev.min_ops || 30} operaciones en papel entre todas.`;
  return (
    <Bloque>
      <p className="sub">{EXPLICA[k.uso]}{k.firma ? ` En ${k.firma.replace(/^(\S+) \1 /, "$1 ")}.` : ""}</p>
      <div className="juntas">{es.map((x) => (
        <button key={x.n} className={`g-${x.g}`} onClick={(z) => { desdeAqui(z.currentTarget); ir(`estrategias/${x.n}`); }}><Mini x={x} w={132} h={64} /><b>{partesNombre(x.n).titulo}</b><small>{mercado(x)} · {grupoDe(x.g).corto.toLowerCase()}</small></button>
      ))}</div>
      <div className="cifras">
        {k.uso === "real" && <>
          <Cifra v={usd(k.ciego?.anual, { signo: true })} t="al año desde 2024, con 1 micro de cada una" /><Cifra v={usd(k.ciego?.dd)} t="su peor caída desde 2024" />
          <Cifra v={usd(k.capital_para_1_micro)} t="capital para 1 micro de cada una" /><Cifra v={num(k.ciego?.sharpe, 2)} t={<Palabra k="riesgo">ganancia por riesgo desde 2024</Palabra>} s={`de 2017 a 2023: ${num(k.entreno?.sharpe, 2)}, y la mejor sola ${num(Math.max(...(k.sola || []).map((q) => q.entreno?.sharpe || 0)), 2)}`} />
        </>}
        {k.uso === "evaluacion" && <>
          <Cifra v={`${num(c.pasa_pct, 0)} de 100`} t="evaluaciones pasa" s={`la mejor sola: ${num(sola.pasa_pct, 0)}`} /><Cifra v={num(c.ses, 0)} t="sesiones para pasar" s={`la mejor sola: ${num(sola.ses, 0)}`} /><Cifra v={`${num(c.quema_pct, 0)} de 100`} t="cuentas quema" />
        </>}
        {k.uso === "fondeada" && <><Cifra v={usd(c.cobrado)} t="cobra por cuenta" s={`la mejor sola: ${usd(sola.cobrado)}`} /><Cifra v={`${num(c.quema_pct, 0)} de 100`} t="cuentas quema" /></>}
      </div>
      <Pares filas={[
        c.manejo && ["Cómo operarla", manejo(c.manejo)],
        falta && [`Para llegar ${etapa >= 3 ? "a subir el tamaño" : "a 1 micro"}`, falta, etapa < 4 && ev.sesiones_para_etapa3 ? `${duracion(ev.sesiones_para_etapa3)} a su ritmo, con ${num(ev.ops_por_sesion, 2)} operaciones por sesión` : null],
        ev?.sesiones > 0 && [<Palabra key="p" k="parecida" />, `${num(100 * ev.p_consistencia, 0)} %`],
        [<Palabra key="j" k="juntas" />, `${num(k.correlacion_max, 2)} como mucho`],
      ]} />
      {series && <><h3>Juntas y por separado</h3><Curva fechas={d.fechas} series={series} periodos={d.periodos} alto={270} caida={false} />
        <p className="leyenda">{series.map((s) => <span key={s.t}><svg width="26" height="8" aria-hidden="true"><path d="M0 4H26" stroke={s.color} strokeWidth={s.g + 0.6} strokeDasharray={s.d} /></svg>{s.t}</span>)}</p></>}
      <p className="sub">{C.nota === "solo con confirmadas" ? "Se arma solo con estrategias confirmadas." : `Mientras haya menos de 3 confirmadas, se arma con las ${C.candidatas} que están en papel.`} Calculada el {horaLima(C.calculado)}.</p>
    </Bloque>
  );
}

function Todas({ d }) {
  const [rango, setRango] = useState("papel"), c = d.cartera;
  const dias = useMemo(() => c.papel.map((p) => p[0]), [c]), enPapel = rango === "papel";
  const papel = suma(c.papel.map((p) => p[1])), alta = c.papel[0]?.[0];
  const series = useMemo(() => [{ t: "Todas", v: enPapel ? suma(c.papel.map((p) => p[1])) : c.equity, color: "var(--vivo)", g: 2.4 }], [c, enPapel]);
  let mx = 0; const caida = Math.min(0, ...papel.map((v) => { mx = Math.max(mx, v); return v - mx; }));
  return (
    <Bloque t={`Las ${c.nombres.length} juntas`} d="1 micro de cada una, todas a la vez. Sirve para ver cómo va el minero en conjunto, no como plan: nadie las opera todas.">
      <div className="cifras"><Cifra v={usd(papel.at(-1), { signo: true })} t={`en papel desde el ${fecha(alta)}`} /><Cifra v={usd(caida)} t="su peor caída en papel" /></div>
      <Elegir etiqueta="Periodo" valor={rango} onChange={setRango} opciones={[["papel", "En papel"], ...RANGOS.filter(([v]) => v !== "papel").map(([v, t]) => [v, v === "todo" ? "Simulado" : t])]} />
      <Curva key={String(enPapel)} fechas={enPapel ? dias : d.fechas} series={series} periodos={enPapel ? null : d.periodos} papelDesde={enPapel ? null : alta} desde={enPapel ? 0 : desdeDe(rango, d.fechas, alta)} alto={260} />
      <p className="sub">En el simulador, desde 2017 suman {usd(c.stats.neto)} con una peor caída de {usd(c.stats.dd)}; ganan {num(c.stats.pf, 2)} por cada $1 que pierden y su ganancia por riesgo es {num(c.stats.sharpe, 2)}. Está inflado, porque se eligieron mirando esos mismos años.</p>
    </Bloque>
  );
}

function Parecidos({ c }) {
  const pares = useMemo(() => {
    const o = [];
    c.matriz.forEach((f, i) => f.forEach((v, j) => { if (j > i) o.push([v, c.nombres[i], c.nombres[j]]); }));
    return o.sort((a, b) => b[0] - a[0]);
  }, [c]);
  const altos = pares.filter((p) => p[0] > 0.6), ver = altos.length ? altos.slice(0, 10) : pares.slice(0, 5);
  return (
    <Bloque t="No las pongas en la misma cuenta" d={`Estas ganan y pierden casi los mismos días: juntas doblan el riesgo sin repartirlo.${altos.length > 10 ? ` Son las 10 más parecidas de ${altos.length} pares por encima de 0.60.` : ""}`}>
      <ul className="pares-l">{ver.map(([v, a, b]) => <li key={a + b}><b>{num(v, 2)}</b><span>{nombreBonito(a)}<br />{nombreBonito(b)}</span></li>)}</ul>
      <details><summary>Ver el mapa de todas</summary><Parecidas nombres={c.nombres} matriz={c.matriz} corto={nombreBonito} /></details>
    </Bloque>
  );
}
