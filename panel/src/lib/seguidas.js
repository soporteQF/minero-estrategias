import { useMemo } from "react";
import { useDatos } from "./datos";
import { MERCADO } from "./etapas";
import { partesNombre, velas } from "./fmt";

// qué hacer con cada una: ícono, frase y sello corto
export const QUE = {
  escalar: ["ok", "Sube el tamaño", "Subir tamaño"], micro: ["ok", "Opera", "1 micro"], demo: ["demo", "Prueba en demo", "Demo"],
  cerca: ["papel", "Cerca de servir", "Cerca"], alerta: ["no", "No operes", "No operar"], papel: ["papel", "En papel", "En papel"], retirada: ["no", "No operes", "Retirada"],
};
export const ORDEN = ["escalar", "micro", "demo", "cerca", "alerta", "papel", "retirada"];
export const donde = (x) => `${MERCADO[x.s] || x.s} · ${velas(x.tf)}`;
export const titulo = (x) => partesNombre(x.n).titulo;

/* Las que sigue el minero, con su curva por meses y lo que muestran las listas. «v»: ya hay papel para juzgarla */
export function useSeguidas(base) {
  const [M, mal] = useDatos("meses.json");
  const L = useMemo(() => M && base.lista.filter((x) => M.e[x.n]).map((x) => ({ ...x, ...M.x[x.n], curva: M.e[x.n], dd: M.dd[x.n], v: x.ses >= 10 && M.x[x.n].esp != null })), [M, base]);
  return [L, M, mal];
}
