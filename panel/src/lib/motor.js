import { useEffect, useState } from "react";
import { flushSync } from "react-dom";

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

let enCurso = null, origen = null;
/* Cambia la vista con una transición del navegador; donde no existe, cambia directo */
export function transicion(cambio, tipo = "") {
  document.documentElement.dataset.paso = tipo;
  // el navegador solo fotografía cuando hay una minicurva que crecer: fotografiar páginas largas tiraba cuadros
  if (!origen || !document.startViewTransition || quieto() || document.hidden) { flushSync(cambio); return; }
  enCurso?.skipTransition?.();
  const t = document.startViewTransition(() => flushSync(cambio));
  enCurso = t;
  t.ready.catch(() => {});
  t.finished.catch(() => {}).finally(() => { if (enCurso === t) enCurso = null; });
}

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

/* El color de la vista: el de su sección o el de la etapa de la estrategia que se mira */
export const acento = (k) => { document.documentElement.dataset.ac = k; };
