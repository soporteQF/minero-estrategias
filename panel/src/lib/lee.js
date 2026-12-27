import { num, usd } from "./fmt";

export function pendientes(s) {
  const ev = s.evidencia, etapa = ev?.etapa || 2;
  if (!ev || s.estado === "retirada" || etapa >= 4) return null;
  if (etapa <= 2 && ev.ruta === "corta") {
    const d = ev.demo || {}, hay = d.estado !== "por_empezar" && d.ops > 0;
    return { t: "Para llegar a 1 micro", ses: ev.sesiones_para_etapa3, L: [
      [true, "Pasó los años guardados, con confianza alta"],
      [d.sesiones >= d.min_sesiones, `${d.sesiones || 0} de ${d.min_sesiones} sesiones en tu cuenta demo`],
      [d.ops >= d.min_ops, `${d.ops || 0} de ${d.min_ops} operaciones tuyas que coinciden con las del minero`],
      [hay && d.tomadas_pct >= 80, hay ? `Tomaste el ${num(d.tomadas_pct, 0)} % de sus operaciones, y pide 80 %` : "Tomar al menos el 80 % de sus operaciones"],
      [hay && d.sobrecosto <= d.sobrecosto_max, hay ? `Entrar y salir te costó ${usd(d.sobrecosto)} más por operación, y el máximo es ${usd(d.sobrecosto_max)}` : "Que entrar y salir a precios reales no se coma más de la mitad de la ganancia esperada"],
    ] };
  }
  const meta = etapa <= 2 ? ev.min_ops || 30 : 90, l = ev.liston_etapa3 || 0.95;
  const L = [[(ev.ops || 0) >= meta, `${ev.ops || 0} de ${meta} operaciones en papel`]];
  if (etapa <= 2) {
    L.push([ev.p_positiva >= l, `Seguridad de que tiene ventaja: ${num(100 * (ev.p_positiva || 0), 0)} %, y pide ${num(100 * l, 0)} %`]);
    L.push([ev.sesiones > 0 && ev.p_papel >= 0.9, ev.sesiones > 0 ? `Que el papel solo vaya ganando: ${num(100 * (ev.p_papel || 0), 0)} %, y pide 90 %` : "Que el papel solo vaya ganando: todavía sin operaciones"]);
  } else L.push([ev.rinde_pct >= 50, `Rendir al menos la mitad de lo esperado${ev.rinde_pct != null ? `: ahora rinde ${num(ev.rinde_pct, 0)} %` : ""}`]);
  return { t: etapa <= 2 ? "Para llegar a 1 micro" : "Para subir el tamaño", ses: etapa <= 2 ? ev.sesiones_para_etapa3 : ev.sesiones_para_etapa4, L };
}
