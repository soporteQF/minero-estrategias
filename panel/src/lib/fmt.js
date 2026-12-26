const nf0 = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export const MESES_CORTOS = MESES;

export function usd(n, { signo = false, decimales = 0 } = {}) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const a = Math.abs(n);
  const s = decimales ? nf2.format(a) : nf0.format(Math.round(a));
  const pre = n < 0 ? "−\u2060" : signo && n > 0 ? "+" : ""; // el signo no se separa de la cifra al cambiar de renglón
  return `${pre}$${s}`;
}

export function num(n, d = 0) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("es-PE", { minimumFractionDigits: d, maximumFractionDigits: d }).format(n);
}

export function pct(n, d = 1, signo = false) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const pre = signo && n > 0 ? "+" : n < 0 ? "−" : "";
  return `${pre}${num(Math.abs(n), d)}%`;
}

export function fechaInt(t) {
  const y = Math.floor(t / 10000), m = Math.floor(t / 100) % 100, d = t % 100;
  return new Date(Date.UTC(y, m - 1, d, 12));
}

export function fecha(t, conAnio = true) {
  if (!t) return "—";
  const d = typeof t === "number" ? fechaInt(t) : new Date(t.replace(" ", "T"));
  const s = `${d.getUTCDate()} ${MESES[d.getUTCMonth()]}`;
  return conAnio ? `${s} ${d.getUTCFullYear()}` : s;
}

export function fechaHora(s) {
  if (!s) return "—";
  const [f, h] = s.split(" ");
  const [y, m, d] = f.split("-").map(Number);
  return `${d} ${MESES[m - 1]} ${y}${h ? " · " + h.slice(0, 5) : ""}`;
}

// el minero guarda sus horas en UTC; aquí se leen en hora de Lima, que no cambia en verano
export function horaLima(s) {
  const m = /^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/.exec(s || "");
  if (!m) return fechaHora(s);
  const d = new Date(Date.UTC(+m[1], m[2] - 1, +m[3], +m[4] - 5, +m[5]));
  return fechaHora(d.toISOString().slice(0, 16).replace("T", " "));
}

// solo al mostrar: los nombres guardados no llevan tilde
export const conTildes = (t) => (t || "").replace(/\b([Mm])aximo\b/g, "$1áximo").replace(/\b([Cc])ontinuacion\b/g, "$1ontinuación");

let TITULOS = {};
export function ponerTitulos(t) {
  TITULOS = { ...TITULOS, ...t };
}

// nombre en español para mostrar; el id interno queda como dato secundario
export function nombreBonito(n) {
  if (n && TITULOS[n]) return conTildes(TITULOS[n]);
  if (n && n.startsWith("gen_")) return "Candidata descartada";
  return conTildes((n || "").replace(/_afinada$/, " (afinada)").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()));
}

// "Zona de ruido M5 · compras de mediodía" -> { titulo: "Zona de ruido M5", detalle: "compras de mediodía" }
export function partesNombre(n) {
  const t = nombreBonito(n);
  const i = t.indexOf(" · ");
  if (i < 0) return { titulo: t, detalle: "" };
  return { titulo: t.slice(0, i), detalle: t.slice(i + 3) };
}

export function duracion(ses) {
  if (ses === null || ses === undefined) return "—";
  if (ses <= 0) return "ya";
  const sem = ses / 5;
  if (sem < 10) return `${Math.max(1, Math.round(sem))} ${Math.round(sem) === 1 ? "semana" : "semanas"}`;
  const meses = ses / 21;
  if (meses < 18) return `${Math.round(meses)} meses`;
  return `${num(ses / 252, 1)} años`;
}

export function hace(iso) {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.round(ms / 60000);
  if (m < 1) return "ahora";
  if (m < 60) return `hace ${m} min`;
  const h = Math.round(m / 60);
  if (h < 48) return `hace ${h} h`;
  return `hace ${Math.round(h / 24)} días`;
}

export function textoDiag(s) {
  const d = s.diagnostico_num;
  if (!d) return s.diagnostico_texto || "";
  const a = usd(d.acumulado, { signo: true }), e = usd(d.esperado, { signo: true });
  if (s.diagnostico === "alerta")
    return `Lleva ${a} en ${d.sesiones} sesiones, cuando lo esperado era ${e}. Su caída de ${usd(d.caida)} ya pasa el límite de alerta (${usd(d.caida_alerta)}). El minero la retira si la caída llega a ${usd(d.caida_retiro)} o si el acumulado baja de ${usd(d.retiro)}.`;
  if (s.diagnostico === "retirada")
    return `Retirada: llevaba ${a} en ${d.sesiones} sesiones (esperado ${e}) y su caída llegó a ${usd(d.caida)}.`;
  return `Lleva ${a} en ${d.sesiones} sesiones, frente a ${e} esperado. Su caída de ${usd(d.caida)} está dentro de lo normal (alerta en ${usd(d.caida_alerta)}).`;
}

export const mercado = (x) => `${x.s || x.simbolo} · ${velas(x.tf)}`;
export const velas = (tf) => (tf === "H1" ? "1 hora" : `${(tf || "").replace("M", "")} min`);

// "FTMO FTMO Challenge 2-Step 50K (CFD)" -> "Challenge 2-Step 50K"; "Combine 50K -> Express Funded" -> "Combine 50K"
export function programa(f) {
  let p = (f.programa || "").replace(/\s*->.*$/, "").replace(/\s*\([^)]*\)/g, "").trim();
  if (p.toLowerCase().startsWith((f.firma || "").toLowerCase())) p = p.slice(f.firma.length).trim();
  return p;
}

export function manejo(m) {
  if (!m) return "—";
  const p = [`${m.micros} ${m.micros === 1 ? "micro" : "micros"}`];
  if (m.stop_dia) p.push(`para si pierde ${usd(m.stop_dia)} en el día`);
  if (m.meta_dia) p.push(`para si gana ${usd(m.meta_dia)}`);
  return p.join(", ");
}
