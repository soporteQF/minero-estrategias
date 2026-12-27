import { useDatos } from "../lib/datos";
import { grupoDe } from "../lib/etapas";
import { mercado, num, partesNombre, usd } from "../lib/fmt";
import { Copiar, PasosTV, Permiso } from "../ui/Pine";
import { Bloque, Cifra, Palabra } from "../ui/piezas";
import Dentro, { PARTES } from "./Dentro";
import { Tramos } from "./Dibujos";

/* La ficha de una guardada: aprobó el examen, pero el minero no la sigue */
export default function Ficha({ base, x, parte }) {
  const [d, mal] = useDatos(`e/${x.n}.json`), b = d?.guardada, C = b?.resumen?.CIEGO, p = partesNombre(x.n);
  if (parte) return <Dentro base={base} x={x} d={d} parte={parte} />;
  return (
    <div className="una">
      <header>
        <a className="volver" href="#estrategias/buscar">← Estrategias</a>
        <h1>{p.titulo} <span>{p.detalle ? `${p.detalle}, ` : ""}{mercado(x)}</span></h1>
        <div className="permite"><b>{grupoDe(x.g).sello}</b><Permiso g={x.g} /></div>
        <div className="hacer"><Copiar x={x} pronto /><button onClick={() => document.getElementById("tv")?.scrollIntoView({ behavior: "smooth" })}>Cómo ponerlo</button></div>
      </header>
      <section className="vidrio pantalla"><div className="p-alto"><div className="p-t"><h2>¿Siguió ganando en años que no vio?</h2><p>Lo que habría ganado al año, con 1 micro</p></div></div><Tramos y3={x.y3} /></section>
      {mal && <p className="veredicto">No se pudo cargar esta estrategia. Recarga la página en un momento.</p>}
      {C && <Bloque t="¿Qué tan buena es?" d="De 2024 en adelante. No tiene papel ni demo: aprobó el examen, pero no se eligió para seguirla.">
        <div className="cifras"><Cifra v={num(C.pf, 2)} t={<Palabra k="gana1">ganó por cada $1 que perdió</Palabra>} /><Cifra v={usd(C.dd)} t={<Palabra k="caida">su peor caída</Palabra>} /><Cifra v={num(C.ops)} t="operaciones" /></div></Bloque>}
      {d && <><section className="poner" id="tv"><h2>¿Cómo la pones en TradingView?</h2>{b?.pine && <PasosTV x={x} pine={b.pine} />}</section>
        <nav className="mas" aria-label="Más de esta estrategia">{PARTES.map(([k, , t]) => <a key={k} href={`#estrategias/${x.n}/${k}`}>{t}</a>)}</nav></>}
    </div>
  );
}
