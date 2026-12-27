import { useMemo } from "react";
import { partesNombre, usd } from "../lib/fmt";
import { aLaVista } from "../lib/etapas";
import { ORDEN, QUE, donde, titulo, useSeguidas } from "../lib/seguidas";
import Buscar from "./Buscar";
import { COLOR, Linea, Mini, Varias, movil } from "./Lineas";
import { Sello, signo } from "./Sellos";
import { PERIODOS, periodo } from "./periodo";

const mas = (v) => usd(v, { signo: true });
const ganados = (x) => x.y.filter((v) => v > 0).length;
const COLS = [["t", "Estrategia"], ["g", "Qué hacer"], ["", "Desde 2017"], ["an", "Gana al año"], ["dd", "Peor caída"], ["gan", "Años que ganó"], ["pap", "Lleva en papel"], ["cap", "Capital que pide"]];
// lo que no tiene dato va siempre al final
const VALOR = { t: (x) => x.t, g: (x) => -ORDEN.indexOf(x.g), an: (x) => x.an, dd: (x) => -x.dd, gan: ganados, pap: (x) => (x.v ? x.pap : null), cap: (x) => x.cap };
const ordena = (o, d) => (a, b) => { const p = VALOR[o](a), q = VALOR[o](b); return p == null || q == null ? (p == null) - (q == null) : (typeof p === "string" ? p.localeCompare(q) : p - q) * d; };
export const FILTRO = { g: "sirve", o: "an", d: -1, per: 0, mano: null };

export default function Estrategias({ base, buscar, f, pon }) {
  const [L, M, mal] = useSeguidas(base), n = L ? L.length : base.lista.filter((x) => x.g !== "guardada").length;
  const cabeza = (
    <div className="cab"><div><h1>Estrategias</h1><p>{buscar ? `Clasificadas según para qué las quieres, con buscador, mercado y firma. Incluye las ${base.lista.length - n} guardadas.` : "Cifras con 1 micro. «Gana al año» usa solo datos de 2024 en adelante, que el minero no vio al diseñarlas."}</p></div>
      <div className="sg"><a href="#estrategias" aria-current={buscar ? undefined : "page"}>En seguimiento {n}</a><a href="#estrategias/buscar" aria-current={buscar ? "page" : undefined}>Buscar entre las {base.lista.length}</a></div></div>
  );
  if (buscar) return <>{cabeza}<div className="mod"><Buscar base={base} /></div></>;
  if (!L) return <>{cabeza}{mal ? <p className="nada">No se pudieron cargar las estrategias. Recarga la página.</p> : <div className="espera" />}</>;
  return <>{cabeza}<Seguimiento L={L} M={M} f={f} pon={pon} /></>;
}

