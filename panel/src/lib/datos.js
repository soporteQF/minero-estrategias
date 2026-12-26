import { useEffect, useState } from "react";

const pedidos = new Map();
export function pedir(ruta) {
  if (!pedidos.has(ruta)) {
    const p = fetch(`/d/${ruta}`).then((r) => {
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    }).then((v) => { p.listo = v; return v; });
    p.catch(() => pedidos.delete(ruta));
    pedidos.set(ruta, p);
  }
  return pedidos.get(ruta);
}

// Lo ya bajado sale al primer dibujo: cambiar de pestaña no parpadea
export function useDatos(ruta) {
  const [e, setE] = useState({ ruta: null, v: null, mal: false });
  const p = ruta && pedir(ruta);
  useEffect(() => {
    if (!ruta) return;
    let vivo = true;
    pedir(ruta).then((v) => vivo && setE({ ruta, v }), () => vivo && setE({ ruta, mal: true }));
    return () => { vivo = false; };
  }, [ruta]);
  if (p?.listo) return [p.listo, false];
  return e.ruta === ruta ? [e.v || null, !!e.mal] : [null, false];
}

// Ancho del dibujo, medido una vez y al cambiar de tamaño
export function useAncho() {
  const [nodo, setNodo] = useState(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    if (!nodo) return;
    const ro = new ResizeObserver(([x]) => setW(Math.round(x.contentRect.width)));
    ro.observe(nodo);
    return () => ro.disconnect();
  }, [nodo]);
  return [setNodo, w];
}
