import { useEffect, useRef, useState } from "react";
import { animate, useInView } from "motion/react";

export function useTamano() {
  const ref = useRef(null);
  const [t, setT] = useState({ w: 0, h: 0 });
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => {
      const r = e.contentRect;
      setT({ w: Math.round(r.width), h: Math.round(r.height) });
    });
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, t];
}

/** Número que cuenta hasta su valor cuando entra en pantalla. */
export function useConteo(valor, duracion = 1.4) {
  const ref = useRef(null);
  const visto = useInView(ref, { once: true, margin: "-40px" });
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!visto || valor === null || valor === undefined) return;
    const c = animate(0, valor, { duration: duracion, ease: [0.16, 1, 0.3, 1], onUpdate: setV });
    return () => c.stop();
  }, [visto, valor, duracion]);
  return [ref, v];
}

/** Resplandor que sigue al cursor sobre los paneles. */
export function seguirCursor(e) {
  const r = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
  e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
}

export function useAhora(ms = 1000) {
  const [t, setT] = useState(Date.now());
  useEffect(() => {
    const i = setInterval(() => setT(Date.now()), ms);
    return () => clearInterval(i);
  }, [ms]);
  return t;
}
