import { duracion, num, usd } from "./fmt";

// Lo que se dice de una estrategia, en una frase
const CIFRAS = ["Cero", "Una", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete", "Ocho", "Nueve"];
const cuantas = (n) => CIFRAS[n] || String(n);
export function titular(g) {
  const p = [];
  if (g.escalar.length) p.push(`${cuantas(g.escalar.length)} ${g.escalar.length === 1 ? "puede" : "pueden"} subir de tamaño.`);
  p.push(g.micro.length ? `${cuantas(g.micro.length)} ${g.micro.length === 1 ? "puede" : "pueden"} ir con 1 micro.` : "Ninguna está lista para dinero real.");
  if (g.demo.length) p.push(`${g.demo.length} ${g.demo.length === 1 ? "espera" : "esperan"} tu demo.`);
  return p.join(" ");
}

/* Una línea: lo que le falta a esta estrategia para el paso siguiente */
export function leFalta(x) {
  if (x.g === "micro") return `Para subir el tamaño: ${Math.max(0, 90 - x.evo)} operaciones más en papel${x.px ? `, unos ${duracion(x.px)}` : ""}.`;
  if (x.g === "demo") return `Le faltan ${Math.max(0, x.d[1] - x.d[0])} sesiones y ${Math.max(0, x.d[3] - x.d[2])} operaciones en tu demo${x.px ? `, unas ${duracion(x.px)}` : ""}.`;
  if (x.g === "alerta") return `Lleva ${usd(x.dn.diagnostico_num?.acumulado, { signo: true })} y se esperaban ${usd(x.dn.diagnostico_num?.esperado, { signo: true })}.`;
  if (x.g === "papel" || x.g === "cerca") return `Le faltan ${Math.max(0, 30 - x.evo)} operaciones en papel${x.px ? `, ${duracion(x.px)} a su ritmo` : ""}.`;
  if (x.g === "escalar") return "Ya tiene todo lo que se le pedía.";
  if (x.g === "retirada") return "Ya no se sigue.";
  return "Sin papel ni demo todavía.";
}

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

// el título de cada gráfico dice la conclusión, no el nombre del gráfico
export function diceCurva(x, s) {
  const y = x.y || [], g = y.filter((v) => v > 0).length;
  return `${g === y.length ? `Ganó los ${y.length} años` : `Ganó ${g} de ${y.length} años`}. Su peor caída fue de ${usd(Math.abs(s.stats.dd))}.`;
}
export function dicePapel(x, s) {
  const k = s.papel.length, b = s.banda, ac = s.papel.reduce((t, p) => t + p.pnl, 0);
  if (!s.evidencia?.ops) return "Todavía no opera en papel.";
  if (x.g === "alerta" || !b) return x.g === "alerta" ? "En papel va peor de lo normal." : "Cómo le va en papel";
  const i = Math.min(k, b.p50.length) - 1, techo = 2 * b.p50[i] - b.p5[i];
  return ac > techo ? "En papel va mejor de lo normal." : ac < b.p5[i] ? "En papel va por debajo de lo normal." : `En papel va dentro de lo normal${ac > b.p50[i] ? ", por encima de lo esperado" : ""}.`;
}
