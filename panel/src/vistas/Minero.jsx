import { useEffect, useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { fecha, fechaHora, hace, nombreBonito, num, pct, ponerTitulos, usd } from "../lib/fmt";
import { MERCADO } from "../lib/etapas";
import { Bloque, Cifra, Elegir, Mas, Palabra, Pares, Tabla } from "../ui/piezas";
import { Curva } from "../ui/Graficos";

const PARTES = [["corridas", "Qué hizo"], ["busquedas", "Búsquedas"], ["aprende", "Qué aprende"], ["afinar", "Afinado"], ["datos", "Datos y ajustes"]];

export default function Minero({ base, parte = "corridas", ir }) {
  const [m, mal] = useDatos("minero.json");
  if (m) ponerTitulos(m.titulos);
  const k = PARTES.some(([q]) => q === parte) ? parte : "corridas";
  return (
    <>
      <h1>El minero</h1>
      <nav className="partes" aria-label="Partes"><div>{PARTES.map(([q, t]) => <button key={q} className={q === k ? "on" : ""} onClick={(e) => { ir(q === "corridas" ? "minero" : `minero/${q}`); e.currentTarget.scrollIntoView({ inline: "center", block: "nearest", behavior: "smooth" }); }}>{t}</button>)}</div></nav>
      <div key={k} className="parte">
        {mal ? <p className="fallo">No se pudo cargar esta parte. Recarga la página.</p> : !m ? <div className="espera" />
          : k === "corridas" ? <Corridas m={m} base={base} ir={ir} /> : k === "busquedas" ? <Busquedas m={m} ir={ir} /> : k === "aprende" ? <Aprende a={m.aprendizaje} />
          : k === "afinar" ? <Afinar /> : <Datos m={m} base={base} />}
      </div>
    </>
  );
}

function proximo(ahora) {
  // corre dos veces al día: 01:30 UTC (completa) y 17:00 UTC (mediodía en Nueva York: busca y afina)
  const d = new Date(ahora);
  return [[1, 30, "completa"], [17, 0, "de mediodía"]].map(([h, mi, t]) => {
    const p = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), h, mi));
    if (p.getTime() <= ahora) p.setUTCDate(p.getUTCDate() + 1);
    return { ms: p.getTime() - ahora, t };
  }).sort((a, b) => a.ms - b.ms)[0];
}
function Proxima() {
  const [t, setT] = useState(Date.now);
  useEffect(() => { const i = setInterval(() => setT(Date.now()), 30000); return () => clearInterval(i); }, []);
  const p = proximo(t);
  return <p className="grito">La próxima corrida, {p.t}, es en {Math.floor(p.ms / 3600000)} h {String(Math.floor((p.ms % 3600000) / 60000)).padStart(2, "0")} min</p>;
}

