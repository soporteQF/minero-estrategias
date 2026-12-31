import { useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { fecha, horaLima, manejo, nombreBonito, num, usd } from "../lib/fmt";
import { Bloque, Cifra, Pares } from "../ui/piezas";
import { Linea, Varias, movil } from "./Lineas";
import { mesDe } from "./periodo";

/* El equipo: varias estrategias que ganan en días distintos, operadas juntas en una sola cuenta.
   Lo arma el director del minero (minero/director.py) con 2017-2023; desde 2024 son datos que no vio. */
const USOS = [["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"]];
const mas = (v) => usd(v, { signo: true });
const corto = (f) => (f.programa || "").toLowerCase().startsWith((f.firma || "").toLowerCase()) ? f.programa : `${f.firma} ${f.programa}`;

export default function Equipo() {
  const [d, mal] = useDatos("equipo.json"), [uso, setUso] = useState("evaluacion");
  return (
    <>
      <div className="cab"><div><h1>Equipo</h1><p>Estrategias que ganan en días distintos, operadas juntas en una cuenta para tener más días en verde.</p></div>
        <div className="sg" role="group" aria-label="Para qué">{USOS.map(([v, t]) => <button key={v} aria-pressed={uso === v} onClick={() => setUso(v)}>{t}</button>)}</div></div>
      {mal ? <p className="nada">Todavía no hay equipo calculado. Se arma en la próxima corrida completa.</p> : !d ? <div className="espera" />
        : <><p className="ojo">En papel: el minero lo sigue día a día con datos que nadie vio. Todavía no lo operes con dinero real.</p>
          <Arriba d={d} uso={uso} /><Papel d={d} /><Curva d={d} /><div className="dos"><Dias d={d} /><Firmas d={d} uso={uso} /></div><div className="mod"><Como d={d} /></div></>}
    </>
  );
}

function Arriba({ d, uso }) {
  const total = d.estrategias.reduce((t, e) => t + e.micros, 0), u = d.ultima_sesion, ops = u?.operaciones || [];
  const lucid = d.firmas.find((f) => f.id.startsWith("lucid")) || d.firmas[0], f = lucid?.equipo || {};
  const m = uso === "evaluacion" ? f.manejo_evaluacion : f.manejo_fondeada;
  return (
    <div className="dos">
      <section className="pn"><div className="t"><div><h2>Quiénes son y con cuántos micros</h2><p>{total} micros en total. {uso === "evaluacion" ? "Para pasar la evaluación." : "Ya fondeada: el mismo equipo y los mismos micros."}</p></div></div>
        <table><thead><tr><th>Estrategia</th><th>Mercado</th><th>Micros</th></tr></thead><tbody>
          {d.estrategias.map((e) => <tr key={e.nombre}><td><a href={`#estrategias/${e.nombre}`}><b>{nombreBonito(e.nombre)}</b></a></td><td>{e.simbolo === "ES" ? "MES" : e.simbolo === "YM" ? "MYM" : "MNQ"}</td><td><b>{e.micros}</b></td></tr>)}
        </tbody></table>
        {m && <p className="sub">Cómo manejar la cuenta en {corto(lucid)}: {manejo(m)}.</p>}</section>
      <section className="pn"><div className="t"><div><h2>{ops.length ? `La última sesión: ${ops.length === 1 ? "1 señal" : `${ops.length} señales`}` : "La última sesión: sin señales"}</h2><p>{fecha(u?.tday)}, hora de Nueva York.</p></div></div>
        {ops.length ? <ul className="co">{ops.map((o, i) => <li key={i}><div><b>{nombreBonito(o.nombre)}</b><small>{o.lado === "largo" ? "Compra" : "Venta"} a las {o.entrada}, cierra a las {o.salida} · {o.micros} {o.micros === 1 ? "micro" : "micros"}</small></div><b className={o.usd < 0 ? "p" : "g"}>{mas(o.usd)}</b></li>)}</ul>
          : <p className="sub">Ninguna estrategia del equipo dio señal ese día.</p>}
        <div className="cifras"><Cifra v={<span className={u?.total < 0 ? "p" : u?.total > 0 ? "g" : ""}>{mas(u?.total || 0)}</span>} t="resultado del día" /></div></section>
    </div>
  );
}

function Papel({ d }) {
  const p = d.papel;
  if (!p) return null;
  const ult = p.dias.slice(-10).reverse();
  return (
    <section className="pn"><div className="t"><div><h2>{p.sesiones ? `En papel: ${p.sesiones} ${p.sesiones === 1 ? "sesión" : "sesiones"}` : "En papel desde hoy"}</h2>
      <p>{p.sesiones ? `Desde el ${fecha(p.desde)}, con los micros de arriba y costos.` : `Empezó el ${fecha(p.desde)}. Cada corrida completa agrega aquí el día que pasó.`}</p></div></div>
      {p.sesiones > 0 && <>
        <div className="cifras"><Cifra v={<span className={p.total < 0 ? "p" : p.total > 0 ? "g" : ""}>{mas(p.total)}</span>} t="acumulado en papel" />
          <Cifra v={`${p.dias_pos} de ${p.sesiones}`} t="días en verde" />{p.zona_A_total != null && <Cifra v={mas(p.zona_A_total)} t="Zona A sola, mismos días" />}</div>
        <table><thead><tr><th>Sesión</th><th>Resultado</th></tr></thead><tbody>
          {ult.map(([t, v]) => <tr key={t}><td>{fecha(t)}</td><td className={v < 0 ? "p" : v > 0 ? "g" : ""}><b>{v ? mas(v) : "Sin operar"}</b></td></tr>)}
        </tbody></table></>}
    </section>
  );
}

function Curva({ d }) {
  const P = useMemo(() => {
    const e = d.curva.equipo, z = d.curva.zona_A || [], ciego = Math.floor(d.medido_desde / 100), k = e.findIndex((q) => q[0] >= ciego);
    const zm = Object.fromEntries(z.map((q) => [q[0], q[1]]));
    const s = [{ t: "Equipo", v: e.map((q) => q[1]), c: "var(--tx)", w: 3.6, area: 1 }];
    if (z.length) s.push({ t: "Zona A sola", v: e.map((q) => zm[q[0]] ?? 0), c: "var(--l1)", w: 2 });
    return { s, n: e.length, m: e.map((q) => q[0]), ejeX: e.map((q, i) => [i, q[0]]).filter(([, q]) => q % 100 === 1).map(([i, q]) => [i, Math.floor(q / 100)]), franja: k > 0 ? [k, "Desde 2024: datos que no vio"] : null };
  }, [d]);
  return (
    <section className="pn"><div className="t"><div><h2>Cuánto acumuló el equipo contra Zona A sola</h2><p>Simulado desde 2017 con los micros de arriba y costos. El equipo se eligió solo con 2017-2023.</p></div></div>
      <div className="lin">{P.s.map((s) => <span key={s.t} style={{ "--c": s.c }}><i />{s.t} <b>{mas(s.v.at(-1))}</b></span>)}</div>
      <Linea etiqueta="Dinero acumulado: equipo y Zona A sola" n={P.n} h={movil() ? 220 : 380} s={P.s} ejeX={P.ejeX} franja={P.franja}
        dice={(i) => <Varias t={mesDe(P.m[i])} filas={P.s.map((s) => [s.t, s.v[i], s.c === "var(--tx)" ? "var(--ln)" : s.c])} />} /></section>
  );
}

function Dias({ d }) {
  const e = d.metricas.equipo.ciego, z = d.metricas.zona_A?.ciego;
  const filas = [["Días en verde", "dias_pos", (v) => `${num(v, 0)} %`], ["Semanas en verde", "semanas_pos", (v) => `${num(v, 0)} %`],
    ["Peor racha de días en rojo", "racha_dias", (v) => num(v)], ["Gana al año", "anual", mas], ["Peor caída", "dd", usd]];
  return (
    <section className="pn"><div className="t"><div><h2>Más días en verde</h2><p>Desde 2024, datos que el minero no vio al elegirlo.</p></div></div>
      <table><thead><tr><th></th><th>Equipo</th>{z && <th>Zona A sola</th>}</tr></thead><tbody>
        {filas.map(([t, k, f]) => <tr key={k}><td>{t}</td><td><b>{f(e[k])}</b></td>{z && <td>{f(z[k])}</td>}</tr>)}
      </tbody></table></section>
  );
}

function Firmas({ d, uso }) {
  return (
    <section className="pn"><div className="t"><div><h2>{uso === "evaluacion" ? "De cada 100 evaluaciones, cuántas pasa" : "Cuánto cobra por cuenta fondeada"}</h2><p>Cuentas de 50K, caminos armados con días reales desde 2024.</p></div></div>
      <table><thead><tr><th>Firma</th><th>Equipo</th><th>Zona A sola</th></tr></thead><tbody>
        {d.firmas.map((f) => <tr key={f.id}><td>{corto(f)}</td>
          {uso === "evaluacion" ? <><td className="g"><b>{num(f.equipo?.pasa_pct, 0)}</b><small> en {num(f.equipo?.ses)} ses.</small></td><td>{num(f.zona_A?.pasa_pct, 0)}</td></>
            : <><td className="g"><b>{usd(f.equipo?.cobrado)}</b></td><td>{usd(f.zona_A?.cobrado)}</td></>}</tr>)}
      </tbody></table></section>
  );
}

function Como({ d }) {
  const e = d.metricas.equipo;
  return (
    <Bloque t="¿Cómo se armó?">
      <Pares filas={[
        ["Qué busca", "Estrategias que ganan en días distintos: se suma una mientras suban las semanas en verde de 2017 a 2023."],
        ["Tamaño", "Kelly prudente con 2017-2023, en micros enteros y nunca menos de 1."],
        ["En 2017-2023", `${num(e.entreno.dias_pos, 0)} % de días y ${num(e.entreno.semanas_pos, 0)} % de semanas en verde`],
        ["Cuándo cambia", "Se recalcula en cada corrida completa; si entra o sale una estrategia, se ve aquí."],
      ]} />
      {d.propuesta && <p className="sub">Con las estrategias de hoy, el minero armaría otro: {d.propuesta.map((e) => `${nombreBonito(e.nombre)} ×${e.micros}`).join(", ")}. El equipo en papel no cambia solo.</p>}
      <p className="sub">Las operaciones que se pisan en el tiempo se simulan juntas, con el flotante de todas en cada minuto. Calculado el {horaLima(d.calculado)}.</p>
    </Bloque>
  );
}
