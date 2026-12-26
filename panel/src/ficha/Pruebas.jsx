import { useState } from "react";
import { Vecinos } from "../acero/Dibujos";
import { Bloque, Cifra, Elegir, Palabra, Pares, Tabla } from "../ui/piezas";
import { duracion, num, pct, usd, velas } from "../lib/fmt";
import { pendientes } from "../lib/lee";

// los nombres técnicos del examen, dichos en llano; uno nuevo sale tal cual
const EXAMEN = {
  "IS operaciones": "Operaciones de 2017 a 2021",
  "IS factor de beneficio": "Gana por cada $1 que pierde, 2017 a 2021",
  "IS % años positivos": "Años que ganó, de cada 100",
  "IS ganancia anual / caída máx.": "Lo que gana al año entre su peor caída",
  "OOS factor de beneficio": "Gana por cada $1 que pierde, 2022 y 2023",
  "OOS neto": "Dinero ganado en 2022 y 2023",
  "OOS Sharpe / IS Sharpe": "Cuánto conserva en 2022 y 2023 de lo que mostró antes",
  "MC precios: PF mediano": "Con precios movidos al azar, gana por cada $1",
  "MC precios: % corridas con PF>1": "Con precios movidos al azar, veces que gana de cada 100",
  "MC saltar 10% de operaciones: PF p5": "Si te pierdes 1 de cada 10 operaciones, en un mal caso",
  "Costos dobles: PF": "Pagando el doble de costos",
  "Multi-mercado: PF mediano": "En otros mercados",
  "Mercados hermanos: PF mediano (evidencia extra)": "En mercados parecidos",
  "Walk-forward 2020-2023: PF": "Reajustándola año a año, 2020 a 2023",
  "Parámetros vecinos: % rentables": "Versiones casi iguales que también ganan, de cada 100",
  "Temporalidades vecinas: % que aguantan": "Velas vecinas donde aguanta, de cada 100",
  "Ventaja por operación sobre entrar siempre (USD)": "Dólares por operación de más que entrando siempre",
  "Sharpe deflactado (todas las búsquedas)": "Que no sea suerte, contando todas las búsquedas",
};
const CONF = { alto: "alta", medio: "media", bajo: "baja" };

function Nivel({ t, v, min, d, sin = "—" }) {
  return (
    <div className="nivel"><span>{t}</span><b>{v == null ? sin : `${num(v, 0)} %`}</b>
      <i className="ranura">{v != null && <u className={v < min ? "q" : ""} style={{ transform: `scaleX(${Math.max(0.01, Math.min(1, v / 100))})` }} />}<s style={{ left: `${min}%` }} /></i><small>{d}</small></div>
  );
}

function Limpia({ v, clase }) {
  if (!v) return <p>{clase !== "indices" ? "No hay datos guardados de 2014 a 2016 para este mercado." : "Todavía no se hizo. Es una sola prueba, con datos guardados aparte."}</p>;
  return (
    <>
      <p className="grito">{v.veredicto === "pasa" ? "Los pasó" : v.veredicto === "no_pasa" ? "No los pasó: en esos años no se sostuvo" : "Quedó en duda: no bastan para confirmarla ni para descartarla"}</p>
      <Pares filas={[["Años", v.periodo], ["Operaciones", num(v.ops)], [<Palabra key="p" k="gana1" />, num(v.pf, 2)], ["Confianza de todas las pruebas", CONF[v.confianza] || "sin nota", CONF[v.confianza] ? null : "es una versión de otra estrategia y se comparó con ella"]]} />
    </>
  );
}

