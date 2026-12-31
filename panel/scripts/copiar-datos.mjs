// Prepara los datos del panel antes de compilar. estado/panel/datos.json no se toca: aquí se reparte en
// archivos pequeños para que el panel baje solo lo que muestra (antes bajaba los 3 MB al abrir).
//   d/base.json       lo justo para Hoy y la lista de Estrategias
//   d/usos.json       puntajes por capital propio, evaluación y cuenta fondeada
//   d/e/<nombre>.json todo lo de una estrategia (activa o guardada)
//   d/carteras.json, d/minero.json, d/busquedas.json, d/afinar.json
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const aqui = dirname(fileURLToPath(import.meta.url));
const origen = resolve(aqui, "../../estado/panel/datos.json");
const pub = resolve(aqui, "../public");
if (!existsSync(origen)) {
  console.error("No encuentro estado/panel/datos.json. Corre: python -m minero.panel");
  process.exit(1);
}
const D = JSON.parse(readFileSync(origen, "utf8"));
const dir = resolve(pub, "d");
rmSync(dir, { recursive: true, force: true });
rmSync(resolve(pub, "datos.json"), { force: true });
mkdirSync(resolve(dir, "e"), { recursive: true });
const pesos = [];
const guardar = (ruta, x) => {
  const t = JSON.stringify(x);
  writeFileSync(resolve(dir, ruta), t);
  if (!ruta.startsWith("e/")) pesos.push(`${ruta} ${Math.round(t.length / 1024)} KB`);
};

const ANIOS = Array.from({ length: 10 }, (_, i) => Math.floor(D.fechas.at(-1) / 10000) - 9 + i);
const porAnio = (meses) => {
  const y = {};
  meses.forEach(([ym, v]) => { const a = Math.floor(ym / 100); y[a] = (y[a] || 0) + v; });
  return ANIOS.map((a) => y[a] || 0);
};
const guardadas = D.biblioteca?.items || [];
const bibDe = new Map(guardadas.map((x) => [x.nombre, x]));
const suma = (xs, k) => xs.reduce((t, x) => t + (x[k] || 0), 0);

// los cuatro sellos: 1 ganado, 0 falta, 0.5 en duda, -1 no pasó, null sin datos
const LIMPIA = { pasa: 1, duda: 0.5, no_pasa: -1 };
const sellos = (s, b) => {
  const v = s || b;
  const obl = (s?.validacion?.pruebas || []).filter((p) => !p.informativa);
  const examen = s ? obl.length > 0 && obl.every((x) => x.pasa) : true; // a la biblioteca solo entra lo que aprobó
  const ev = s?.evidencia || {};
  return [examen ? 1 : -1, LIMPIA[v.validacion_limpia?.veredicto] ?? null, (ev.etapa || 0) >= 3 && ev.ops >= (ev.min_ops || 30) ? 1 : 0, ev.demo?.estado === "cumple" ? 1 : 0];
};
const grupo = (s) => {
  if (!s) return "guardada";
  if (s.estado === "retirada") return "retirada";
  if (s.diagnostico === "alerta") return "alerta";
  const e = s.evidencia?.etapa || 2;
  if (e >= 4) return "escalar";
  if (e === 3) return "micro";
  return s.evidencia?.ruta === "corta" ? "demo" : "papel";
};
const hermanos = (u) => Object.entries(u?.hermanos || {}).map(([k, v]) => [k, v.aguanta ? 1 : 0]);

// minicurva de las listas: los últimos 3 años en 44 puntos y desde cuál va en papel
const minicurva = (s) => {
  const e = s.equity.slice(-756), n = e.length, N = 44, v = Array.from({ length: N }, (_, i) => Math.round(e[Math.round((i * (n - 1)) / (N - 1))]));
  const ip = D.fechas.slice(-756).findIndex((t) => t >= s.alta);
  return [v, Math.max(0, Math.min(N - 2, Math.round(((ip < 0 ? n - 1 : ip) / (n - 1)) * (N - 1))))];
};
// reglas de las evaluaciones de una sola fase, para dibujar el camino a la meta
const dirReglas = resolve(aqui, "../../reglas");
const reglasEval = {};
if (existsSync(dirReglas)) readdirSync(dirReglas).filter((f) => f.endsWith(".json")).forEach((f) => {
  const r = JSON.parse(readFileSync(resolve(dirReglas, f), "utf8")), z = r.fases;
  if (z?.length !== 1) return;
  const d = z[0].drawdown, p = z[0].perdida_diaria;
  reglasEval[r.id] = { obj: z[0].objetivo, dd: d.monto, sigue: /trailing/.test(d.tipo), lock: d.lock_ganancia ?? null, dia: p?.monto || 0, dia_quema: !!p && p.tipo !== "pausa", cons: z[0].consistencia || 0, min: z[0].dias_min || 0 };
});

