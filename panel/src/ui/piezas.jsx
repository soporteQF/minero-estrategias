import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

/* Una palabra subrayada con puntos se explica al tocarla */
const CtxExplica = createContext(() => {});
const PALABRAS = {
  gana1: ["Por cada $1 que pierde", "Lo ganado dividido entre lo perdido. Con 1.00 empata; por encima de 1.30 es bueno. También se le llama factor de beneficio."],
  riesgo: ["Ganancia por riesgo", "Cuánto gana comparado con lo mucho que se sacude. Con 1 es buena, con 2 es muy buena. También se le llama Sharpe."],
  caida: ["Peor caída", "Lo máximo que llegó a perder desde su mejor momento, en dinero y con 1 micro."],
  suerte: ["Que no sea suerte", "Si pruebas miles de estrategias, alguna sale bien por azar. Este número descuenta cuántas se probaron. También se le llama Sharpe deflactado."],
  parecida: ["Se parece a su historial", "Compara lo que hace en papel con lo que hizo desde 2022. Por debajo de 5 % entra en alerta y por debajo de 1 % se retira."],
  papel: ["Papel", "Operaciones simuladas con precios de cada día, después de crear la estrategia. Nadie las pudo usar para diseñarla."],
  sesion: ["Sesión", "Un día de mercado. Cinco sesiones son una semana."],
  pbo: ["Riesgo de elegir por suerte", "Probabilidad de que la mejor de la búsqueda lo sea solo por azar. Por debajo de 50 % se acepta. También se le llama PBO."],
  juntas: ["Se mueven juntas", "De 0 a 1: con 0 no tienen nada que ver y con 1 ganan y pierden los mismos días. Por encima de 0.60 el minero no deja entrar a otra. También se le llama correlación."],
  meseta: ["Meseta", "La ganancia por riesgo típica de las versiones vecinas. Si las vecinas también ganan, el resultado no depende de un número exacto."],
};
export function Explica({ children }) {
  const [k, setK] = useState(null);
  useEffect(() => {
    if (!k) return;
    const f = (e) => { if (e.type === "keydown" ? e.key === "Escape" : !e.target.closest?.(".palabra")) setK(null); };
    addEventListener("click", f); addEventListener("keydown", f);
    return () => { removeEventListener("click", f); removeEventListener("keydown", f); };
  }, [k]);
  const abre = useCallback((x) => setK((a) => (a === x ? null : x)), []);
  return (
    <CtxExplica.Provider value={abre}>
      {children}
      <div role="status" className={`explica ${k ? "si" : ""}`}>{k && <><b>{PALABRAS[k][0]}</b>{PALABRAS[k][1]}</>}</div>
    </CtxExplica.Provider>
  );
}
export function Palabra({ k, children }) {
  const abre = useContext(CtxExplica);
  return <button type="button" className="palabra" onClick={(e) => { e.stopPropagation(); abre(k); }}>{children || PALABRAS[k][0]}</button>;
}

/* Elegir una de varias opciones */
export function Elegir({ valor, onChange, opciones, etiqueta }) {
  return (
    <div className="elegir" role="group" aria-label={etiqueta}>
      {opciones.map(([v, t]) => <button key={v} type="button" aria-pressed={valor === v} className={valor === v ? "on" : ""} onClick={() => onChange(v)}>{t}</button>)}
    </div>
  );
}

/* Las partes de una ficha o sección; la elegida siempre queda a la vista */
export function Partes({ lista, k, a, etiqueta }) {
  const on = useRef(null);
  useEffect(() => { const b = on.current, c = b?.parentElement; if (c) c.scrollTo({ left: b.offsetLeft - (c.clientWidth - b.offsetWidth) / 2, behavior: "smooth" }); }, [k]);
  return <nav className="partes" aria-label={etiqueta}><div className="elegir">{lista.map(([q, t]) => <a key={q} href={a(q)} ref={q === k ? on : null} className={q === k ? "on" : ""} aria-current={q === k ? "true" : undefined}>{t}</a>)}</div></nav>;
}

/* Una pregunta y su respuesta: en computadora van lado a lado, en el celular una bajo la otra */
export function Bloque({ t, d, children, className = "" }) {
  return <section className={`bloque ${className}`}><div className="pregunta"><h2>{t}</h2>{d && <p>{d}</p>}</div><div className="respuesta">{children}</div></section>;
}

/* Datos en pares: nombre a la izquierda, valor a la derecha */
export function Pares({ filas }) {
  return <dl className="pares">{filas.filter(Boolean).map(([a, b, c], i) => <div key={i}><dt>{a}{c && <small>{c}</small>}</dt><dd>{b}</dd></div>)}</dl>;
}

export function Cifra({ v, t, s }) {
  return <div className="cifra"><b>{v}</b><span>{t}</span>{s && <small>{s}</small>}</div>;
}

/* En computadora es una tabla; en el celular cada fila se apila con el nombre de cada dato, sin deslizar de lado.
   Con «corta» sigue siendo tabla: para dos o tres columnas de números.
   cols: [clave, título, dibujar?]; la primera es el nombre de la fila */
export function Tabla({ cols, filas, clave, alTocar, destacar, corta }) {
  return (
    <table className={corta ? "tabla corta" : "tabla"}>
      <thead><tr>{cols.map((c) => <th key={c[0]} scope="col">{c[1]}</th>)}</tr></thead>
      <tbody>{filas.map((f, i) => (
        <tr key={clave ? clave(f, i) : i} className={`${alTocar?.(f) ? "toca" : ""} ${destacar?.(f) ? "destaca" : ""}`} onClick={alTocar?.(f) || undefined}>
          {cols.map((c, j) => (j ? <td key={c[0]} className={(c[2] ? c[2](f, i) : f[c[0]]) === "—" ? "vacia" : undefined} data-t={typeof c[1] === "string" ? c[1] : c[3]}>{c[2] ? c[2](f, i) : f[c[0]]}</td>
            : <th key={c[0]} scope="row">{c[2] ? c[2](f, i) : f[c[0]]}</th>))}
        </tr>))}
      </tbody>
    </table>
  );
}

export function Mas({ total, visibles, paso, ver }) {
  if (total <= visibles) return null;
  return <button className="boton sec" onClick={() => ver(visibles + paso)}>{total - visibles > paso ? `Ver ${paso} más, quedan ${total - visibles}` : `Ver ${total - visibles} más`}</button>;
}
