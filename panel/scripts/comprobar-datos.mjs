// Comprueba que al repartir los datos no se pierde ni cambia ningún número: rehace datos.json con las partes.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const aqui = dirname(fileURLToPath(import.meta.url));
const leer = (r) => JSON.parse(readFileSync(resolve(aqui, r), "utf8"));
const D = leer("../../estado/panel/datos.json"), p = (r) => leer(`../public/d/${r}`);
const base = p("base.json"), m = p("minero.json"), c = p("carteras.json"), b = p("busquedas.json"), a = p("afinar.json"), u = p("usos.json");
const mal = [];
const ver = (q, x, y) => { if (JSON.stringify(x) !== JSON.stringify(y)) mal.push(q); };
D.estrategias.forEach((s) => ver(`estrategia ${s.nombre}`, p(`e/${s.nombre}.json`).activa, s));
D.biblioteca.items.forEach((x) => ver(`guardada ${x.nombre}`, p(`e/${x.nombre}.json`).guardada, x));
["corridas", "eventos", "datos", "config", "aprendizaje", "mercado", "titulos"].forEach((k) => ver(k, m[k], D[k]));
["carteras", "cartera", "correlacion", "fechas", "periodos"].forEach((k) => ver(k, c[k], D[k]));
ver("busquedas", b.busquedas, D.busquedas.map(({ log, ...x }) => x));
ver("afinar", a.afinar, D.afinar);
// el índice: cada cifra contra su origen
const est = new Map(D.estrategias.map((s) => [s.nombre, s]));
base.lista.forEach((x) => {
  const s = est.get(x.n);
  if (!s) return;
  ver(`papel ${x.n}`, x.pap, s.papel.reduce((t, q) => t + q.pnl, 0));
  ver(`años ${x.n}`, x.y, base.anios.map((y) => s.meses.filter(([k]) => Math.floor(k / 100) === y).reduce((t, [, v]) => t + v, 0)));
  ver(`grupo ${x.n}`, x.g === "micro", s.estado !== "retirada" && s.diagnostico !== "alerta" && s.evidencia.etapa === 3);
});
D.biblioteca.items.filter((x) => x.usos).forEach((x) => (x.usos.firmas || []).forEach((f, i) => {
  const [k, e, g] = u.usos[x.nombre].f[i];
  ver(`usos ${x.nombre} ${f.regla}`, [u.firmas[k].regla, e?.[1], g?.[1]], [f.regla, f.evaluacion?.pasa_pct, f.fondeada?.cobrado]);
}));
if (mal.length) { console.error(`NO CUADRA: ${mal.slice(0, 20).join("; ")}`); process.exit(1); }
console.log(`cuadra: ${D.estrategias.length} activas y ${D.biblioteca.items.length} guardadas, iguales a datos.json`);
