import { useEffect, useState } from "react";
import { flushSync } from "react-dom";

// Todo el movimiento pasa por aquí: corre una vez, se para solo y se apaga si el equipo pide menos movimiento
const mq = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion:reduce)") : null;
export const quieto = () => !!mq?.matches;
const suave = (t) => 1 - (1 - t) ** 3;

/* Llama a f con 0..1 en cada cuadro; devuelve cómo pararlo */
export function anima(ms, f, fin) {
  if (quieto()) { f(1); fin?.(); return () => {}; }
  let id, t0;
  const paso = (t) => { t0 ??= t; const k = Math.min(1, (t - t0) / ms); f(suave(k)); if (k < 1) id = requestAnimationFrame(paso); else fin?.(); };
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

let enCurso = null;
/* Cambia la vista con una transición del navegador; donde no existe, cambia directo */
export function transicion(cambio, tipo = "") {
  if (!document.startViewTransition || quieto() || document.hidden) { flushSync(cambio); return; }
  enCurso?.skipTransition?.();
  document.documentElement.dataset.paso = tipo;
  const t = document.startViewTransition(() => flushSync(cambio));
  enCurso = t;
  t.ready.catch(() => {});
  t.finished.catch(() => {}).finally(() => { if (enCurso === t) { enCurso = null; delete document.documentElement.dataset.paso; } });
}

let origen = null;
/* La minicurva que se tocó crece hasta ser la curva grande de la vista que viene */
export function desdeAqui(boton) {
  const m = boton?.querySelector(".mini");
  if (!m) return;
  if (origen) origen.style.viewTransitionName = "";
  document.querySelectorAll(".viva .graf").forEach((g) => { g.style.viewTransitionName = "none"; });
  m.style.viewTransitionName = "curva"; origen = m;
}
export function soltarOrigen() {
  if (!origen) return;
  origen.style.viewTransitionName = ""; origen = null;
  document.querySelectorAll(".viva .graf").forEach((g) => { g.style.viewTransitionName = ""; });
}
