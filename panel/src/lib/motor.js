import { useEffect, useState } from "react";

// Todo el movimiento pasa por aquí: corre una vez, se para solo y se apaga si el equipo pide menos movimiento
const mq = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion:reduce)") : null;
export const quieto = () => !!mq?.matches;
const suave = (t) => 1 - (1 - t) ** 3;

/* Llama a f con 0..1 en cada cuadro; devuelve cómo pararlo. «parejo» va a velocidad constante */
export function anima(ms, f, fin, parejo) {
  if (quieto()) { f(1); fin?.(); return () => {}; }
  let id, t0;
  const paso = (t) => { t0 ??= t; const k = Math.min(1, (t - t0) / ms); f(parejo ? k : suave(k)); if (k < 1) id = requestAnimationFrame(paso); else fin?.(); };
  if (parejo) f(0);
  id = requestAnimationFrame(paso);
  return () => cancelAnimationFrame(id);
}

/* Pasa a verdadero la primera vez que el dibujo entra en pantalla */
export function useVisto() {
  const [nodo, setNodo] = useState(null), [v, setV] = useState(false);
  useEffect(() => {
    if (!nodo || v) return;
    const o = new IntersectionObserver(([x]) => { if (x.isIntersecting) { setV(true); o.disconnect(); } }, { rootMargin: "0px 0px -18% 0px" });
    o.observe(nodo);
    return () => o.disconnect();
  }, [nodo, v]);
  return [setNodo, v];
}
