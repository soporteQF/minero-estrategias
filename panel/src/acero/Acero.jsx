import { Component, useEffect, useLayoutEffect, useRef, useState } from "react";
import { pedir } from "../lib/datos";
import { horaLima } from "../lib/fmt";
import { Explica } from "../ui/piezas";
import Hoy from "./Hoy";
import Ficha from "./Ficha";
import Estrategias, { FILTRO } from "./Estrategias";
import Marca from "./Marca";
import Resumen from "./Resumen";
import Carteras from "./Carteras";
import Equipo from "./Equipo";
import Minero from "./Minero";
import "./acero.css";

const LUGARES = [
  ["hoy", "Hoy", "M3 5h14v12H3zM3 9h14M7 3v4M13 3v4"], ["estrategias", "Estrategias", "M3 5h14M3 10h14M3 15h9"],
  ["carteras", "Carteras", "M4 4h5v5H4zM11 4h5v5h-5zM4 11h5v5H4zM11 11h5v5h-5z"], ["equipo", "Equipo", "M7 8a2.5 2.5 0 1 0 0-.1M13.5 8.5a2 2 0 1 0 0-.1M3 16c0-3 2-4.5 4-4.5s4 1.5 4 4.5M11.5 12.5c.6-.6 1.3-1 2-1 1.8 0 3.5 1.3 3.5 4"], ["minero", "Minero", "M4 16l7-7M6 5c4-2 8 0 10 5M4 16l2 1"],
];
// las direcciones de paneles anteriores siguen llevando a donde está ahora cada cosa
const ANTES = { resumen: "hoy", papel: "hoy", biblioteca: "estrategias", laboratorio: "minero/busquedas", actividad: "minero" };
function leer() {
  const h = decodeURIComponent(location.hash.slice(1)), [v, a, b] = (ANTES[h] || h).split("/");
  return { v: LUGARES.some(([k]) => k === v) ? v : "hoy", a, b };
}
class Red extends Component {
  state = { mal: false };
  static getDerivedStateFromError() { return { mal: true }; }
  render() { return this.state.mal ? <div className="nada"><p>Esta parte no se pudo mostrar.</p><button className="bt" onClick={() => location.reload()}>Recargar</button></div> : this.props.children; }
}

export default function Acero({ base }) {
  const [r, setR] = useState(leer), clave = `${r.v}/${r.a || ""}/${r.b || ""}`, alturas = useRef({}), anterior = useRef(null), [f, setF] = useState(FILTRO), [uso, setUso] = useState("real"), pon = (q) => setF((a) => ({ ...a, ...q }));
  useEffect(() => {
    const f = () => setR(leer()); addEventListener("hashchange", f);
    (window.requestIdleCallback || ((g) => setTimeout(g, 600)))(() => ["meses.json", "usos.json", "carteras.json", "minero.json"].forEach((q) => pedir(q).catch(() => {}))); // lo demás se baja cuando el navegador queda libre
    return () => removeEventListener("hashchange", f);
  }, []);
  // una lista vuelve a la altura en que la dejaste; una ficha empieza arriba
  useLayoutEffect(() => {
    const ficha = r.v === "estrategias" && r.a !== "buscar" ? r.a : null, sigue = ficha && ficha === anterior.current; // cambiar de parte dentro de una ficha no mueve la página
    anterior.current = ficha;
    if (!sigue) scrollTo(0, r.v === "estrategias" && !ficha ? alturas.current[clave] || 0 : 0);
    const g = () => { alturas.current[clave] = scrollY; }; addEventListener("scroll", g, { passive: true });
    return () => removeEventListener("scroll", g);
  }, [clave]); // eslint-disable-line
  const x = r.v === "estrategias" && r.a && base.lista.find((e) => e.n === r.a), verGrupo = (g, o) => { pon({ ...FILTRO, g, ...(o && { o }) }); location.hash = "estrategias"; };
  return (
    <Explica>
      <aside><Marca />
        <nav aria-label="Secciones">{LUGARES.map(([k, t, d]) => <a key={k} href={`#${k}`} aria-current={r.v === k ? "page" : undefined}><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d={d} /></svg>{t}</a>)}</nav>
        <p>Última corrida<br />{horaLima(base.corrida?.inicio)}</p>
      </aside>
      <main><Marca arriba />
        <Red key={x ? x.n : clave}>
          {x ? (x.g === "guardada" ? <div className="mod"><Ficha base={base} x={x} parte={r.b} /></div> : <Resumen key={x.n} base={base} x={x} parte={r.b} f={f} pon={pon} />)
            : r.v === "estrategias" && r.a && r.a !== "buscar" ? <div className="nada"><p>Esa estrategia ya no está en el minero.</p><a className="enlace" href="#estrategias">Ver todas</a></div>
            : r.v === "hoy" ? <Hoy base={base} verGrupo={verGrupo} /> : r.v === "estrategias" ? <Estrategias base={base} buscar={r.a === "buscar"} f={f} pon={pon} /> : r.v === "carteras" ? <Carteras base={base} uso={uso} pon={setUso} /> : r.v === "equipo" ? <Equipo />
            : <><div className="cab"><div><h1>Minero</h1><p>Busca, prueba y descarta estrategias cada noche y al mediodía.</p></div></div><div className="mod"><Minero base={base} parte={r.a} /></div></>}
        </Red>
        <p className="pie">Última corrida: {horaLima(base.corrida?.inicio)}. Todos los resultados son simulados, con 1 micro y costos. No son operaciones reales ni una promesa.</p>
      </main>
    </Explica>
  );
}
