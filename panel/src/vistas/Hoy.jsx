import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Testigo, topeDe } from "../ui/Testigo";
import { Sellos } from "../ui/Sellos";
import { Copiar, Estado } from "../ui/Pine";
import { Bloque } from "../ui/piezas";
import { GRUPOS, colorDe, MERCADO } from "../lib/etapas";
import { duracion, mercado, num, partesNombre, usd, textoDiag, fechaHora } from "../lib/fmt";

let perforado = false; // los testigos bajan solo la primera vez que abres el panel

const CIFRAS = ["Cero", "Una", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete", "Ocho", "Nueve"];
const cuantas = (n) => CIFRAS[n] || String(n);
function titular(g) {
  const p = [];
  if (g.escalar.length) p.push(`${cuantas(g.escalar.length)} ${g.escalar.length === 1 ? "puede" : "pueden"} subir de tamaño.`);
  p.push(g.micro.length ? `${cuantas(g.micro.length)} ${g.micro.length === 1 ? "puede" : "pueden"} ir con 1 micro.` : "Ninguna está lista para dinero real.");
  if (g.demo.length) p.push(`${g.demo.length} ${g.demo.length === 1 ? "espera" : "esperan"} tu demo.`);
  return p.join(" ");
}

/* Una línea: lo que le falta a esta estrategia para el paso siguiente */
export function leFalta(x) {
  if (x.g === "micro") return `Para subir el tamaño: ${Math.max(0, 90 - x.evo)} operaciones más en papel${x.px ? `, unos ${duracion(x.px)}` : ""}.`;
  if (x.g === "demo") return `Le faltan ${Math.max(0, x.d[1] - x.d[0])} sesiones y ${Math.max(0, x.d[3] - x.d[2])} operaciones en tu demo${x.px ? `, unas ${duracion(x.px)}` : ""}.`;
  if (x.g === "alerta") return `Lleva ${usd(x.dn.diagnostico_num?.acumulado, { signo: true })} y se esperaban ${usd(x.dn.diagnostico_num?.esperado, { signo: true })}.`;
  if (x.g === "papel") return `Le faltan ${Math.max(0, 30 - x.evo)} operaciones en papel${x.px ? `, ${duracion(x.px)} a su ritmo` : ""}.`;
  if (x.g === "escalar") return "Ya tiene todo lo que se le pedía.";
  if (x.g === "retirada") return "Ya no se sigue.";
  return "Sin papel ni demo todavía.";
}

function Caja({ grupos, anios, sel, setSel }) {
  const banda = useRef(null), rotulo = useRef(null), mas = useRef(null), selRef = useRef(sel);
  const nuevos = !perforado;
  useEffect(() => { perforado = true; }, []);
  selRef.current = sel;
  const max = useMemo(() => topeDe(grupos.flatMap((g) => g.xs)), [grupos]);
  // el rótulo se desliza hasta la columna que señalas; al soltar vuelve a la elegida
  const rotular = (x) => {
    const b = banda.current, r = rotulo.current, c = b?.querySelector(`[data-n="${x.n}"]`);
    if (!c) return;
    r.textContent = partesNombre(x.n).titulo;
    const cx = c.offsetLeft + c.offsetWidth / 2, rw = r.offsetWidth;
    r.style.transform = `translateX(${Math.max(0, Math.min(b.scrollWidth - rw, cx - rw / 2))}px)`;
  };
  useLayoutEffect(() => { rotular(sel); }, [sel]);
  useEffect(() => {
    const b = banda.current;
    let pide = 0;
    const contar = () => {
      pide = 0;
      const fin = b.scrollLeft + b.clientWidth;
      const n = [...b.querySelectorAll(".col")].filter((c) => c.offsetLeft + c.offsetWidth / 2 > fin).length;
      mas.current.hidden = !n; mas.current.textContent = `${n} más →`;
    };
    const f = () => { pide ||= requestAnimationFrame(contar); };
    contar(); b.addEventListener("scroll", f, { passive: true });
    const ro = new ResizeObserver(() => { f(); rotular(selRef.current); }); ro.observe(b);
    document.fonts?.ready.then(() => rotular(selRef.current));
    return () => { b.removeEventListener("scroll", f); ro.disconnect(); cancelAnimationFrame(pide); };
  }, []);
  const de = (e) => { const c = e.target.closest?.(".col"); return c && grupos.flatMap((g) => g.xs).find((x) => x.n === c.dataset.n); };
  let i = 0;
  return (
    <div className="caja">
      <div className="anios" aria-hidden="true">{anios.map((a) => <i key={a}>{a}</i>)}</div>
      <div className="banda" ref={banda} onPointerOver={(e) => { const x = e.pointerType === "mouse" && de(e); if (x) rotular(x); }} onPointerLeave={() => rotular(sel)}
        onClick={(e) => { const x = de(e); if (x) setSel(x); }}>
        <div className="cols">
          {grupos.map((g) => (
            <div key={g.k} className="grupo"><h3>{g.corto} <b>{g.xs.length}</b></h3>
              <div>{g.xs.map((x) => (
                <button key={x.n} data-n={x.n} className={`col ${x.n === sel.n ? "on" : ""}`} aria-pressed={x.n === sel.n} aria-label={`${x.t}, ${g.corto}`} onFocus={() => rotular(x)}>
                  <span className={nuevos ? "baja" : ""} style={nuevos ? { animationDelay: `${Math.min(i++, 26) * 16}ms` } : undefined}><Testigo x={x} max={max} /></span>
                </button>))}
              </div>
            </div>
          ))}
        </div>
        <span className="rotulo" ref={rotulo} />
      </div>
      <button ref={mas} className="mas" hidden onClick={() => banda.current.scrollBy({ left: banda.current.clientWidth * 0.8, behavior: "smooth" })} />
    </div>
  );
}

const Leyenda = ({ mercados }) => (
  <p className="leyenda">
    <span>Cada columna es una estrategia y cada capa un año: más ancha, más dinero.</span>
    {mercados.map((m) => <span key={m}><i style={{ background: colorDe(m) }} />{MERCADO[m] || m}</span>)}
    <span><i className="pierde" />Año que perdió</span>
  </p>
);

export default function Hoy({ base, ir }) {
  const g = useMemo(() => {
    const o = Object.fromEntries(GRUPOS.map((x) => [x.k, base.lista.filter((e) => e.g === x.k)]));
    ["demo", "papel", "micro"].forEach((k) => o[k].sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)));
    return o;
  }, [base]);
  const grupos = useMemo(() => GRUPOS.filter((x) => x.k !== "guardada" && x.k !== "retirada" && g[x.k].length).map((x) => ({ ...x, xs: g[x.k] })), [g]);
  const [sel, setSel] = useState(() => grupos[0]?.xs[0]);
  const c = base.corrida;
  const p = sel && partesNombre(sel.n);
  return (
    <>
      <h1>{titular(g)}</h1>
      {sel && (
        <>
          <Caja grupos={grupos} anios={base.anios} sel={sel} setSel={setSel} />
          <section className="elegida" key={sel.n}>
            <button className="quien" onClick={() => ir(`estrategias/${sel.n}`)}>
              <Estado g={sel.g} />
              <b>{p.titulo}</b><small>{p.detalle ? `${p.detalle} · ` : ""}{mercado(sel)}</small>
            </button>
            <div className="medio"><Sellos se={sel.se} tam={34} /><p>{leFalta(sel)}{sel.ops > 0 && sel.g !== "alerta" && <> En papel lleva {usd(sel.pap, { signo: true })} en {num(sel.ops)} {sel.ops === 1 ? "operación" : "operaciones"}.</>}</p></div>
            <div className="hacer"><Copiar x={sel} pronto /><button className="boton sec" onClick={() => ir(`estrategias/${sel.n}`)}>Ver ficha</button></div>
          </section>
          <Leyenda mercados={[...new Set(grupos.flatMap((x) => x.xs.map((e) => e.s)))]} />
        </>
      )}

      {g.alerta.map((x) => (
        <section key={x.n} className="alerta-hoy">
          <h2>No operes {x.t}</h2>
          <p>{textoDiag(x.dn)}</p>
          <button className="enlace" onClick={() => ir(`estrategias/${x.n}`)}>Ver qué pasó</button>
        </section>
      ))}

      {g.demo.length > 0 && (
        <Bloque t={`Empieza la demo por ${partesNombre(g.demo[0].n).titulo}`} d="Es la más rápida. Cada una pide 10 sesiones y 5 operaciones que cuadren con el minero: manda tus operaciones por el chat y él las compara.">
          <div className="filas dos">{g.demo.map((x) => <FilaDemo key={x.n} x={x} max={topeDe(g.demo)} ir={ir} />)}</div>
        </Bloque>
      )}

      {c && <p className="ultima">Última corrida: {fechaHora(c.inicio)} UTC, {c.modo === "mediodia" ? "de mediodía" : "completa"}. <button className="enlace" onClick={() => ir("minero")}>Qué hizo</button></p>}
    </>
  );
}

function FilaDemo({ x, max, ir }) {
  const p = partesNombre(x.n);
  return (
    <div className="fila">
      <button className="abre" onClick={() => ir(`estrategias/${x.n}`)}>
        <Testigo x={x} max={max} w={32} h={4} hueco={0.6} />
        <span className="nom"><b>{p.titulo}</b><small>{p.detalle ? `${p.detalle} · ` : ""}{mercado(x)}</small></span>
        <span className="dato"><b>{x.px ? duracion(x.px) : "ya"}</b><small>{x.d[0]} de {x.d[1]} sesiones</small></span>
      </button>
      <Copiar x={x} corto sec />
    </div>
  );
}
