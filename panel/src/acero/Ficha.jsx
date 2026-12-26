import { useDatos } from "../lib/datos";
import { grupoDe } from "../lib/etapas";
import { mercado, partesNombre } from "../lib/fmt";
import { diceCurva, dicePapel } from "../lib/lee";
import { Diagrama, hayDiagrama } from "../ui/Diagrama";
import { Evaluacion } from "../ui/Evaluacion";
import { Copiar, PasosTV, Permiso } from "../ui/Pine";
import { Curvas, altoPantalla } from "./Curvas";
import { Canal, Pasos } from "./piezas";

const MAS = [["reglas", "Todas sus reglas"], ["resultados", "Resultados por año y por hora"], ["cuentas", "Qué cuenta le conviene"], ["pruebas", "Las pruebas que pasó"], ["operaciones", "Sus últimas operaciones"]];

export default function Ficha({ base, x }) {
  const [d, mal] = useDatos(`e/${x.n}.json`), s = d?.activa, p = partesNombre(x.n), ir = (q) => { location.hash = `estrategias/${x.n}/${q}`; }, chico = innerWidth < 640;
  return (
    <main className="una">
      <header>
        <a className="volver" href="#hoy">← Hoy</a>
        <h1>{p.titulo}</h1>
        <div className="permite"><b>{grupoDe(x.g).sello}</b><Permiso g={x.g} /><p>{p.detalle ? `${p.detalle.replace(/^./, (c) => c.toUpperCase())}, ` : ""}{mercado(x)}.</p></div>
        <div className="hacer"><Copiar x={x} pronto /><button onClick={() => document.getElementById("tv")?.scrollIntoView({ behavior: "smooth" })}>Cómo ponerlo</button></div>
      </header>
      <Curvas base={base} x={x} alto={altoPantalla()} />
      {mal && <p className="veredicto">No se pudo cargar esta estrategia. Recarga la página en un momento.</p>}
      {s && (
        <>
          <section className="mirando"><p className="resumen">{diceCurva(x, s)}</p><Pasos x={x} /></section>
          {hayDiagrama(s) && <section className="opera"><h2>¿Cómo entra y cómo sale?</h2><Diagrama s={s} irReglas={() => ir("reglas")} alto={chico ? 330 : 460} /></section>}
          {s.banda && s.papel.length > 0 && <section className="papel"><h2>¿Va en papel como se esperaba?</h2><p className="resumen">{dicePapel(x, s)}</p><Canal banda={s.banda} papel={s.papel} /></section>}
          {s.prop && d.reglas && <section className="examen"><div><h2>¿Habría pasado una evaluación?</h2><Evaluacion s={s} fechas={d.fechas} reglas={d.reglas} alto={chico ? 320 : 440} /></div></section>}
          <section className="poner" id="tv"><h2>¿Cómo la pones en TradingView?</h2>{s.pine && <PasosTV x={x} pine={s.pine} irOps={() => ir("operaciones")} />}</section>
          <nav className="mas" aria-label="Más de esta estrategia">{MAS.map(([k, t]) => <a key={k} href={`#estrategias/${x.n}/${k}`}>{t}</a>)}</nav>
        </>
      )}
    </main>
  );
}
