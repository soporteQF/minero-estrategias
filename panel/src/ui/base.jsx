import { motion, LayoutGroup } from "motion/react";
import { useConteo, seguirCursor } from "../lib/hooks";
import { VistaCtx, useVisto } from "../lib/vista";
import { usd, num, pct } from "../lib/fmt";

export const EASE = [0.22, 1, 0.36, 1];

export function Panel({ children, className = "", retraso = 0, style, onClick, id }) {
  const [ref, visto] = useVisto();
  return (
    <motion.div
      ref={ref}
      id={id}
      className={`panel ${className}`}
      style={style}
      onClick={onClick}
      onMouseMove={seguirCursor}
      initial={{ opacity: 0, y: 18, filter: "blur(6px)" }}
      animate={visto ? { opacity: 1, y: 0, filter: "blur(0px)" } : undefined}
      transition={{ duration: 0.8, ease: EASE, delay: retraso }}
    >
      <VistaCtx.Provider value={visto}>{children}</VistaCtx.Provider>
    </motion.div>
  );
}

export function Contador({ valor, tipo = "usd", signo = false, decimales = 0, className = "" }) {
  const [ref, v] = useConteo(valor);
  let txt;
  if (tipo === "usd") txt = usd(v, { signo, decimales });
  else if (tipo === "pct") txt = pct(v, decimales, signo);
  else txt = num(v, decimales);
  return (
    <span ref={ref} className={`num ${className}`}>
      {txt}
    </span>
  );
}

export function Insignia({ clase = "neutra", children, punto }) {
  return (
    <span className={`insignia ${clase}`}>
      {punto && <span className={`punto ${punto}`} style={{ width: 6, height: 6 }} />}
      {children}
    </span>
  );
}

export function Segmentado({ opciones, valor, onChange, id }) {
  return (
    <LayoutGroup id={id}>
      <div className="seg">
        {opciones.map((o) => (
          <button key={o.v} className={valor === o.v ? "on" : ""} onClick={() => onChange(o.v)}>
            {valor === o.v && <motion.div layoutId="sel" className="sel" transition={{ type: "spring", stiffness: 420, damping: 36 }} />}
            <span>{o.t}</span>
          </button>
        ))}
      </div>
    </LayoutGroup>
  );
}

export function Cabecera({ ojo, titulo, texto, derecha }) {
  return (
    <motion.div
      className="cabeza"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, ease: EASE }}
    >
      <div>
        {ojo && <div className="ojo">{ojo}</div>}
        <h1>{titulo}</h1>
        {texto && <p>{texto}</p>}
      </div>
      {derecha}
    </motion.div>
  );
}

export function Cifra({ k, v, clase = "" }) {
  return (
    <div className="cifra">
      <div className="k">{k}</div>
      <div className={`v num ${clase}`}>{v}</div>
    </div>
  );
}