const nombres = [...new Set([...D.estrategias.map((s) => s.nombre), ...guardadas.map((x) => x.nombre)])];
const est = new Map(D.estrategias.map((s) => [s.nombre, s]));
const lista = nombres.map((n) => {
  const s = est.get(n), b = bibDe.get(n), v = s || b, ev = s?.evidencia || {};
  const x = {
    n, t: v.titulo || D.titulos[n] || n, s: v.simbolo, tf: v.tf, c: s?.clase || D.datos.find((d) => d.sym === v.simbolo)?.clase || "indices",
    g: grupo(s), se: sellos(s, b), f: b?.familia, h: hermanos(b?.usos), i: v.pine?.codigo_indicador ? 1 : 0, p: v.pine?.codigo ? 1 : 0,
  };
  if (s) {
    const d = ev.demo;
    Object.assign(x, {
      y: porAnio(s.meses), q: minicurva(s), a: s.alta, ops: suma(s.papel, "ops"), pap: suma(s.papel, "pnl"), ses: s.papel.length, evo: ev.ops || 0,
      pc: ev.sesiones ? ev.p_consistencia : null, mu: ev.mu_papel ?? null, me: ev.mu_esperado ?? null, e: ev.etapa || 2,
      px: (ev.etapa || 2) <= 2 ? ev.sesiones_para_etapa3 : ev.etapa === 3 ? ev.sesiones_para_etapa4 : null,
      d: d && ev.ruta === "corta" ? [d.sesiones || 0, d.min_sesiones, d.ops || 0, d.min_ops, d.estado] : null,
      dn: s.diagnostico === "alerta" ? { diagnostico: s.diagnostico, diagnostico_num: s.diagnostico_num, diagnostico_texto: s.diagnostico_texto } : undefined,
    });
  } else {
    x.y3 = ["IS", "OOS", "CIEGO"].map((k) => b.resumen?.[k]?.neto_anual ?? null);
  }
  return x;
});
const ult = D.corridas[0];
guardar("base.json", {
  generado: D.generado, sesion: D.fechas.at(-1), anios: ANIOS, lista,
  corrida: ult && { inicio: ult.inicio, fin: ult.fin, modo: ult.modo },
  familias: new Set(guardadas.map((x) => x.familia)).size,
});

// puntajes por uso, sin repetir los nombres de las firmas en cada estrategia
const reglas = new Map();
guardadas.forEach((x) => (x.usos?.firmas || []).forEach((f) => { if (!reglas.has(f.regla)) reglas.set(f.regla, { regla: f.regla, firma: f.firma, programa: f.programa, mercado: f.mercado }); }));
const orden = [...reglas.keys()];
guardar("usos.json", {
  firmas: [...reglas.values()],
  usos: Object.fromEntries(guardadas.filter((x) => x.usos).map((x) => [x.nombre, {
    o: x.ops_semana, r: x.usos.real,
    f: (x.usos.firmas || []).map((f) => [orden.indexOf(f.regla),
      f.evaluacion && [f.evaluacion.puntaje, f.evaluacion.pasa_pct, f.evaluacion.ses, f.evaluacion.quema_pct, f.evaluacion.manejo],
      f.fondeada && [f.fondeada.puntaje, f.fondeada.cobrado, f.fondeada.cobra_pct, f.fondeada.quema_pct, f.fondeada.manejo]]),
  }])),
});

