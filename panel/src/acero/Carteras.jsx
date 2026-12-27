import { useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { duracion, horaLima, manejo, nombreBonito, num, usd } from "../lib/fmt";
import { QUE, donde, titulo, useSeguidas } from "../lib/seguidas";
import { Bloque, Palabra, Pares } from "../ui/piezas";
import { Curvas, parecido } from "./Curvas";
import { COLOR, Linea, Varias, movil } from "./Lineas";
import { Sello } from "./Sellos";
import { periodo } from "./periodo";

const USOS = [["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"]];
const EXPLICA = {
  real: "La combinación que más ganó por el riesgo que corre de 2017 a 2023, sumando una a la vez y solo si se mueve distinto de las demás.",
  evaluacion: "Parte de la que mejor pasa una evaluación de 50K y suma otras solo si suben la probabilidad de pasar rápido en esa misma cuenta.",
  fondeada: "Parte de la que más cobra ya fondeada y suma otras solo si suben lo cobrado sin quemar más cuentas.",
};
const mas = (v) => usd(v, { signo: true });
const firma = (k) => (k.firma || "").replace(/^(\S+) \1 /, "$1 ");

export default function Carteras({ base, uso, pon }) {
  const [d, mal] = useDatos("carteras.json"), [L, M, mal2] = useSeguidas(base);
  const X = useMemo(() => Object.fromEntries((L || []).map((x) => [x.n, x])), [L]);
  const C = d?.carteras, hay = USOS.filter(([v]) => C?.carteras?.some((k) => k.uso === v)), k = C?.carteras?.find((q) => q.uso === uso) || C?.carteras?.[0];
  return (
    <>
      <div className="cab"><div><h1>Carteras</h1><p>Qué estrategias conviene operar a la vez para que las caídas no se junten.</p></div>
        {hay.length > 1 && <div className="sg" role="group" aria-label="Para qué">{hay.map(([v, t]) => <button key={v} aria-pressed={k.uso === v} onClick={() => pon(v)}>{t}</button>)}</div>}</div>
      {mal || mal2 ? <p className="nada">No se pudieron cargar las carteras. Recarga la página.</p> : !d || !L ? <div className="espera" />
        : !k ? <p className="nada">Las combinaciones se calculan en la próxima corrida completa.</p>
        : <>{k.uso === "real" ? <Propia k={k} X={X} /> : <Firma k={k} X={X} />}<Juntas key={k.uso} k={k} d={d} X={X} M={M} /><div className="mod"><Falta k={k} C={C} /></div></>}
      {d?.correlacion && <div className="mod"><Parecidas c={d.correlacion} base={base} /></div>}
    </>
  );
}

function Aviso({ k, X }) {
  const n = k.estrategias.length, l = k.estrategias.filter((e) => ["micro", "escalar"].includes(X[e]?.g)).length;
  return <p className="ojo">{l === n ? "Todas están listas para operar." : l ? `Solo ${l} de ${n} ${l === 1 ? "está lista" : "están listas"}: todavía no operes el conjunto con dinero real.` : "Ninguna está lista todavía: no operes el conjunto con dinero real."}</p>;
}
const Nombre = ({ n, X }) => X[n] ? <><a href={`#estrategias/${n}`}><b>{X[n].t}</b></a><small>{donde(X[n])} · {QUE[X[n].g][2]}</small></> : <b>{nombreBonito(n)}</b>;

function Propia({ k, X }) {
  const sola = k.sola || [], suma = sola.reduce((t, s) => t + Math.abs(s.ciego.dd), 0), dd = Math.abs(k.ciego?.dd || 0);
  return (
    <div className="dos"><section className="pn"><div className="t"><div><h2>La mejor combinación: estas {k.estrategias.length}</h2><p>Con 1 micro de cada una pide {usd(k.capital_para_1_micro)} de capital. Datos de 2024 en adelante.</p><Aviso k={k} X={X} /></div></div>
      <table><thead><tr><th>Estrategia</th><th>Gana al año</th><th>Peor caída</th></tr></thead><tbody>
        {sola.map((s) => <tr key={s.nombre}><td><Nombre n={s.nombre} X={X} /></td><td>{mas(s.ciego.anual)}</td><td>{usd(s.ciego.dd)}</td></tr>)}
        <tr className="tot"><td>Juntas</td><td className={k.ciego?.anual < 0 ? "p" : "g"}>{mas(k.ciego?.anual)}</td><td className="p">{usd(k.ciego?.dd)}</td></tr></tbody></table></section>
      {suma > 0 && <section className="pn"><div className="t"><div><h2>Por qué juntas</h2><p>{dd < suma ? "Pierden en días distintos. Por eso la caída del conjunto es menor que la suma de sus caídas." : "En este periodo cayeron a la vez: juntarlas no bajó el riesgo."}</p></div></div>
        <div className="reparto"><div><p><span>Suma de sus caídas</span><b>{usd(-suma)}</b></p><i>{sola.map((s) => <u key={s.nombre} style={{ width: `${(Math.abs(s.ciego.dd) / suma) * 100}%` }} />)}</i></div><div><p><span>Caída real, juntas</span><b>{usd(-dd)}</b></p><i><u style={{ width: `${Math.min(100, (dd / suma) * 100)}%` }} /></i></div></div></section>}</div>
  );
}

function dice(k, X) {
  const j = k.combinada, s = k.mejor_sola?.resultado, n = X[k.mejor_sola?.nombre] ? titulo(X[k.mejor_sola.nombre]) : nombreBonito(k.mejor_sola?.nombre);
  if (!s) return `Las ${k.estrategias.length} juntas`;
  if (k.uso === "fondeada") return j.cobrado >= s.cobrado ? `Juntas cobran ${usd(j.cobrado - s.cobrado)} más que ${n} sola` : `${n} sola cobra más`;
  if (j.pasa_pct >= s.pasa_pct) return `Juntas pasan más que ${n} sola`;
  const veces = Math.round(s.ses / j.ses);
  return veces > 1 ? `${n} sola pasa más, pero tarda ${veces} veces más` : `${n} sola pasa más`;
}
const FILAS = {
  evaluacion: [["Pasan la evaluación", "pasa_pct", "g"], ["Queman la cuenta", "quema_pct", "p"], ["Sesiones que tardan", "ses", ""]],
  fondeada: [["Llegan a cobrar", "cobra_pct", "g"], ["Terminan quemadas", "quema_pct", "p"], ["Cobrado en promedio", "cobrado", "", usd]],
};
function Firma({ k, X }) {
  const sola = k.mejor_sola, dos = [k.combinada, sola?.resultado].filter(Boolean);
  return (
    <div className="dos"><section className="pn"><div className="t"><div><h2>{dice(k, X)}</h2><p>En {firma(k)}, con datos de 2024 en adelante.</p><Aviso k={k} X={X} /></div></div>
      <table><thead><tr><th>De cada 100 intentos</th><th>{k.estrategias.length === 1 ? "Esta" : `Las ${k.estrategias.length} juntas`}</th>{dos[1] && <th>{X[sola.nombre]?.t || nombreBonito(sola.nombre)}, sola</th>}</tr></thead><tbody>
        {FILAS[k.uso].map(([t, q, c, v = num]) => <tr key={q}><td>{t}</td>{dos.map((o, i) => <td key={i} className={c}><b>{v(o[q])}</b></td>)}</tr>)}
        <tr><td>Micros de cada una</td>{dos.map((o, i) => <td key={i}>{o.manejo?.micros ?? "—"}</td>)}</tr></tbody></table></section>
      <section className="pn"><div className="t"><h2>{k.estrategias.length === 1 ? "La estrategia" : `Las ${k.estrategias.length} estrategias`}</h2></div><ul className="co">{k.estrategias.map((n) => <li key={n}><div><Nombre n={n} X={X} /></div>{X[n] && <Sello g={X[n].g} />}</li>)}</ul></section></div>
  );
}

/* La suma del conjunto se hace día a día con sus curvas y se dibuja al cierre de cada mes */
function Juntas({ k, d, X, M }) {
  const P = useMemo(() => periodo(M, 0), [M]);
  const S = useMemo(() => {
    const ns = k.estrategias; if (!ns.every((n) => d.curvas[n] && X[n])) return null;
    const fin = d.fechas.map((f, i) => i).filter((i) => i === d.fechas.length - 1 || Math.floor(d.fechas[i + 1] / 100) !== Math.floor(d.fechas[i] / 100));
    return [...ns.map((n, i) => ({ t: titulo(X[n]), v: X[n].curva.map((q) => q[0]), c: COLOR[i % 4], w: 1.8 })), { t: "Juntas", v: fin.map((i) => Math.round(ns.reduce((t, n) => t + d.curvas[n][i], 0))), c: "var(--tx)", w: 4, area: 1 }];
  }, [k, d, X]);
  if (!S || S.length < 3) return null;
  const orden = [S.at(-1), ...S.slice(0, -1)];
  return (
    <section className="pn"><div className="t"><div><h2>Cuánto dinero acumularon juntas</h2><p>Simulado desde 2017, con 1 micro de cada una y costos.</p></div></div>
      <div className="lin">{orden.map((s) => <span key={s.t} style={{ "--c": s.c }}><i />{s.t} <b>{mas(s.v.at(-1))}</b></span>)}</div>
      <Linea etiqueta="Dinero acumulado: juntas y cada una" n={P.n} h={movil() ? 220 : 400} s={S} ejeX={P.ejeX} franja={P.franja} dice={(i) => <Varias t={P.mes(i)} filas={orden.map((s) => [s.t, s.v[i], s.c === "var(--tx)" ? "var(--ln)" : s.c])} />} /></section>
  );
}

function Falta({ k, C }) {
  const c = k.combinada || {}, ev = k.consistencia, etapa = ev?.etapa || 2;
  const falta = !ev ? null : ev.frenada_por?.length ? `En alerta: ${ev.frenada_por.map(nombreBonito).join(", ")}.` : ev.sin_papel?.length ? `${ev.sin_papel.length} de ${k.estrategias.length} todavía no operaron en papel.` : etapa >= 3 ? "Nada, se comporta como prometía." : `Llevan ${ev.ops} de ${ev.min_ops || 30} operaciones en papel entre todas.`;
  return (
    <Bloque t="¿Qué le falta a este conjunto?">
      <Pares filas={[
        c.manejo && ["Cómo operarla", manejo(c.manejo)],
        falta && [`Para ${etapa >= 3 ? "subir el tamaño" : "ir con 1 micro"}`, falta, etapa < 4 && ev.sesiones_para_etapa3 ? `${duracion(ev.sesiones_para_etapa3)} a su ritmo, con ${num(ev.ops_por_sesion, 2)} operaciones por sesión` : null],
        k.uso === "real" && [<Palabra key="r" k="riesgo" />, num(k.ciego?.sharpe, 2), `de 2017 a 2023, ${num(k.entreno?.sharpe, 2)}; la mejor sola, ${num(Math.max(...(k.sola || []).map((q) => q.entreno?.sharpe || 0)), 2)}`],
        ev?.sesiones > 0 && [<Palabra key="p" k="parecida" />, `${num(100 * ev.p_consistencia, 0)} %`],
        k.estrategias.length > 1 && [<Palabra key="j" k="juntas" />, `${num(k.correlacion_max, 2)} como mucho`],
      ]} />
      <p className="sub">{EXPLICA[k.uso]} {C.nota === "solo con confirmadas" ? "Se arma solo con estrategias confirmadas." : `Mientras haya menos de 3 confirmadas, se arma con las ${C.candidatas} que están en papel.`} Calculada el {horaLima(C.calculado)}.</p>
    </Bloque>
  );
}

/* Dos que hacen casi lo mismo: se ven encima una de la otra */
export function Parecidas({ c, base }) {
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
