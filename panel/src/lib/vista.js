import { createContext, useContext, useEffect, useRef, useState } from "react";

export const VistaCtx = createContext(true);
export const useEnVista = () => useContext(VistaCtx);

/** true cuando el elemento entró en pantalla (una vez). Usa IntersectionObserver y, por si acaso, el scroll. */
export function useVisto(margen = 60) {
  const ref = useRef(null);
  const [visto, setVisto] = useState(false);
  useEffect(() => {
    if (visto || !ref.current) return;
    const el = ref.current;
    const revisar = () => {
      const r = el.getBoundingClientRect();
      if (r.top < window.innerHeight - margen && r.bottom > 0) setVisto(true);
    };
    revisar();
    let io;
    if ("IntersectionObserver" in window) {
      io = new IntersectionObserver((es) => es.some((e) => e.isIntersecting) && setVisto(true), { rootMargin: `0px 0px -${margen}px 0px` });
      io.observe(el);
    }
    window.addEventListener("scroll", revisar, { passive: true });
    window.addEventListener("resize", revisar);
    const t = setInterval(revisar, 400);
    return () => {
      io && io.disconnect();
      window.removeEventListener("scroll", revisar);
      window.removeEventListener("resize", revisar);
      clearInterval(t);
    };
  }, [visto, margen]);
  return [ref, visto];
}