nombres.forEach((n) => {
  const s = est.get(n), b = bibDe.get(n);
  guardar(`e/${n}.json`, { nombre: n, activa: s || null, guardada: b || null, fechas: s ? D.fechas : null, periodos: D.periodos, reglas: s ? reglasEval : undefined });
});

// las que sigue el minero, por meses: la curva [cierre, máximo, mínimo], su peor caída y lo que muestran las listas
const seguida = (s) => {
  const u = bibDe.get(s.nombre)?.usos?.real || {}, hay = s.papel.length >= 10 && s.banda; let t = 0;
  return { an: u.anual_por_micro_ciego ?? null, cap: u.capital_por_micro ?? null, esp: s.diagnostico_num?.esperado ?? null,
    pp: s.papel.map((p) => Math.round((t += p.pnl))), p50: hay ? s.banda.p50.slice(0, s.papel.length).map(Math.round) : null };
};
const cortes = []; let am = 0;
D.fechas.forEach((f, i) => { const q = Math.floor(f / 100); if (q !== am) { cortes.push([q, i]); am = q; } });
guardar("meses.json", {
  m: cortes.map(([q]) => q), ciego: cortes.findIndex(([q]) => q >= Math.floor(D.periodos.CIEGO[0] / 100)),
  e: Object.fromEntries(D.estrategias.map((s) => [s.nombre, cortes.map(([, a], i) => { const z = s.equity.slice(Math.max(0, a - 1), cortes[i + 1]?.[1] ?? s.equity.length); return [Math.round(z.at(-1)), Math.round(Math.max(...z)), Math.round(Math.min(...z))]; })])),
  x: Object.fromEntries(D.estrategias.map((s) => [s.nombre, seguida(s)])),
  dd: Object.fromEntries(D.estrategias.map((s) => { let t = 0, d = 0; s.equity.forEach((v) => { t = Math.max(t, v); d = Math.max(d, t - v); }); return [s.nombre, Math.round(d)]; })),
});

const enCarteras = new Set((D.carteras?.carteras || []).flatMap((k) => k.estrategias));
// el equipo del director (minero/director.py), si ya se calculó
const equipo = resolve(aqui, "../../estado/resultados/director.json");
if (existsSync(equipo)) guardar("equipo.json", JSON.parse(readFileSync(equipo, "utf8")));
guardar("carteras.json", {
  carteras: D.carteras, cartera: D.cartera, correlacion: D.correlacion, fechas: D.fechas, periodos: D.periodos,
  curvas: Object.fromEntries(D.estrategias.filter((s) => enCarteras.has(s.nombre)).map((s) => [s.nombre, s.equity])),
});
guardar("minero.json", { corridas: D.corridas, eventos: D.eventos, datos: D.datos, config: D.config, aprendizaje: D.aprendizaje, mercado: D.mercado, titulos: D.titulos });
// qué candidatas acabaron siguiéndose en papel (por nombre o por el id que guarda su descripción)
const enRegistro = {};
D.estrategias.forEach((s) => {
  enRegistro[s.nombre] = s.nombre;
  const m = (s.descripcion || "").match(/gen_[0-9a-f]{10}/);
  if (m) enRegistro[m[0]] = s.nombre;
});
guardar("busquedas.json", { busquedas: D.busquedas.map(({ log, ...b }) => b), registro: enRegistro, activas: D.estrategias.length });
guardar("afinar.json", { afinar: D.afinar, fechas: D.fechas, periodos: D.periodos, originales: Object.fromEntries((D.afinar || []).map((a) => [a.base, est.get(a.base)?.equity]).filter(([, v]) => v)) });

// los scripts de TradingView van aparte: el panel baja solo el que se copia
const pine = resolve(aqui, "../../estado/pine");
const pineSal = resolve(pub, "pine");
rmSync(pineSal, { recursive: true, force: true });
mkdirSync(pineSal, { recursive: true });
const scripts = existsSync(pine) ? readdirSync(pine).filter((f) => f.endsWith(".pine")) : [];
scripts.forEach((f) => copyFileSync(resolve(pine, f), resolve(pineSal, `${f}.txt`)));
console.log(`datos repartidos: ${pesos.join(", ")}, ${nombres.length} estrategias, ${scripts.length} scripts de TradingView`);
