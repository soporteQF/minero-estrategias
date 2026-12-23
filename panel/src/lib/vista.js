import { createContext, useContext, useEffect, useRef, useState } from "react";

export const VistaCtx = createContext(true);
export const useEnVista = () => useContext(VistaCtx);

/** true cuando el elemento entró en pantalla (una vez). Usa IntersectionObserver; solo si el navegador no lo
 * tiene, mira el scroll. Antes además sondeaba cada 400 ms y ponía oyentes de scroll en cada panel (C16). */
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
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((es) => es.some((e) => e.isIntersecting) && setVisto(true), { rootMargin: `0px 0px -${margen}px 0px` });
      io.observe(el);
      return () => io.disconnect();
    }
    revisar();
    window.addEventListener("scroll", revisar, { passive: true });
    window.addEventListener("resize", revisar);
    return () => {
      window.removeEventListener("scroll", revisar);
      window.removeEventListener("resize", revisar);
    };
  }, [visto, margen]);
  return [ref, visto];
}