export default function Pruebas({ x, s, b }) {
  if (!s) {
    return (
      <>
        <Bloque t="¿Pasó el examen?"><p className="grito">Pasó {b.resumen.pruebas.replace("/", " de ")} pruebas</p>{b.resumen.sharpe_deflactado != null && <Pares filas={[[<Palabra key="s" k="suerte" />, `${num(100 * b.resumen.sharpe_deflactado, 0)} %`]]} />}</Bloque>
        <Bloque t="¿Funcionó en años que nadie usó?"><Limpia v={b.validacion_limpia} clase={x.c} /></Bloque>
      </>
    );
  }
  const v = s.validacion || {}, ev = s.evidencia || {}, ps = v.pruebas || [], obl = ps.filter((p) => !p.informativa), pasan = obl.filter((p) => p.pasa).length;
  const r = s.rachas, sens = s.ajuste?.sensibilidad || [], malas = sens.filter((d) => d.forma === "pico" || d.forma === "fragil").length, t = v.temporalidades;
  const f = pendientes(s), c = (n) => num(n, Math.abs(n) < 20 && !Number.isInteger(n) ? 2 : 0);
  return (
    <>
      {f && <Bloque t={f.t === "Para subir el tamaño" ? "¿Qué falta para subir el tamaño?" : "¿Qué falta para ir con 1 micro?"} d={f.ses ? `A su ritmo, ${duracion(f.ses)}.` : null}><ul className="faltan">{f.L.map(([ok, x]) => <li key={x} className={ok ? "ok" : ""}>{x}</li>)}</ul></Bloque>}
      <Bloque t="¿Cuánto fiarse?">
        <div className="niveles">
          <Nivel t="Que tenga ventaja de verdad" v={ev.p_positiva != null ? 100 * ev.p_positiva : null} min={100 * (ev.liston_etapa3 || 0.95)} d="Con su historial desde 2022 y lo que lleva en papel." />
          <Nivel t={<Palabra k="suerte" />} v={v.sharpe_deflactado != null ? 100 * v.sharpe_deflactado : null} min={95} d={v.pruebas_contadas > 1 ? `Descontando ${num(v.pruebas_contadas)} estrategias probadas. Solo informa.` : "No salió de la búsqueda masiva. Solo informa."} />
          <Nivel t={<Palabra k="parecida" />} v={ev.sesiones ? 100 * ev.p_consistencia : null} sin="aún no se sabe" min={5} d="La marca es el límite de alerta." />
        </div>
      </Bloque>
        <Bloque t="¿Funcionó en años que nadie usó?"><Limpia v={s.validacion_limpia} clase={s.clase} /></Bloque>
        <Bloque t="¿Cuántas pérdidas seguidas esperar?">
          {r ? <>
            <div className="cifras"><Cifra v={`${r.tipica} seguidas`} t="en un año normal" s={usd(r.usd_tipica)} /><Cifra v={`${r.mala} seguidas`} t="en un año malo, 1 de cada 20" s={usd(r.usd_mala)} /></div>
            <p>Gana {num(r.acierto, 0)} de cada 100 operaciones, unas {num(r.ops_anio)} al año. Con esos números, {r.tipica} pérdidas seguidas no significan que esté rota. La racha más larga de su historial fue de {r.vista}.</p>
          </> : <p>Todavía no hay operaciones suficientes para medirlo.</p>}
        </Bloque>
      <Bloque t={`¿Pasó el examen? ${pasan} de ${obl.length}`} d={`Lo que se le pidió para entrar.${ps.length > obl.length ? " Las que solo informan no cuentan." : ""}`}>
        <Tabla clave={(p) => p.prueba} filas={ps} cols={[["prueba", "Prueba", (p) => <>{EXAMEN[p.prueba] || p.prueba}{p.informativa && <small>solo informa</small>}</>], ["pasa", "¿Pasa?", (p) => (p.pasa ? "Sí" : <b className="pierde-t">No</b>)], ["valor", "Sacó", (p) => c(p.valor)], ["umbral", "Mínimo", (p) => c(p.umbral)]]} />
      </Bloque>
      {t?.filas && <Velas t={t} />}
      {sens.length > 0 && <Bloque t="¿Aguanta si muevo sus números?" d={`Ganancia por riesgo de 2017 a 2023 al mover cada número poco a poco. ${malas ? `${malas} ${malas === 1 ? "número es delicado" : "números son delicados"}.` : "Ningún número es delicado."}`}><div className="rejilla">{sens.map((d, i) => <Vecinos key={d.que + i} d={d} />)}</div></Bloque>}
      <Ajuste a={s.ajuste} />
    </>
  );
}

function Velas({ t }) {
  const orig = t.filas.find((f) => f.original), vec = t.filas.filter((f) => !f.original && f.aplica !== false);
  let l = `Aguanta en ${t.aguantan} de ${t.total}. `;
  l += t.mejor_tf !== t.original ? `De 2017 a 2023 rindió algo mejor en ${velas(t.mejor_tf)}, pero se queda en la suya: cambiarla sería elegir mirando atrás.` : "Su tamaño de vela es también el que mejor rindió.";
  if (vec.length && vec.every((f) => (f.ciego_pf || 0) < 1.15) && (orig?.ciego_pf || 0) >= 1.15) l += " Desde 2024 las vecinas apenas empatan, así que la ventaja reciente depende más de su tamaño de vela.";
  return (
    <Bloque t="¿Funciona con otras velas?" d="La misma idea mirando las mismas horas. Si solo funcionara en una, sería ruido.">
      <Tabla clave={(f) => f.tf} filas={t.filas} destacar={(f) => f.original} cols={[
        ["tf", "Velas", (f) => <>{velas(f.tf).replace(" ", "\u00a0")}{f.original && <small>la suya</small>}</>], ["a", "¿Aguanta?", (f) => (f.aplica === false ? "No aplica" : f.aguanta ? "Sí" : "No")],
        ["pf", "Por cada $1, 2017 a 2023", (f) => num(f.pf, 2)], ["neto", "Ganado", (f) => usd(f.neto, { signo: true })], ["ret_dd", "Ganancia entre su peor caída", (f) => num(f.ret_dd, 1)], ["ops", "Operaciones", (f) => num(f.ops)],
        ["ciego_pf", "Por cada $1, desde 2024", (f) => num(f.ciego_pf, 2)], ["ciego_neto", "Ganado desde 2024", (f) => usd(f.ciego_neto, { signo: true })],
      ]} />
      <p>{l}</p>
    </Bloque>
  );
}

