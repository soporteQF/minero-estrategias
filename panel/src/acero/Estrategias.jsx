import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { pedir, useDatos } from "../lib/datos";
import { GRUPOS, MERCADO, aLaVista, grupoDe } from "../lib/etapas";
import { manejo, mercado, num, partesNombre, programa, usd } from "../lib/fmt";
import { Elegir, Mas } from "../ui/piezas";
import { Curvas, altoPantalla } from "./Curvas";
import { Figura, Lista } from "./piezas";

const MODOS = [["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"], ["archivo", "Archivo"]];
const DICE = {
  real: ["¿Cuál rinde más con tu dinero?", "Lo que rinde al año sobre el capital que pide cada micro, para que un año malo no baje más del 20 % de la cuenta."],
  evaluacion: ["¿Cuál pasa más evaluaciones?", "De cada 100 evaluaciones de 50K: en verde las que pasa, en rojo las que quema. Lo que falta para llenar la barra no llegó a tiempo. Las que tardan más de 20 sesiones bajan en el orden."],
  fondeada: ["¿Cuál cobra más ya fondeada?", "Lo que cobraría en promedio por cada cuenta de 50K, sin quemar más de la mitad en los años anteriores."],
  archivo: ["Lo que todavía no sirve", "No se borró nada. Cuando una se acerque a servir, pasa sola a la vista principal."],
};
const sinTildes = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); // buscar "maximo" encuentra "Máximo"
// se conserva al ir a una ficha y volver
let memoria = { modo: "real", mk: "todos", regla: "mejor", rep: true, arch: false, q: "", ver: {} };

export default function Estrategias({ base, archivo }) {
  const [e, setE] = useState(() => ({ ...memoria, modo: archivo ? "archivo" : memoria.modo })), pon = (x) => setE((a) => ({ ...a, ...x }));
  useEffect(() => { memoria = archivo ? { ...e, modo: memoria.modo } : e; }, [e, archivo]);
  const cambia = (modo) => { if (modo === "archivo") location.hash = "estrategias/archivo"; else if (archivo) { memoria = { ...e, modo }; location.hash = "estrategias"; } else pon({ modo }); };
  const [U, mal] = useDatos("usos.json"), q = useDeferredValue(sinTildes(e.q.trim())), todas = !!archivo;
  const mercados = useMemo(() => [...new Set(base.lista.map((x) => x.s))], [base]);
  // buscar por nombre mira siempre en todas, también en las archivadas
  const vistas = useMemo(() => base.lista.filter((x) => q || (todas ? !aLaVista(x) : e.arch || aLaVista(x))), [base, q, todas, e.arch]);
  const xs = useMemo(() => vistas.filter((x) => (e.mk === "todos" || x.s === e.mk) && (!q || sinTildes(`${x.t} ${x.n} ${x.s} ${x.f || ""}`).includes(q))), [vistas, e.mk, q]);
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
    o.sort((a, b) => b.p - a.p);
    const ya = new Set();
    return e.rep && e.arch ? o.filter((r) => !ya.has(r.x.f) && ya.add(r.x.f)) : o;
  }, [xs, U, e.modo, e.regla, e.rep, e.arch, todas]);
  // solo las que sigue el minero tienen la curva de cada día
  const tres = useMemo(() => filas.filter((r) => r.x.g !== "guardada" && r.x.g !== "retirada").slice(0, 3).map((r) => r.x.n), [filas]);
  const [t, d] = DICE[e.modo], ver = e.ver[e.modo] || 15;
  return (
    <main className="lugar">
      <header><h1>{t}</h1><Elegir etiqueta="Para qué la quieres" valor={e.modo} onChange={cambia} opciones={MODOS} /></header>
      {!todas && tres.length > 1 && <Curvas base={base} juntas={tres} alto={altoPantalla(true)} titulo={`¿Cómo han ganado las ${tres.length} mejores?`} />}
      <section className="ranking">
        <p className="resumen">{d}{!todas && " Con datos de 2024 en adelante, que nunca se usaron para elegir."}</p>
        <div className="mandos">
          <input type="search" placeholder="Buscar en todas" aria-label="Buscar por nombre" value={e.q} onChange={(ev) => pon({ q: ev.target.value })} />
          <select aria-label="Mercado" value={e.mk} onChange={(ev) => pon({ mk: ev.target.value })}>
            <option value="todos">Todos los mercados</option>
            {mercados.filter((m) => m === e.mk || vistas.some((x) => x.s === m)).map((m) => <option key={m} value={m}>{MERCADO[m] || m} ({vistas.filter((x) => x.s === m).length})</option>)}
          </select>
          {U && (e.modo === "evaluacion" || e.modo === "fondeada") && (
            <select aria-label="Firma" value={e.regla} onChange={(ev) => pon({ regla: ev.target.value })}>
              <option value="mejor">La mejor firma para cada una</option>
              {U.firmas.map((f) => <option key={f.regla} value={f.regla}>{f.firma} {programa(f)}{f.mercado === "cfd" ? " (CFD)" : ""}</option>)}
            </select>)}
          {!todas && <label className="casilla"><input type="checkbox" checked={e.arch} onChange={(z) => pon({ arch: z.target.checked })} />Incluir el archivo</label>}
          {!todas && e.arch && <label className="casilla"><input type="checkbox" checked={e.rep} onChange={(z) => pon({ rep: z.target.checked })} />Sin repetir las que se mueven igual</label>}
        </div>
        {!todas && (mal ? <p>No se pudieron cargar los puntajes. Recarga la página.</p> : !U ? <div className="espera" /> : !filas.length ? <p>Ninguna tiene puntaje con esos filtros.</p> : (
          <>
            <ol className="puestos">{filas.slice(0, ver).map((r, i) => <Puesto key={r.x.n} r={r} i={i} modo={e.modo} tope={Math.max(...filas.map((f) => (e.modo === "real" ? f.p : f.d[1])))} />)}</ol>
            <Mas total={filas.length} visibles={ver} paso={20} ver={(n) => pon({ ver: { ...e.ver, [e.modo]: n } })} />
          </>))}
      </section>
      {todas && <Todas xs={xs} e={e} pon={pon} />}
    </main>
  );
}

