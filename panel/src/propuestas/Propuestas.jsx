import { Suspense, lazy, useEffect, useState } from "react";
import { pedir } from "../lib/datos";
import "./comun.css";

const V = { 1: lazy(() => import("./Uno")), 2: lazy(() => import("./Dos")), 3: lazy(() => import("./Tres")) };
const NOMBRE = { 1: "Velas en 3D", 2: "Esfera", 3: "Grabado" };
const cual = () => +(/^#v([123])$/.exec(location.hash)?.[1] || localStorage.getItem("propuesta") || 1);

export default function Propuestas({ base }) {
  const [n, setN] = useState(cual), [M, setM] = useState(null);
  useEffect(() => { pedir("meses.json").then(setM); const f = () => setN(cual()); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  useEffect(() => { localStorage.setItem("propuesta", n); document.documentElement.dataset.v = n; scrollTo(0, 0); }, [n]);
  const P = V[n];
  return (
    <>
      <div className="elige"><span>Elige una</span>{[1, 2, 3].map((k) => <a key={k} href={`#v${k}`} aria-current={k === n}>{k}<em> {NOMBRE[k]}</em></a>)}</div>
      <Suspense fallback={null}>{M && <P key={n} base={base} M={M} />}</Suspense>
    </>
  );
}
