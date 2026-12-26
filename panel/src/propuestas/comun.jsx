import { useEffect, useMemo, useState } from "react";
import { GRUPOS, grupoDe } from "../lib/etapas";
import { mercado, partesNombre, textoDiag, duracion, usd, horaLima, MESES_CORTOS } from "../lib/fmt";
import { Copiar } from "../ui/Pine";
import { leFalta, titular } from "../vistas/Hoy";

export const RANGOS = [["todo", "Todo", 0], ["3a", "3 años", 36], ["1a", "1 año", 12]];
export const mes = (q) => `${MESES_CORTOS[(q % 100) - 1]} ${Math.floor(q / 100)}`;
export const quieto = () => matchMedia("(prefers-reduced-motion:reduce)").matches;
export const cel = () => innerWidth < 820;

/* Lo que comparten las tres: las estrategias por etapa, la elegida y su curva por meses */
export function useHoy(base, M) {
  const grupos = useMemo(() => GRUPOS.filter((g) => !["guardada", "retirada"].includes(g.k)).map((g) => ({ ...g, xs: base.lista.filter((x) => x.g === g.k && M.e[x.n]).sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)) })).filter((g) => g.xs.length), [base, M]);
  const [sel, setSel] = useState(grupos[0].xs[0]);
  const [ran, setRan] = useState("todo");
  const c = useMemo(() => serie(M, sel.n, ran), [M, sel, ran]);
  const por = (k) => grupos.find((g) => g.k === k)?.xs || [];
  const titulo = titular({ escalar: por("escalar"), micro: por("micro"), demo: por("demo") }).replace(/1 micro/, "1\u00a0micro").replace(/tu demo/, "tu\u00a0demo").replaceAll(". ", ".\n");
  return { grupos, sel, setSel, ran, setRan, c, titulo, alertas: por("alerta"), demo: por("demo"), base, M };
}
/* velas mensuales de la curva: [abre, cierra, máximo, mínimo], desde cero al inicio del periodo */
export function serie(M, n, ran) {
  const t = M.e[n], k = RANGOS.find((r) => r[0] === ran)[2], i0 = k ? Math.max(0, t.length - k) : 0, b = i0 ? t[i0 - 1][0] : 0;
  let a = 0;
  const v = t.slice(i0).map(([c, h, l]) => { const o = [a, c - b, Math.max(h - b, a), Math.min(l - b, a)]; a = c - b; return o; });
  const alto = Math.max(...v.map((q) => q[2])), bajo = Math.min(0, ...v.map((q) => q[3]));
  return { v, m: M.m.slice(i0), alto, bajo, fin: v.at(-1)[1], ciego: M.ciego - i0 };
}
export function pasos(lo, hi, n) {
  const p = 10 ** Math.floor(Math.log10((hi - lo) / n)), r = (hi - lo) / n / p, s = p * (r >= 7 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1), o = [];
  for (let v = Math.ceil(lo / s) * s; v <= hi; v += s) o.push(v);
  return o;
}
export const miles = (v) => (v ? `$${Math.round(v / 100) / 10} k`.replace(".0", "") : "$0");
export const desde = (ran, c) => (ran === "todo" ? `simulado desde ${Math.floor(c.m[0] / 100)}, con 1 micro` : `simulado en ${ran === "1a" ? "el último año" : "los últimos 3 años"}, con 1 micro`);

export const Nav = () => <nav className="nav"><a href="#hoy" className="si">Hoy</a><a href="#estrategias">Estrategias</a><a href="#carteras">Carteras</a><a href="#minero">Minero</a></nav>;
export const Periodo = ({ h }) => <div className="periodo" role="group" aria-label="Periodo">{RANGOS.map(([k, t]) => <button key={k} aria-pressed={h.ran === k} onClick={() => h.setRan(k)}>{t}</button>)}</div>;
export const Hacer = ({ x }) => <div className="hacer"><Copiar x={x} pronto /><a className="ficha" href={`#estrategias/${x.n}`}>Ver ficha</a></div>;
export const Nombre = ({ x }) => { const p = partesNombre(x.n); return <div className="nombre"><h2>{p.titulo}</h2><p>{grupoDe(x.g).sello} · {p.detalle ? `${p.detalle} · ` : ""}{mercado(x)}</p></div>; };
const corto = (x) => (x.g === "demo" ? duracion(x.px) : x.ops ? usd(x.pap, { signo: true }) : "sin operar");
export const Lista = ({ h, dibujo }) => (
  <div className="lista">{h.grupos.map((g) => <section key={g.k} className={`et-${g.k}`}><h3>{g.t} <span>{g.xs.length}</span></h3>
    <ul>{g.xs.map((x) => { const p = partesNombre(x.n); return <li key={x.n}><button aria-pressed={x === h.sel} onClick={() => { h.setSel(x); scrollTo({ top: 0, behavior: quieto() ? "auto" : "smooth" }); }}>{dibujo?.(x)}<b>{p.titulo}</b><small>{p.detalle ? p.detalle : mercado(x)}</small><i>{corto(x)}</i></button></li>; })}</ul></section>)}</div>
);
export const Avisos = ({ h }) => (
  <div className="avisos">
    {h.alertas.map((x) => <section key={x.n} className="no"><h3>No operes {partesNombre(x.n).titulo}</h3><p>{textoDiag(x.dn)}</p><a href={`#estrategias/${x.n}`}>Ver qué pasó</a></section>)}
    {h.demo[0] && <section><h3>Empieza tu demo por {partesNombre(h.demo[0].n).titulo}</h3><p>Es la que antes se confirma. Pide 10 sesiones y 5 operaciones que cuadren con el minero: mándalas por el chat y él las compara.</p></section>}
    <p className="pie">Última corrida: {horaLima(h.base.corrida.inicio)}. Todos los resultados son simulados, con 1 micro y costos. No son operaciones reales ni una promesa.</p>
  </div>
);
export { leFalta };

/* Lienzo que se dibuja solo cuando hace falta: pide() programa un cuadro */
export function reloj(pinta) {
  let id = 0, vivo = true;
  const paso = (t) => { id = 0; if (vivo && pinta(t)) pide(); };
  const pide = () => { if (!id && vivo) id = requestAnimationFrame(paso); };
  return { pide, para: () => { vivo = false; cancelAnimationFrame(id); } };
}
export function useTam(ref) {
  const [t, setT] = useState(null);
  useEffect(() => { const o = new ResizeObserver(([e]) => { const { width: w, height: h } = e.contentRect; setT((a) => (a && a.w === w && a.h === h ? a : { w, h })); }); o.observe(ref.current); return () => o.disconnect(); }, [ref]);
  return t;
}
