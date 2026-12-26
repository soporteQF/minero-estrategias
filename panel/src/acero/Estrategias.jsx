import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { pedir, useDatos } from "../lib/datos";
import { GRUPOS, MERCADO, grupoDe } from "../lib/etapas";
import { manejo, mercado, num, partesNombre, programa, usd } from "../lib/fmt";
import { Elegir, Mas } from "../ui/piezas";
import { Curvas, altoPantalla } from "./Curvas";
import { Figura, Lista } from "./piezas";

const MODOS = [["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"], ["todas", "Ver todas"]];
const DICE = {
  real: ["¿Cuál rinde más con tu dinero?", "Lo que rinde al año sobre el capital que pide cada micro, para que un año malo no baje más del 20 % de la cuenta."],
  evaluacion: ["¿Cuál pasa más evaluaciones?", "De cada 100 evaluaciones de 50K: en verde las que pasa, en rojo las que quema. Lo que falta para llenar la barra no llegó a tiempo."],
  fondeada: ["¿Cuál cobra más ya fondeada?", "Lo que cobraría en promedio por cada cuenta de 50K, sin quemar más de la mitad en los años anteriores."],
  todas: ["Todas las que aprobaron", "Las que sigue el minero, con su etapa, y las guardadas, que solo aprobaron el examen."],
};
const sinTildes = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); // buscar "maximo" encuentra "Máximo"
// +10 % por cada mercado parecido donde también aguanta y hasta +10 % a las que operan más seguido
const orden = (x, u, p) => p * (1 + 0.1 * x.h.filter((h) => h[1]).length) * (1 + (0.1 * Math.min(u.o || 0, 5)) / 5);
// se conserva al ir a una ficha y volver
let memoria = { modo: "real", mk: "todos", regla: "mejor", rep: true, q: "", ver: {} };

export default function Estrategias({ base }) {
  const [e, setE] = useState(memoria), pon = (x) => setE((a) => ({ ...a, ...x }));
  useEffect(() => { memoria = e; }, [e]);
  const [U, mal] = useDatos("usos.json"), q = useDeferredValue(sinTildes(e.q.trim())), todas = e.modo === "todas";
  const mercados = useMemo(() => [...new Set(base.lista.map((x) => x.s))], [base]);
  const xs = useMemo(() => base.lista.filter((x) => (e.mk === "todos" || x.s === e.mk) && (!q || sinTildes(`${x.t} ${x.n} ${x.s} ${x.f || ""}`).includes(q))), [base, e.mk, q]);
  const filas = useMemo(() => {
    if (!U || todas) return [];
    const k = e.modo === "evaluacion" ? 1 : 2, ir = U.firmas.findIndex((f) => f.regla === e.regla), o = [];
    xs.forEach((x) => {
      const u = U.usos[x.n];
      if (!u) return;
      if (e.modo === "real") { if (u.r?.puntaje != null) o.push({ x, u, p: u.r.puntaje }); return; }
      let f = null;
      u.f.forEach((y) => { if (y[k] && (e.regla === "mejor" ? (y[k][0] ?? -1) > (f?.[k][0] ?? -1) : y[0] === ir)) f = y; });
      if (f && f[k][0] != null) o.push({ x, u, p: f[k][0], f: U.firmas[f[0]], d: f[k] });
    });
    o.forEach((r) => { r.o = orden(r.x, r.u, r.p); });
    o.sort((a, b) => b.o - a.o);
    const ya = new Set();
    return e.rep ? o.filter((r) => !ya.has(r.x.f) && ya.add(r.x.f)) : o;
  }, [xs, U, e.modo, e.regla, e.rep, todas]);
  // solo las que sigue el minero tienen la curva de cada día
  const tres = useMemo(() => filas.filter((r) => r.x.g !== "guardada" && r.x.g !== "retirada").slice(0, 3).map((r) => r.x.n), [filas]);
  const [t, d] = DICE[e.modo], ver = e.ver[e.modo] || 12;
  return (
    <main className="lugar">
      <header><h1>{t}</h1><Elegir etiqueta="Para qué la quieres" valor={e.modo} onChange={(modo) => pon({ modo })} opciones={MODOS} /></header>
      {!todas && tres.length > 1 && <Curvas base={base} juntas={tres} alto={altoPantalla()} titulo={`¿Cómo han ganado las ${tres.length} mejores en papel o demo?`} />}
      <section className="ranking">
        <p className="resumen">{d}{!todas && " Con datos de 2024 en adelante, que nunca se usaron para elegir."}</p>
        <div className="mandos">
          <input type="search" placeholder="Buscar por nombre" aria-label="Buscar por nombre" value={e.q} onChange={(ev) => pon({ q: ev.target.value })} />
          <select aria-label="Mercado" value={e.mk} onChange={(ev) => pon({ mk: ev.target.value })}>
            <option value="todos">Todos los mercados</option>
            {mercados.map((m) => <option key={m} value={m}>{MERCADO[m] || m} ({base.lista.filter((x) => x.s === m).length})</option>)}
          </select>
          {U && (e.modo === "evaluacion" || e.modo === "fondeada") && (
            <select aria-label="Firma" value={e.regla} onChange={(ev) => pon({ regla: ev.target.value })}>
              <option value="mejor">La mejor firma para cada una</option>
              {U.firmas.map((f) => <option key={f.regla} value={f.regla}>{f.firma} {programa(f)}{f.mercado === "cfd" ? " (CFD)" : ""}</option>)}
            </select>)}
          {!todas && <label className="casilla"><input type="checkbox" checked={e.rep} onChange={(z) => pon({ rep: z.target.checked })} />Sin repetir las que se mueven igual</label>}
        </div>
        {!todas && (mal ? <p>No se pudieron cargar los puntajes. Recarga la página.</p> : !U ? <div className="espera" /> : !filas.length ? <p>Ninguna tiene puntaje con esos filtros.</p> : (
          <>
            <ol className="puestos">{filas.slice(0, ver).map((r, i) => <Puesto key={r.x.n} r={r} i={i} modo={e.modo} tope={Math.max(...filas.map((f) => (e.modo === "real" ? f.p : f.d[1])))} />)}</ol>
            <Mas total={filas.length} visibles={ver} paso={20} ver={(n) => pon({ ver: { ...e.ver, [e.modo]: n } })} />
            <p className="sub">Suben un poco en el orden las que también aguantan en mercados parecidos y las que operan más seguido, porque se confirman antes.</p>
          </>))}
      </section>
      {todas && <Todas xs={xs} e={e} pon={pon} />}
    </main>
  );
}

