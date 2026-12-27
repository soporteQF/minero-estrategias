import { MESES_CORTOS } from "../lib/fmt";

export const PERIODOS = [["Desde 2017", 0], ["3 años", 36], ["1 año", 12]];
export const mesDe = (m) => `${MESES_CORTOS[(m % 100) - 1]} ${Math.floor(m / 100)}`;

/* El trozo de meses que se está mirando: cómo recortar una curva para que empiece en cero, sus fechas y desde cuándo son datos que no vio */
export function periodo(M, per) {
  const k = PERIODOS[per][1], de = k ? Math.max(0, M.m.length - k) : 0, m = M.m.slice(de);
  const ejeX = k ? m.map((q, i) => [i, mesDe(q).replace(/ 20/, " ’")]).filter((_, i) => i % (per === 1 ? 6 : 2) === 0) : m.map((q, i) => [i, q]).filter(([, q]) => q % 100 === 1).map(([i, q]) => [i, Math.floor(q / 100)]);
  return {
    de, n: m.length, ejeX, mes: (i) => mesDe(m[i]), franja: M.ciego > de ? [M.ciego - de, "Desde 2024: datos que no vio"] : null,
    corta: (curva) => { const b = de ? curva[de - 1][0] : 0; return curva.slice(de).map((q) => q[0] - b); },
  };
}