const tardo = (a, b) => {
  const s = (new Date(b.replace(" ", "T")) - new Date(a.replace(" ", "T"))) / 1000;
  return !isFinite(s) ? "—" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min`;
};

// los resúmenes vienen con los nombres internos: se cambian por los que ves en el resto del panel
const conNombres = (t) => t.replace(/\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b/g, (n) => { const b = nombreBonito(n); return n.startsWith("gen_") && b === "Candidata descartada" ? n : b; });
function Texto({ md }) {
  const b = useMemo(() => {
    const o = []; let tab = null;
    md.split("\n").forEach((l, i) => {
      if (l.startsWith("|")) {
        const c = l.split("|").slice(1, -1).map((q) => q.trim());
        if (c.every((q) => /^:?-+:?$/.test(q))) return;
        if (!tab) o.push(tab = { cab: c, f: [], i }); else tab.f.push(c);
        return;
      }
      tab = null;
      if (l.startsWith("# ") || !l.trim()) return;
      o.push(l.startsWith("## ") ? <h3 key={i}>{l.slice(3)}</h3> : <p key={i} className={l.startsWith("- ") ? "punto" : ""}>{conNombres(l.replace(/^- /, "").replace(/\*\*/g, ""))}</p>);
    });
    return o;
  }, [md]);
  return <div className="texto">{b.map((q) => (q.cab ? <Tabla key={q.i} filas={q.f} cols={q.cab.map((c, j) => [String(j), c, (f) => (j ? f[j] : conNombres(f[0]))])} /> : q))}</div>;
}

const EVENTO = { alta: "empieza en papel", pine: "script de TradingView al día", viva: "ya tiene operaciones en papel", confirmada: "lista para 1 micro", incubando: "vuelve a incubar", retirada: "retirada" };
// "búsqueda busqueda_2026…; papel desde 20261225; estado incubando" -> solo de dónde vino: lo demás ya lo dice la línea
const detalle = (e) => conNombres((e.detalle || "").replace(/;\s*papel desde \d+/, "").replace(/;\s*estado \w+/, "").replace(/^búsqueda busqueda_\w+/, "la encontró una búsqueda")).replace(/^./, (c) => c.toUpperCase());
const ORIGEN = { respaldo: "por el respaldo", manual: "a mano" };

function Corridas({ m, base, ir }) {
  const [ver, setVer] = useState(8), [ab, setAb] = useState(-1), [pine, setPine] = useState(false), [nev, setNev] = useState(12);
  const evs = pine ? m.eventos : m.eventos.filter((e) => e.tipo !== "pine");
  const existe = useMemo(() => new Set(base.lista.map((x) => x.n)), [base]);
  return (
    <>
      <Proxima />
      <div className="par">
        <Bloque t="Corridas" d="Toca una para leer lo que hizo. Hora UTC.">
          <div className="corridas">{m.corridas.slice(0, ver).map((c, i) => (
            <div key={c.inicio + i}>
              <button aria-expanded={ab === i} onClick={() => setAb(ab === i ? -1 : i)}><b>{fechaHora(c.inicio)}</b><span>{c.modo === "mediodia" ? "de mediodía" : "completa"}{ORIGEN[c.origen] ? `, ${ORIGEN[c.origen]}` : ""}</span><em>{tardo(c.inicio, c.fin)}</em></button>
              {ab === i && <Texto md={c.resumen} />}
            </div>
          ))}</div>
          <Mas total={m.corridas.length} visibles={ver} paso={12} ver={setVer} />
        </Bloque>
        <Bloque t="Qué cambió" d="Altas, ascensos y retiros.">
          <ul className="eventos">{evs.slice(0, nev).map((e, i) => (
            <li key={i}><small>{fechaHora(e.fecha)}</small>{existe.has(e.estrategia) ? <button className="enlace" onClick={() => ir(`estrategias/${e.estrategia}`)}>{nombreBonito(e.estrategia)}</button> : <b>{nombreBonito(e.estrategia || "minero")}</b>}: {EVENTO[e.tipo] || e.tipo}.{e.tipo !== "pine" && <p>{detalle(e)}</p>}</li>
          ))}</ul>
          <Mas total={evs.length} visibles={nev} paso={20} ver={setNev} />
          <label className="casilla"><input type="checkbox" checked={pine} onChange={(z) => setPine(z.target.checked)} />Ver también los scripts de TradingView</label>
        </Bloque>
      </div>
      <details><summary>Cómo trabaja cada día</summary><p>Corre dos veces. La completa, a las 20:30 de Nueva York (21:30 en verano), agrega los datos nuevos, sigue cada estrategia en papel, busca y afina. La de mediodía (12:00 de Nueva York en invierno) solo busca en otro mercado y sigue afinando, sin tocar el papel. Si GitHub atrasa o salta una, un respaldo la lanza unas horas después: la completa a las 22:17, 00:47 o 03:13 y la de mediodía a las 13:23 o 15:41, hora de Nueva York.</p></details>
    </>
  );
}

const porTanda = (b) => (b?.islas || 0) * (b?.poblacion || 0) * ((b?.generaciones || 0) + 1);

function Busquedas({ m, ir }) {
  const [d, mal] = useDatos("busquedas.json");
  const [i, setI] = useState(0);
  if (mal) return <p className="fallo">No se pudieron cargar las búsquedas.</p>;
  if (!d) return <div className="espera" />;
  const bs = [...d.busquedas].reverse(), b = bs[i], q = m.config?.busqueda || {};
  const ev = d.busquedas.reduce((s, x) => s + (x.evaluadas || 0), 0), ap = d.busquedas.reduce((s, x) => s + (x.aprobadas || 0), 0);
  const reg = (n) => d.registro[n];
  const pasos = b && [["Probadas", "inventadas al azar y mezcladas", b.evaluadas], ["Ganan de 2017 a 2021", "los años de diseño", b.positivas_is], ["Examinadas a fondo", "las mejores", b.examinadas], ["Resisten el examen", "costos, otras velas, números movidos", b.robustas], ["Aprobadas", "también desde 2024", b.aprobadas], ["Entraron a papel", "distintas a las que ya están", (b.candidatas || []).filter((c) => reg(c.nombre)).length]];
  return (
    <>
      <Bloque t="De dónde salen" d="El minero mezcla reglas, se queda con las que ganan y las somete al examen. Casi todas caen en el camino, y eso es lo que se busca.">
        <div className="cifras"><Cifra v={num(ev)} t={`probadas en ${d.busquedas.length} búsquedas`} /><Cifra v={num(ap)} t={`aprobadas, el ${num((ap / Math.max(1, ev)) * 100, 2)} %`} /><Cifra v={num(d.activas)} t="llegaron a papel o más allá" /></div>
        <Pares filas={[["Cada noche prueba", num(porTanda(q.cada_noche))], q.mediodia && ["A mediodía", num(porTanda(q.mediodia)), "en otro mercado"], ["Los domingos", num(porTanda(q.semanal))], (q.simbolos || []).length > 1 && ["Cada noche cambia de mercado", q.simbolos.join(", ")]]} />
      </Bloque>
      {b && (
        <Bloque t="Una búsqueda por dentro">
          <select aria-label="Búsqueda" value={i} onChange={(e) => setI(+e.target.value)}>{bs.map((x, j) => <option key={x.carpeta} value={j}>{fechaHora(x.fecha)} · {x.simbolo || "NQ"} · {num(x.evaluadas)} probadas, {x.aprobadas} aprobadas</option>)}</select>
          <ol className="embudo">{pasos.map(([t, s, v]) => <li key={t}><span>{t}<small>{s}</small></span><i><b style={{ width: `${v ? Math.max(1.5, 100 * Math.sqrt(v / Math.max(1, b.evaluadas))) : 0}%` }} /></i><em>{num(v)}</em></li>)}</ol>
          <p><Palabra k="pbo" />: {num(b.pbo * 100, 0)} %. {b.pbo < 0.5 ? "Está por debajo de 50 %: la mejor del lote suele seguir siendo buena fuera de él." : "De 50 % para arriba, el lote se parece demasiado a ruido: ninguna se da por buena solo por ganar ahí."}</p>
          <Tabla clave={(c, j) => c.nombre + j} filas={b.candidatas || []} alTocar={(c) => reg(c.nombre) && (() => ir(`estrategias/${reg(c.nombre)}`))} cols={[
            ["n", "Candidata", (c) => <>{nombreBonito(reg(c.nombre) || c.nombre)}<small>{String(c.nombre).startsWith("gen_") ? `id ${c.nombre.slice(4)}` : ""}</small></>],
            ["r", "Resultado", (c) => (reg(c.nombre) ? <b>En papel</b> : c.aprobada ? "Aprobada, parecida a otra" : "No pasó")],
            ["a", "Por cada $1, 2017 a 2021", (c) => num(c.is_pf, 2)], ["b", "2022 y 2023", (c) => num(c.oos_pf, 2)], ["c", "Desde 2024", (c) => num(c.ciego_pf, 2)],
            ["d", "Ganado desde 2024", (c) => usd(c.ciego_neto, { signo: true })], ["e", <Palabra key="s" k="suerte">No es suerte</Palabra>, (c) => num(c.sharpe_defl, 2), "No es suerte"], ["f", "Reglas", (c) => num(c.complejidad)],
          ]} />
        </Bloque>
      )}
    </>
  );
}

function Aprende({ a }) {
  if (!a) return <p className="nada">Todavía no hay nada que aprender: hacen falta estrategias en papel.</p>;
  const inf = a.info_bloques || [], es = [...(a.estrategias || [])].sort((x, y) => y.nota - x.nota), max = Math.max(...inf.flatMap((x) => [x.peso, x.base]), 0.01);
  return (
    <>
      <Bloque t="Qué tipo de regla usa más" d={`Mira cómo les va en papel a las estrategias y usa más lo que aguanta. Siempre reparte parejo un ${num(100 * (a.exploracion || 0.25), 0)} % para seguir explorando. La raya es de donde partió.`}>
        <div className="niveles">{inf.map((x) => (
          <div key={x.clave} className="nivel"><span>{x.bloque.replace(/^./, (c) => c.toUpperCase())}</span><b>{num(100 * x.peso, 0)} %</b><i><u style={{ width: `${(100 * x.peso) / max}%` }} /><s style={{ left: `${(100 * x.base) / max}%` }} /></i><small>{x.estrategias ? `Nota ${x.nota > 0 ? "+" : ""}${num(x.nota, 2)}, por ${x.estrategias} ${x.estrategias === 1 ? "estrategia" : "estrategias"}` : "Sin datos todavía"}</small></div>
        ))}</div>
      </Bloque>
      <Bloque t="De dónde sale la nota" d="Va de −1, si todas se retiraron, a +1, si todas se pueden subir de tamaño. Cuenta más quien lleva más operaciones.">
        {es.length ? <Tabla clave={(x) => x.nombre} filas={es} cols={[["n", "Estrategia", (x) => nombreBonito(x.nombre)], ["nota", "Nota", (x) => <b>{x.nota > 0 ? "+" : ""}{num(x.nota, 2)}</b>], ["peso", "Cuánto cuenta", (x) => num(x.peso, 2)], ["b", "Reglas que usa", (x) => x.bloques.join(", ")]]} /> : <p>Ninguna estrategia en papel tiene pruebas suficientes todavía.</p>}
      </Bloque>
    </>
  );
}

const VER = { mejora: "Mejora de verdad", mixto: "Sin prueba clara", peor: "La original sigue siendo mejor", igual: "La original se queda" };
const TR = { IS: ["2017 a 2021", "para elegir"], OOS: ["2022 y 2023", "para elegir"], CIEGO: ["2024 hasta el papel", "no se usó para elegir"], PAPEL: ["Desde el papel", "no se usó para elegir"] };

function Afinar() {
  const [d, mal] = useDatos("afinar.json");
  const [i, setI] = useState(null);
  const L = d?.afinar || [], a = L[i ?? Math.max(0, L.findIndex((x) => x.estado === "afinando"))];
  const f = a?.final || {}, or = d?.originales?.[a?.base];
  const series = useMemo(() => (f.equity ? [{ t: "Final", v: f.equity, color: "var(--tinta)", g: 2.4 }, or && { t: "Original", v: or, color: "var(--ocre2)", g: 1.8, d: "6 3" }].filter(Boolean) : null), [f, or]);
  const curva = useMemo(() => {
    const c = a?.curva; if (!c || c.length < 2) return null;
    return { ini: c[0], fin: c.at(-1), saltos: c.length };
  }, [a]);
  if (mal) return <p className="fallo">No se pudo cargar el afinado.</p>;
  if (!d) return <div className="espera" />;
  if (!a) return <p className="nada">Todavía no afina ninguna.</p>;
  const ps = f.pruebas || [], pasan = ps.filter((p) => p.pasa).length;
  return (
    <>
      <Bloque t="Miles de variantes de una sola" d="Mueve filtros, entradas, salidas, stops, horario y velas alrededor de una estrategia que ya funciona. Elige sin mirar 2024 en adelante. Cuando termina, pasa a la siguiente.">
        {L.length > 1 && <Elegir etiqueta="Estrategia" valor={L.indexOf(a)} onChange={setI} opciones={L.map((x, j) => [j, nombreBonito(x.base)])} />}
        <p className="grito">{f.veredicto ? VER[f.veredicto.clase] : a.estado === "terminado" ? "Terminó" : "Sigue probando"}</p>
        <p>{f.veredicto?.texto || "Todavía ninguna variante pasa el examen. El minero sigue probando cada noche."}</p>
        <Pares filas={[
          ["Variantes probadas", `${num(a.ensayos_total)} de ${num(a.meta?.total || 30000)}`, `desde el ${a.inicio}, en ${a.corridas?.length || 0} ${a.corridas?.length === 1 ? "tanda" : "tandas"}; ${a.estado === "terminado" ? "terminado" : a.estado}`],
          ["Vecinas medidas", num(a.ensayos_total_meseta || 0)],
          ["Tandas sin cambiar la final", `${a.corridas?.at(-1)?.estable ?? 0} de ${a.meta?.estable_corridas}`],
          curva && ["Mejor puntaje al diseñar", `de ${num(curva.ini[1], 2)} a ${num(curva.fin[1], 2)}`, `mejoró ${curva.saltos} veces; la última en el ensayo ${num(curva.fin[0])}`],
        ]} />
      </Bloque>
      {f.huella && (
        <>
          <Bloque t="Original y final"><Curva fechas={d.fechas} series={series} periodos={d.periodos} alto={250} caida={false} />
            <p className="leyenda">{series.map((s) => <span key={s.t}><svg width="26" height="8" aria-hidden="true"><path d="M0 4H26" stroke={s.color} strokeWidth={s.g + 0.6} strokeDasharray={s.d} /></svg>{s.t}</span>)}</p>
            <Tabla clave={(r) => r.k} filas={f.comparacion || []} cols={[["k", "Años", (r) => <>{TR[r.k][0]}<small>{TR[r.k][1]}</small></>], ["a", "Por cada $1, original", (r) => num(r.original.pf, 2)], ["b", "Por cada $1, final", (r) => <b>{num(r.final.pf, 2)}</b>], ["c", "Ganado, original", (r) => usd(r.original.neto, { signo: true })], ["d", "Ganado, final", (r) => <b>{usd(r.final.neto, { signo: true })}</b>], ["e", "Peor caída, original", (r) => usd(r.original.dd)], ["g", "Peor caída, final", (r) => <b>{usd(r.final.dd)}</b>]]} />
          </Bloque>
          <Bloque t="La versión final">
            <Pares filas={[["Examen", `${pasan} de ${ps.length}`], [<Palabra key="m" k="meseta" />, num(f.meseta, 2), `${f.vecinas_pos} % de las vecinas ganan`], [<Palabra key="s" k="suerte" />, num(f.sharpe_deflactado, 2), `contando ${num(f.ensayos_contados)} ensayos; se pide 0.95`], [<Palabra key="p" k="pbo" />, f.pbo == null ? "—" : `${num(f.pbo * 100, 0)} %`]]} />
            <h3>Qué cambió</h3><ul className="lista">{(f.cambios || []).length ? f.cambios.map((c) => <li key={c}>{c.replace(/^./, (z) => z.toUpperCase())}</li>) : <li>Ningún cambio superó a la original.</li>}</ul>
            {f.reglas && <details><summary>Sus reglas completas</summary><div className="reglas"><section><h2>Cuándo</h2><ul><li>{f.reglas.horario}</li></ul></section><section><h2>Entra si</h2><ul>{f.reglas.entrada.map((r) => <li key={r}>{r}</li>)}</ul></section><section><h2>Sale así</h2><ul>{f.reglas.salida.map((r) => <li key={r}>{r}</li>)}</ul></section></div></details>}
          </Bloque>
        </>
      )}
    </>
  );
}

function Datos({ m, base }) {
  const c = m.config || {}, ia = c.ia || {}, k = m.mercado, on = ia.proveedor && ia.proveedor !== "ninguno";
  return (
    <>
      <Bloque t="Velas que usa" d={`De 1 minuto. El papel cuenta días completos: el último es el ${fecha(base.sesion)}, aunque haya velas más nuevas.`}>
        <Tabla clave={(d) => d.sym} filas={m.datos} cols={[["sym", "Mercado", (d) => <>{MERCADO[d.sym] || d.sym} <span>{d.sym}</span></>], ["hasta", "Hasta", (d) => fechaHora(d.hasta)], ["desde", "Desde", (d) => fechaHora(d.desde).split(" · ")[0]], ["filas", "Velas", (d) => num(d.filas)], ["ses", "Sesiones", (d) => num(d.sesiones)]]} />
        {k && <p className="sub">Último precio del {k.sym}: {num(k.precio, 2)} ({pct(k.cambio, 2, true)}), del {fechaHora(k.ts)} de Nueva York. No es en vivo.</p>}
      </Bloque>
      <Bloque t="Ajustes">
        <Pares filas={[
          ["Perfil", String(c.perfil || "").replace("_", " ")], ["Mercados", (c.datos?.simbolos || []).join(", ")], ["Velas que prueba", (c.busqueda?.tfs || []).join(", ")],
          [<Palabra key="j" k="juntas" />, `hasta ${num(c.diversidad?.correlacion_max, 2)}`, "si se parece más a otra, no entra"], ["Candidatas en papel", `hasta ${c.papel?.max_candidatas || c.max_activas}`],
          ["Inteligencia artificial", on ? `activa, ${ia.proveedor}` : "apagada", "solo comentaría el resumen, nunca decide; se cambia en minero.json"], ["Panel actualizado", hace(base.generado), `${fechaHora(base.generado.replace("T", " ").slice(0, 16))} UTC`],
        ]} />
      </Bloque>
    </>
  );
}