function Seguimiento({ L, M, f, pon }) {
  const V = useMemo(() => L.filter(aLaVista), [L]), A = useMemo(() => L.filter((x) => !aLaVista(x)), [L]), cuantas = (g) => (g === "archivo" ? A : V.filter((x) => g === "sirve" || x.g === g)).length;
  const g = cuantas(f.g) ? f.g : V.length ? "sirve" : "archivo";
  const G = useMemo(() => (g === "archivo" ? A : V.filter((x) => g === "sirve" || x.g === g)), [V, A, g]);
  const xs = useMemo(() => [...G].sort(ordena(f.o, f.d)), [G, f.o, f.d]);
  // sin elegir a mano, la gráfica muestra las 3 que más ganan del grupo que se está viendo
  const sel = useMemo(() => f.mano || [...G].sort(ordena("an", -1)).slice(0, 3).map((x, c) => ({ n: x.n, c })), [f.mano, G]);
  const marca = (n) => {
    if (sel.some((q) => q.n === n)) return pon({ mano: sel.filter((q) => q.n !== n) });
    const q = sel.length > 3 ? sel.slice(1) : sel;
    pon({ mano: [...q, { n, c: [0, 1, 2, 3].find((c) => !q.some((z) => z.c === c)) }] });
  };
  const ordenar = (k) => pon({ o: k, d: f.o === k ? -f.d : k === "t" ? 1 : -1 });
  const P = useMemo(() => periodo(M, f.per), [M, f.per]);
  const S = useMemo(() => sel.map((q, i) => { const x = L.find((e) => e.n === q.n); return x && { x, v: P.corta(x.curva), c: COLOR[q.c], w: i ? 2 : 3.8, area: !i }; }).filter(Boolean), [sel, L, P]);
  return (
    <>
      <div className="cab fl"><div className="sg">{[...(V.length ? [["sirve", `Lo que sirve ${V.length}`]] : []), ...ORDEN.filter(cuantas).map((k) => [k, `${QUE[k][2]} ${cuantas(k)}`]), ...(A.length ? [["archivo", `Archivo ${A.length}`]] : [])].map(([k, t]) => <button key={k} aria-pressed={g === k} onClick={() => pon({ g: k, mano: null })}>{t}</button>)}</div></div>
      {g === "archivo" && <p className="s nota-a">Les falta más de dos meses o van peor de lo esperado. No las operes. Cuando una se acerque a servir, pasa sola a la vista principal.</p>}
      <section className="pn"><div className="t"><div><h2>Compara cuánto dinero acumularon</h2><p>{f.mano ? "Las que marcaste. Puedes comparar hasta 4 a la vez." : xs.length === 1 ? "La única de este grupo." : `Las ${Math.min(3, xs.length)} que más ganan al año${g === "sirve" ? "" : g === "archivo" ? " del archivo" : " de este grupo"}. Cámbialas con los círculos de la lista, hasta 4.`}</p></div><Periodo per={f.per} pon={(per) => pon({ per })} /></div>
        <div className="lin">{S.length ? S.map((s) => <span key={s.x.n} style={{ "--c": s.c }}><i />{s.x.t} <b>{mas(s.v.at(-1))}</b></span>) : <span className="s">Marca una estrategia para ver su línea.</span>}</div>
        <Linea etiqueta="Comparación de dinero acumulado" n={P.n} h={movil() ? 220 : 400} s={S} ejeX={P.ejeX} franja={P.franja} dice={(i) => <Varias t={P.mes(i)} filas={S.map((s) => [titulo(s.x), s.v[i], s.c])} />} /></section>
      <label className="ord pn">Ordenar por <select value={f.o} onChange={(e) => pon({ o: e.target.value, d: e.target.value === "t" ? 1 : -1 })}>{COLS.filter((c) => c[0]).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <section className="pn"><div className="tw"><table className="lt">
        <thead><tr>{COLS.map(([k, t], i) => <th key={t} className={i === 1 ? "l" : undefined} aria-sort={k && f.o === k ? (f.d < 0 ? "descending" : "ascending") : undefined}>{k ? <button onClick={() => ordenar(k)}>{t}{f.o === k ? (f.d < 0 ? " ↓" : " ↑") : ""}</button> : t}</th>)}</tr></thead>
        <tbody>{xs.map((x) => { const p = partesNombre(x.n), q = sel.find((z) => z.n === x.n), ir = `#estrategias/${x.n}`; return (
          <tr key={x.n} className="to" onClick={() => { location.hash = ir; }}>
            <td className="k k1"><div className="nm"><button className="cb" aria-pressed={!!q} style={q && { "--c": COLOR[q.c] }} aria-label={`Comparar ${x.t}`} onClick={(e) => { e.stopPropagation(); marca(x.n); }} /><div><a href={ir}><b>{p.titulo}</b></a><small>{p.detalle && <>{p.detalle}<br /></>}{donde(x)} · {QUE[x.g][2]}</small></div></div></td>
            <td className="l"><Sello g={x.g} /></td><td className="k k2"><Mini c={x.curva} /></td><td className="k k3"><b className={signo(x.an)}>{mas(x.an)}</b></td><td className="k k4"><b>{usd(-x.dd)}</b></td>
            <td>{ganados(x)} de {x.y.length}</td><td>{x.v ? <b className={signo(x.pap)}>{mas(x.pap)}</b> : <span className="s">Recién empieza</span>}</td><td>{usd(x.cap)}</td></tr>); })}</tbody></table></div></section>
    </>
  );
}

export const Periodo = ({ per, pon }) => <div className="sg" role="group" aria-label="Periodo">{PERIODOS.map(([t], i) => <button key={t} aria-pressed={per === i} onClick={() => pon(i)}>{t}</button>)}</div>;