const FILAS = [["neto_anual", "Gana al año", usd], ["dd", "Peor caída", usd], ["sharpe", "Ganancia por riesgo", (x) => num(x, 2)], ["acierto", "Acierta", (x) => pct(x, 0)], ["racha", "Pérdidas seguidas en un año malo", (x) => `${x}`], ["usd_racha", "Lo que cuesta esa racha", usd], ["ops_anio", "Operaciones al año", (x) => num(x)]];
const dato = (f, k) => (!f ? null : k === "racha" ? f.racha?.mala : k === "usd_racha" ? f.racha?.usd_mala : f[k]);
const VEREDICTOS = {
  paralela: ["Es una versión para evaluaciones", "Corre en papel al lado de la original, que sigue igual, para compararlas con datos nuevos. No suma en la cartera."],
  original: ["Se queda la original", "Ninguna variante la superó con las mismas reglas."],
  suerte: ["Se queda la original", "Hay una versión con mejores números, pero la mejora no supera lo que saldría por suerte con tantas pruebas."],
  no_aprueba: ["Se queda la original", "La mejora supera el listón, pero la versión nueva no aprueba el examen completo."],
  mejora: ["Hay una versión mejor", "Supera el listón contra la suerte y aprueba el examen. Empieza en papel desde cero, como versión nueva."],
};

function Ajuste({ a }) {
  const [cual, setCual] = useState(a?.elegida ? "elegida" : "tranquila");
  const [per, setPer] = useState("2024+");
  if (!a) return <Bloque t="¿Mejora si se ajusta?"><p>El ajuste todavía no pasó por esta estrategia. Va por turnos, primero las que están en papel.</p></Bloque>;
  const [t, d] = VEREDICTOS[a.veredicto] || VEREDICTOS.original, alt = a[cual], o = a.original?.[per], n = alt?.ficha?.[per], D = a.decision;
  const ops = [a.elegida && ["elegida", "La mejor"], a.tranquila && ["tranquila", "Racha más corta"]].filter(Boolean);
  return (
    <Bloque t="¿Mejora si se ajusta?" d="Cierres parciales, protección, objetivos, pausas, filtros, horarios y velas, probados sobre esta estrategia.">
      <p className="grito">{t}</p><p>{d}</p>
      {alt && (
        <>
          <div className="mandos-l">{ops.length > 1 && <Elegir etiqueta="Versión" valor={cual} onChange={setCual} opciones={ops} />}<Elegir etiqueta="Años" valor={per} onChange={setPer} opciones={[["2017-21", "2017 a 2021"], ["2022-23", "2022 y 2023"], ["2024+", "Desde 2024"]]} /></div>
          <table className="compara"><thead><tr><th /><th>Original</th><th>{cual === "elegida" ? "Ajustada" : "Racha corta"}</th></tr></thead>
            <tbody>{FILAS.map(([k, q, f]) => { const p = dato(o, k), z = dato(n, k); return <tr key={k}><th scope="row">{q}</th><td>{p == null ? "—" : f(p)}</td><td><b>{z == null ? "—" : f(z)}</b></td></tr>; })}</tbody></table>
          <h3>Qué cambia</h3><ul className="lista">{(alt.cambios || []).map((q) => <li key={q}>{q.replace(/^./, (z) => z.toUpperCase())}</li>)}</ul>
          {alt.lote?.micros_max > 1 && <p>Necesita {alt.lote.micros} {alt.lote.micros === 1 ? "micro" : "micros"} al entrar{alt.lote.micros_max > alt.lote.micros ? ` y hasta ${alt.lote.micros_max} abiertos` : ""}. Las cifras están llevadas al riesgo de 1 micro para poder comparar.</p>}
          {cual === "elegida" ? D && <p>Fuerza de la mejora: {num(D.t, 1)}, y hacen falta {num(D.liston, 1)}. El listón sube con cada prueba: aquí se hicieron {num(D.pruebas)}.</p> : <p>Es comodidad, no más ganancia: la racha se acorta sin costar más y se cede como mucho 10 % de ganancia por riesgo hasta 2023.</p>}
        </>
      )}
      <p className="sub">Se elige con datos hasta 2023; lo de 2024 en adelante se mira al final. {a.calculado && `Calculado el ${a.calculado.slice(0, 10)}.`}</p>
    </Bloque>
  );
}
