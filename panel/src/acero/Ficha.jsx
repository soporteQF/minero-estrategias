import { useDatos } from "../lib/datos";
import { grupoDe } from "../lib/etapas";
import { mercado, num, partesNombre, usd } from "../lib/fmt";
import { diceCurva, dicePapel } from "../lib/lee";
import { Diagrama, hayDiagrama } from "../ui/Diagrama";
import { Evaluacion } from "../ui/Evaluacion";
import { Copiar, PasosTV, Permiso } from "../ui/Pine";
import { Curvas, altoPantalla } from "./Curvas";
import { Bloque, Cifra, Palabra } from "../ui/piezas";
import Dentro, { PARTES } from "./Dentro";
import { Tramos } from "./Dibujos";
import { Canal, Pasos } from "./piezas";

export default function Ficha({ base, x, parte }) {
  const [d, mal] = useDatos(`e/${x.n}.json`), s = d?.activa, b = d?.guardada, C = b?.resumen?.CIEGO, p = partesNombre(x.n), ir = (q) => { location.hash = `estrategias/${x.n}/${q}`; }, chico = innerWidth < 640;
  if (parte) return <Dentro base={base} x={x} d={d} parte={parte} />;
  const guardada = x.g === "guardada", pine = (s || b)?.pine;
  return (
    <main className="una">
      <header>
        <a className="volver" href="#estrategias">← Estrategias</a>
        <h1>{p.titulo} <span>{p.detalle ? `${p.detalle}, ` : ""}{mercado(x)}</span></h1>
        <div className="permite"><b>{grupoDe(x.g).sello}</b><Permiso g={x.g} /></div>
        <div className="hacer"><Copiar x={x} pronto /><button onClick={() => document.getElementById("tv")?.scrollIntoView({ behavior: "smooth" })}>Cómo ponerlo</button></div>
      </header>
      {guardada ? <section className="vidrio pantalla"><div className="p-alto"><div className="p-t"><h2>¿Siguió ganando en años que no vio?</h2><p>Lo que habría ganado al año, con 1 micro</p></div></div><Tramos y3={x.y3} /></section> : <Curvas base={base} x={x} alto={altoPantalla()} />}
      {mal && <p className="veredicto">No se pudo cargar esta estrategia. Recarga la página en un momento.</p>}
      {s && <section className="mirando"><p className="resumen">{diceCurva(x, s)}</p><Pasos x={x} /></section>}
      {guardada && C && <Bloque t="¿Qué tan buena es?" d="De 2024 en adelante. No tiene papel ni demo: aprobó el examen, pero no se eligió para seguirla.">
        <div className="cifras"><Cifra v={num(C.pf, 2)} t={<Palabra k="gana1">ganó por cada $1 que perdió</Palabra>} /><Cifra v={usd(C.dd)} t={<Palabra k="caida">su peor caída</Palabra>} /><Cifra v={num(C.ops)} t="operaciones" /></div></Bloque>}
      {s && hayDiagrama(s) && <section className="opera"><h2>¿Cómo entra y cómo sale?</h2><Diagrama s={s} irReglas={() => ir("reglas")} alto={chico ? 330 : 460} /></section>}
      {s?.banda && s.papel.length > 0 && <section className="papel"><h2>¿Va en papel como se esperaba?</h2><p className="resumen">{dicePapel(x, s)}</p><Canal banda={s.banda} papel={s.papel} /></section>}
      {s?.prop && d.reglas && <section className="examen"><div><h2>¿Habría pasado una evaluación?</h2><Evaluacion s={s} fechas={d.fechas} reglas={d.reglas} alto={chico ? 320 : 440} /></div></section>}
      {d && <><section className="poner" id="tv"><h2>¿Cómo la pones en TradingView?</h2>{pine && <PasosTV x={x} pine={pine} irOps={s && (() => ir("operaciones"))} />}</section>
        <nav className="mas" aria-label="Más de esta estrategia">{PARTES.filter(([k]) => s || k !== "operaciones").map(([k, , t]) => <a key={k} href={`#estrategias/${x.n}/${k}`}>{t}</a>)}</nav></>}
    </main>
  );
}
