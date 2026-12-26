import { Component, useEffect, useLayoutEffect, useRef, useState } from "react";
import { pedir } from "../lib/datos";
import { Explica } from "../ui/piezas";
import Hoy from "./Hoy";
import Ficha from "./Ficha";
import Estrategias from "./Estrategias";
import Carteras from "./Carteras";
import Minero from "./Minero";
import "./acero.css";

const LUGARES = [["hoy", "Hoy"], ["estrategias", "Estrategias"], ["carteras", "Carteras"], ["minero", "Minero"]];
// las direcciones de paneles anteriores siguen llevando a donde está ahora cada cosa
const ANTES = { resumen: "hoy", papel: "hoy", biblioteca: "estrategias", laboratorio: "minero/busquedas", actividad: "minero" };
function leer() {
  const h = decodeURIComponent(location.hash.slice(1)), [v, a, b] = (ANTES[h] || h).split("/");
  return { v: LUGARES.some(([k]) => k === v) ? v : "hoy", a, b };
}
class Red extends Component {
  state = { mal: false };
  static getDerivedStateFromError() { return { mal: true }; }
  render() { return this.state.mal ? <main className="nada"><p>Esta parte no se pudo mostrar.</p><button className="boton" onClick={() => location.reload()}>Recargar</button></main> : this.props.children; }
}

export default function Acero({ base }) {
  const [r, setR] = useState(leer), clave = `${r.v}/${r.a || ""}/${r.b || ""}`, alturas = useRef({});
  useEffect(() => {
    const f = () => setR(leer()); addEventListener("hashchange", f);
    (window.requestIdleCallback || ((g) => setTimeout(g, 600)))(() => ["usos.json", "carteras.json", "minero.json"].forEach((q) => pedir(q).catch(() => {}))); // lo demás se baja cuando el navegador queda libre
    return () => removeEventListener("hashchange", f);
  }, []);
  // una lista vuelve a la altura en que la dejaste; una ficha empieza arriba
  useLayoutEffect(() => {
    scrollTo(0, r.v === "estrategias" && (!r.a || r.a === "archivo") ? alturas.current[clave] || 0 : 0);
    const g = () => { alturas.current[clave] = scrollY; }; addEventListener("scroll", g, { passive: true });
    return () => removeEventListener("scroll", g);
  }, [clave]); // eslint-disable-line
  const x = r.v === "estrategias" && r.a && r.a !== "archivo" && base.lista.find((e) => e.n === r.a);
  return (
    <Explica>
      <nav className="nav" aria-label="Secciones">{LUGARES.map(([k, t]) => <a key={k} href={`#${k}`} aria-current={r.v === k ? "page" : undefined}>{t}</a>)}</nav>
      <Red key={clave}>
        {x ? <Ficha base={base} x={x} parte={r.b} /> : r.v === "estrategias" && r.a && r.a !== "archivo" ? <main className="nada"><p>Esa estrategia ya no está en el minero.</p><a href="#estrategias">Ver todas</a></main>
          : r.v === "hoy" ? <Hoy base={base} /> : r.v === "estrategias" ? <Estrategias base={base} archivo={r.a === "archivo"} /> : r.v === "carteras" ? <Carteras base={base} /> : <Minero base={base} parte={r.a} />}
      </Red>
      {r.v !== "hoy" && <footer className="cierre"><p>Todos los resultados son simulados, con 1 micro y costos. No son operaciones reales ni una promesa.</p></footer>}
    </Explica>
  );
}