function Puesto({ r, i, modo, tope }) {
  const { x, u, d, f } = r, p = partesNombre(x.n), h = x.h.filter((q) => q[1]).map((q) => MERCADO[q[0]] || q[0]).join(" y ");
  const [v, t, ancho, dice] = modo === "real" ? [`${num(r.p, 1)} %`, "al año", r.p / tope, `Pide ${usd(u.r.capital_por_micro)} y gana ${usd(u.r.anual_por_micro_ciego)} al año. Su peor caída, ${usd(u.r.dd_ciego_por_micro)}.`]
    : modo === "evaluacion" ? [`${num(d[1], 0)} de 100`, `en ${num(d[2], 0)} sesiones`, d[1] / 100, `En ${f.firma} ${programa(f)}${f.mercado === "cfd" ? " (CFD)" : ""}, con ${manejo(d[4])}. Quema ${num(d[3], 0)}.`]
    : [usd(d[1]), "por cuenta", d[1] / tope, `En ${f.firma} ${programa(f)}${f.mercado === "cfd" ? " (CFD)" : ""}, con ${manejo(d[4])}. Cobran ${num(d[2], 0)} de 100 y se queman ${num(d[3], 0)}.`];
  return (
    <li><a href={`#estrategias/${x.n}${modo === "real" ? "" : "/cuentas"}`} onPointerEnter={() => pedir(`e/${x.n}.json`).catch(() => {})}>
      <em>{i + 1}</em><Figura x={x} />
      <span className="nom"><b>{p.titulo}</b><small>{p.detalle ? `${p.detalle}, ` : ""}{mercado(x)}. {grupoDe(x.g).corto}{h ? `, también aguanta en ${h}` : ""}</small></span>
      <span className="mide"><i className="ranura"><u style={{ transform: `scaleX(${Math.max(0.01, ancho)})` }} />{modo === "evaluacion" && <u className="q" style={{ transform: `scaleX(${d[3] / 100})` }} />}</i><small>{dice}</small></span>
      <strong>{v}<small>{t}</small></strong>
    </a></li>
  );
}

function Todas({ xs, e, pon }) {
  const grupos = GRUPOS.map((g) => ({ ...g, xs: xs.filter((x) => x.g === g.k).sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9) || (b.y3?.[2] || 0) - (a.y3?.[2] || 0)) })).filter((g) => g.xs.length);
  if (!grupos.length) return <p className="nada">No hay ninguna con esos filtros.</p>;
  return <div className="todas">{grupos.map((g) => { const ver = e.ver[g.k] || 18; return (
    <section key={g.k}><div><h2>{g.t} <span>{g.xs.length}</span></h2><p>{g.d}</p></div>
      <div><Lista xs={g.xs.slice(0, ver)} /><Mas total={g.xs.length} visibles={ver} paso={24} ver={(n) => pon({ ver: { ...e.ver, [g.k]: n } })} /></div>
    </section>); })}</div>;
}
