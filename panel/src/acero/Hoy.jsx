import { useEffect, useMemo, useState } from "react";
import { pedir } from "../lib/datos";
import { GRUPOS, aLaVista, grupoDe } from "../lib/etapas";
import { horaLima, mercado, partesNombre, textoDiag } from "../lib/fmt";
import { titular } from "../lib/lee";
import { quieto } from "../lib/motor";
import { Copiar } from "../ui/Pine";
import { Curvas, altoPantalla } from "./Curvas";
import { Lista, Pasos } from "./piezas";

const baja = (n) => pedir(`e/${n}.json`).catch(() => {});

export default function Hoy({ base }) {
  const vista = useMemo(() => { const v = base.lista.filter(aLaVista); return v.length ? v : base.lista.filter((x) => x.g === "papel"); }, [base]); // sin ninguna cerca, se ven las que están en pruebas
  const grupos = useMemo(() => GRUPOS.map((g) => ({ ...g, xs: vista.filter((x) => x.g === g.k).sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)) })).filter((g) => g.xs.length), [vista]);
  const [sel, setSel] = useState(grupos[0].xs[0]);
  useEffect(() => { grupos[0].xs.concat(grupos[1]?.xs.slice(0, 2) || []).forEach((x) => baja(x.n)); }, [grupos]);
  const por = (k) => grupos.find((g) => g.k === k)?.xs || [], p = partesNombre(sel.n), demo = por("demo")[0], otras = base.lista.length - vista.length;
  const chico = innerWidth < 820, acciones = <div className="hacer"><Copiar x={sel} pronto /><a href={`#estrategias/${sel.n}`}>Ver cómo opera</a></div>;
  const elige = (x) => { setSel(x); scrollTo({ top: 0, behavior: quieto() ? "auto" : "smooth" }); };
  return (
    <main className="hoy">
      <header><h1>{titular({ escalar: por("escalar"), micro: por("micro"), demo: por("demo") }).replace(/1 micro/, "1\u00a0micro").replace(/tu demo/, "tu\u00a0demo").replaceAll(". ", ".\n")}</h1>{!chico && acciones}</header>
      <Curvas base={base} x={sel} alto={altoPantalla()} titulo={`¿Cuánto habría ganado ${p.titulo}?`} />
      <section className="mirando">
        <div className="quien"><h2>{grupoDe(sel.g).sello}</h2><p>{p.titulo}, {p.detalle ? `${p.detalle}, ` : ""}{mercado(sel)}</p>{chico && acciones}</div>
        <Pasos x={sel} />
      </section>
      <div className="todas">
        {grupos.map((g) => (
          <section key={g.k}><h2>{g.t}</h2>
            <Lista xs={g.xs} sel={sel} elige={elige} />
          </section>))}
        {otras > 0 && <p className="al-archivo">Las otras {otras} siguen en pruebas o no convencen todavía. <a href="#estrategias/archivo">Ver el archivo</a></p>}
      </div>
      <footer>
        {por("alerta").map((x) => <section key={x.n} className="no"><h2>No operes {partesNombre(x.n).titulo}</h2><p>{textoDiag(x.dn)}</p><a href={`#estrategias/${x.n}`}>Ver qué pasó</a></section>)}
        {demo && <section><h2>Empieza tu demo por {partesNombre(demo.n).titulo}</h2><p>Es la que antes se confirma. Pide 10 sesiones y 5 operaciones que cuadren con el minero: mándalas por el chat y él las compara.</p></section>}
        <p className="pie">Última corrida: {horaLima(base.corrida.inicio)}. Todos los resultados son simulados, con 1 micro y costos. No son operaciones reales ni una promesa.</p>
      </footer>
    </main>
  );
}
