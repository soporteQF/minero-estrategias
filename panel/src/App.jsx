import { Component, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { fecha, hace } from "./lib/fmt";
import { pedir } from "./lib/datos";
import { acento, soltarOrigen, transicion } from "./lib/motor";
import { Trama } from "./ui/Anios";
import { Explica } from "./ui/piezas";
import Hoy from "./vistas/Hoy";
import Estrategias from "./vistas/Estrategias";
import Ficha from "./vistas/Ficha";
import Carteras from "./vistas/Carteras";
import Minero from "./vistas/Minero";

const PESTANAS = [["hoy", "Hoy"], ["estrategias", "Estrategias"], ["carteras", "Carteras"], ["minero", "Minero"]];
// las direcciones del panel anterior siguen llevando a donde está ahora cada cosa
const ANTES = { resumen: "hoy", papel: "estrategias", biblioteca: "estrategias", laboratorio: "minero/busquedas", actividad: "minero" };

function leer() {
  let h = decodeURIComponent(location.hash.slice(1));
  h = ANTES[h] || h || "hoy";
  const [v, a, b] = h.split("/");
  return { v: PESTANAS.some(([k]) => k === v) ? v : "hoy", a, b };
}

class Red extends Component {
  state = { mal: false };
  static getDerivedStateFromError() { return { mal: true }; }
  render() {
    return this.state.mal ? <p className="fallo">Esta parte no se pudo mostrar. <button className="enlace" onClick={() => location.reload()}>Recargar</button></p> : this.props.children;
  }
}

// tres velas: la marca del panel
const Marca = () => <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true"><path d="M5 8v15M13 3v17M21 2v14" stroke="var(--mecha)" strokeWidth="1.6" /><path className="vm" d="M2.5 12h5v8h-5z" fill="var(--sube)" /><path className="vm" d="M10.5 7h5v8h-5z" fill="var(--baja)" /><path className="vm" d="M18.5 4h5v9h-5z" fill="var(--sube)" /></svg>;

export default function App({ base }) {
  const [r, setR] = useState(leer);
  const alturas = useRef({}), actual = useRef(r);
  const clave = `${r.v}/${r.v === "estrategias" ? r.a || "" : ""}`;
  const antes = useRef(clave);

  useEffect(() => {
    const f = () => {
      const n = leer(), a = actual.current;
      if (n.v === a.v && n.a === a.a) { actual.current = n; setR(n); return; } // solo cambió la parte de la ficha
      const lugar = (q) => PESTANAS.findIndex(([k]) => k === q.v);
      const tipo = n.v !== a.v && !(n.v === "estrategias" && n.a) ? (lugar(n) > lugar(a) ? "sigue" : "vuelve") : n.a ? "entra" : "sale";
      actual.current = n;
      transicion(() => { soltarOrigen(); setR(n); }, tipo);
    };
    addEventListener("hashchange", f);
    // lo demás se baja cuando el navegador queda libre
    const libre = window.requestIdleCallback || ((g) => setTimeout(g, 600));
    libre(() => ["usos.json", "carteras.json", "minero.json"].forEach((x) => pedir(x).catch(() => {})));
    return () => removeEventListener("hashchange", f);
  }, []);

  const ir = useCallback((h) => { location.hash = h; }, []);
  // cada vista vuelve a la altura en que la dejaste; una nueva empieza arriba
  useLayoutEffect(() => {
    if (antes.current !== clave) { scrollTo(0, alturas.current[clave] || 0); antes.current = clave; }
    const g = () => { alturas.current[clave] = scrollY; };
    addEventListener("scroll", g, { passive: true });
    return () => removeEventListener("scroll", g);
  }, [clave]);

  // la marca de la pestaña se desliza hasta la elegida
  const aqui = useRef(null);
  useLayoutEffect(() => {
    if (r.v !== "hoy" && !(r.v === "estrategias" && r.a)) acento(r.v);
    const pon = () => { const b = aqui.current?.parentElement.querySelector(".on"); if (b) aqui.current.style.cssText = `width:${b.offsetWidth}px;transform:translateX(${b.offsetLeft}px)`; };
    pon();
    // cuando llega la letra o cambia el ancho, los botones miden otra cosa
    const o = new ResizeObserver(pon); aqui.current.parentElement.querySelectorAll("button").forEach((b) => o.observe(b));
    return () => o.disconnect();
  }, [r.v, r.a]);

  const ficha = r.v === "estrategias" && r.a;
  return (
    <Explica>
      <Trama />
      <header className="cabeza">
        <div className="ancho">
          <a className="marca" href="#hoy"><Marca />Minero</a>
          <span>Hasta el {fecha(base.sesion, false)}<i> · actualizado {hace(base.generado)}</i></span>
        </div>
      </header>
      <nav className="pie-nav" aria-label="Secciones">
        <div>{PESTANAS.map(([k, t]) => <button key={k} className={r.v === k ? "on" : ""} aria-current={r.v === k ? "page" : undefined}
          onClick={() => { if (location.hash === `#${k}`) scrollTo(0, 0); else ir(k); }}>{t}</button>)}<i className="aqui" ref={aqui} /></div>
      </nav>
      <main key={clave} className="ancho">
        <Red>
            {r.v === "hoy" && <Hoy base={base} ir={ir} />}
            {r.v === "estrategias" && !ficha && <Estrategias base={base} ir={ir} />}
            {ficha && <Ficha base={base} nombre={r.a} parte={r.b} ir={ir} />}
            {r.v === "carteras" && <Carteras base={base} ir={ir} />}
            {r.v === "minero" && <Minero base={base} parte={r.a} ir={ir} />}
        </Red>
      </main>
      <footer className="ancho cierre">Todos los resultados son simulados, con 1 micro y costos. No son operaciones reales ni una promesa.</footer>
    </Explica>
  );
}
