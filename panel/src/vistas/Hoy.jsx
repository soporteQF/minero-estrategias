import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { CurvaViva, Mini } from "../ui/Linea";
import { Sellos } from "../ui/Sellos";
import { Copiar, Estado } from "../ui/Pine";
import { Bloque } from "../ui/piezas";
import { GRUPOS } from "../lib/etapas";
import { pedir, useDatos } from "../lib/datos";
import { acento, desdeAqui, soltarOrigen, transicion } from "../lib/motor";
import { leFalta, titular } from "../lib/lee";
import { duracion, mercado, partesNombre, usd, textoDiag, horaLima } from "../lib/fmt";

/* Todas las que sigue el minero, por etapa: al tocar una cambia la curva */
function Vigilar({ grupos, sel, setSel }) {
  const caja = useRef(null), ultima = useRef(null);
  // la minicurva tocada crece hasta la grande; si sus datos tardan, cambia sin esperar
  const elegir = async (x, boton) => {
    if (x.n === sel.n) return;
    ultima.current = x.n;
    await Promise.race([pedir(`e/${x.n}.json`).catch(() => {}), new Promise((r) => setTimeout(r, 350))]);
    if (ultima.current !== x.n) return;
    desdeAqui(boton);
    transicion(() => { soltarOrigen(); setSel(x); }, "elige");
  };
  useEffect(() => { grupos[0]?.xs.slice(0, 3).forEach((x) => pedir(`e/${x.n}.json`).catch(() => {})); }, [grupos]);
  return (
    <div className="vigilar" ref={caja}><div className="vigilar-l">
      {grupos.map((g) => (
        <section key={g.k} className={`g-${g.k}`}><h3>{g.corto} <b>{g.xs.length}</b></h3>
          <div>{g.xs.map((x) => { const p = partesNombre(x.n); return (
            <button key={x.n} className={x.n === sel.n ? "on" : ""} aria-pressed={x.n === sel.n} onPointerEnter={() => pedir(`e/${x.n}.json`).catch(() => {})} onClick={(e) => elegir(x, e.currentTarget)}>
              <span><b>{p.titulo}</b><small>{pasoCorto(x)}</small></span><Mini x={x} />
            </button>); })}
          </div>
        </section>))}
    </div></div>
  );
}
const pasoCorto = (x) => (x.g === "demo" ? `demo: ${duracion(x.px)}` : x.ops ? `${usd(x.pap, { signo: true })} en papel` : "sin operar aún");

function Heroe({ x, ir }) {
  const [d, mal] = useDatos(`e/${x.n}.json`);
  const visto = useRef(null);
  if (d) visto.current = d; // mientras baja la nueva se queda la anterior
  const v = d || visto.current, s = v?.activa, p = partesNombre(x.n);
  return (
    <section className={`heroe ${d ? "" : "bajando"}`}>
      {s ? <CurvaViva key={s.nombre} fechas={v.fechas} equity={s.equity} periodos={v.periodos} papel={s.papel} alta={s.alta} alto={ALTO}
        cabeza={<div className="heroe-n"><b>{p.titulo}</b><Estado g={x.g} /><small>{p.detalle ? `${p.detalle} · ` : ""}{mercado(x)}</small></div>} />
        : <div className="viva" style={{ minHeight: ALTO + 96 }}>{mal && <p className="fallo">No se pudo cargar esta curva.</p>}</div>}
      <div className="heroe-p">
        <Sellos se={x.se} tam={32} />
        <p>{leFalta(x)}</p>
        <div className="hacer"><Copiar x={x} pronto /><button className="boton sec" onClick={() => ir(`estrategias/${x.n}`)}>Ver ficha</button></div>
      </div>
    </section>
  );
}
const ALTO = typeof innerWidth === "number" && innerWidth < 900 ? 262 : 420;

export default function Hoy({ base, ir }) {
  const g = useMemo(() => {
    const o = Object.fromEntries(GRUPOS.map((x) => [x.k, base.lista.filter((e) => e.g === x.k)]));
    ["demo", "papel", "micro"].forEach((k) => o[k].sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)));
    return o;
  }, [base]);
  const grupos = useMemo(() => GRUPOS.filter((x) => x.k !== "guardada" && x.k !== "retirada" && g[x.k].length).map((x) => ({ ...x, xs: g[x.k] })), [g]);
  const [sel, setSel] = useState(() => grupos[0]?.xs[0]);
  useLayoutEffect(() => { acento(sel?.g || "micro"); }, [sel]);
  const c = base.corrida;
  return (
    <>
      <h1>{titular(g)}</h1>
      {sel && <div className="mesa"><Heroe x={sel} ir={ir} /><Vigilar grupos={grupos} sel={sel} setSel={setSel} /></div>}

      {g.alerta.map((x) => (
        <section key={x.n} className="alerta-hoy">
          <h2>No operes {x.t}</h2>
          <p>{textoDiag(x.dn)}</p>
          <button className="enlace" onClick={() => ir(`estrategias/${x.n}`)}>Ver qué pasó</button>
        </section>
      ))}

      {g.demo.length > 0 && <Bloque t={`Empieza tu demo por ${partesNombre(g.demo[0].n).titulo}`} d="Es la que antes se confirma. Cada una pide 10 sesiones y 5 operaciones que cuadren con el minero: manda tus operaciones por el chat y él las compara." />}

      {c && <p className="ultima">Última corrida: {horaLima(c.inicio)}, {c.modo === "mediodia" ? "de mediodía" : "completa"}. <button className="enlace" onClick={() => ir("minero")}>Qué hizo</button></p>}
    </>
  );
}