function Puesto({ r, i, modo, tope }) {
  const { x, u, d, f } = r, p = partesNombre(x.n), h = x.h.filter((q) => q[1]).map((q) => MERCADO[q[0]] || q[0]).join(" y ");
  const [v, t, ancho, dice] = modo === "real" ? [`${num(r.p, 1)} %`, "al año", r.p / tope, <>Pide {usd(u.r.capital_por_micro)} y gana {usd(u.r.anual_por_micro_ciego)} al año. Su peor caída, <span className="nb">{usd(u.r.dd_ciego_por_micro)}.</span></>]
    : modo === "evaluacion" ? [`${num(d[1], 0)} de 100`, `en ${num(d[2], 0)} sesiones`, d[1] / 100, `En ${f.firma} ${programa(f)}${f.mercado === "cfd" ? " (CFD)" : ""}, con ${manejo(d[4])}. Quema ${num(d[3], 0)}.`]
    : [usd(d[1]), "por cuenta", d[1] / tope, `En ${f.firma} ${programa(f)}${f.mercado === "cfd" ? " (CFD)" : ""}, con ${manejo(d[4])}. Cobran ${num(d[2], 0)} de 100 y se queman ${num(d[3], 0)}.`];
  return (
    <li><a href={`#estrategias/${x.n}${modo === "real" ? "" : "/cuentas"}`} onPointerEnter={() => pedir(`e/${x.n}.json`).catch(() => {})}>
      <em>{i + 1}</em>{x.g === "guardada" ? <span className="hueco" /> : <Figura x={x} />}
      <span className="nom"><b>{p.titulo}</b><small>{p.detalle ? `${p.detalle}, ` : ""}{mercado(x)}. {{ guardada: "Guardada", retirada: "Retirada" }[x.g] || grupoDe(x.g).corto}{h ? `, también aguanta en ${h}` : ""}</small></span>
      <span className="mide"><i className="ranura"><u style={{ transform: `scaleX(${Math.max(0.01, ancho)})` }} />{modo === "evaluacion" && <u className="q" style={{ transform: `scaleX(${d[3] / 100})` }} />}</i><small>{dice}</small></span>
      <strong>{v}<small>{t}</small></strong>
    </a></li>
  );
}

function Todas({ xs, e, pon }) {
  const grupos = GRUPOS.map((g) => ({ ...g, xs: xs.filter((x) => x.g === g.k).sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9) || (b.y3?.[2] || 0) - (a.y3?.[2] || 0)) })).filter((g) => g.xs.length);
  if (!grupos.length) return <p className="nada">No hay ninguna con esos filtros.</p>;
  return <div className="todas">{grupos.map((g) => { const ver = e.ver[g.k] || 9; return (
    <section key={g.k}><div><h2>{g.t} <span>{g.xs.length}</span></h2><p>{g.d}</p></div>
      <div><Lista xs={g.xs.slice(0, ver)} /><Mas total={g.xs.length} visibles={ver} paso={24} ver={(n) => pon({ ver: { ...e.ver, [g.k]: n } })} /></div>
    </section>); })}</div>;
}
