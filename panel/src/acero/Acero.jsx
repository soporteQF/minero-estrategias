import { useEffect, useLayoutEffect, useState } from "react";
import Hoy from "./Hoy";
import Ficha from "./Ficha";
import "./acero.css";

const donde = () => decodeURIComponent(location.hash.slice(1)).split("/")[1] || "";
export default function Acero({ base }) {
  const [n, setN] = useState(donde);
  useEffect(() => { const f = () => setN(donde()); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  useLayoutEffect(() => { scrollTo(0, 0); }, [n]); // con llaves: scrollTo ya devuelve algo en navegadores nuevos
  const x = base.lista.find((e) => e.n === n);
  return (
    <>
      <nav className="nav" aria-label="Secciones">{[["hoy", "Hoy"], ["estrategias", "Estrategias"], ["carteras", "Carteras"], ["minero", "Minero"]].map(([k, t]) => <a key={k} href={`#${k}`} aria-current={(x ? "estrategias" : "hoy") === k ? "page" : undefined}>{t}</a>)}</nav>
      {x ? <Ficha key={x.n} base={base} x={x} /> : <Hoy base={base} />}
    </>
  );
}
