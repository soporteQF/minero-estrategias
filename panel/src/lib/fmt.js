const nf0 = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export const MESES_CORTOS = MESES;

export function usd(n, { signo = false, decimales = 0 } = {}) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const a = Math.abs(n);
  const s = decimales ? nf2.format(a) : nf0.format(Math.round(a));
  const pre = n < 0 ? "−" : signo && n > 0 ? "+" : "";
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

export function signoClase(n) {
  if (n > 0) return "up";
  if (n < 0) return "down";
  return "muted";
}

let TITULOS = {};
export function ponerTitulos(t) {
  TITULOS = t || {};
}

// nombre en español para mostrar; el id interno queda como dato secundario
export function nombreBonito(n) {
  if (n && TITULOS[n]) return TITULOS[n];
  if (n && n.startsWith("gen_")) return "Candidata descartada";
  return (n || "").replace(/_afinada$/, " (afinada)").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
}

// "Zona de ruido M5 · compras de mediodía" -> { titulo: "Zona de ruido M5", detalle: "compras de mediodía" }
export function partesNombre(n) {
  const t = nombreBonito(n);
  const i = t.indexOf(" · ");
  if (i < 0) return { titulo: t, detalle: "" };
  return { titulo: t.slice(0, i), detalle: t.slice(i + 3) };
}

export const ETAPAS = [
  { n: 1, t: "Examen y ciego", s: "16 pruebas y 2024 en adelante" },
  { n: 2, t: "Papel o demo", s: "demo corta, o 30 operaciones en papel" },
  { n: 3, t: "1 micro o evaluación barata", s: "la demo cuadra, o el papel la confirma" },
  { n: 4, t: "Escalar tamaño", s: "90 operaciones y sigue igual" },
];

export function etapaDe(s) {
  if (s.estado === "retirada") return 0;
  return s.evidencia?.etapa || 2;
}

// camino corto: pasó los años que nadie usó y le toca (o ya hizo) la demo
export const enDemo = (s) => s.estado !== "retirada" && s.evidencia?.ruta === "corta" && etapaDe(s) === 2;

export function demoTexto(d) {
  if (!d) return "";
  if (d.estado === "por_empezar") return "por empezar";
  if (d.estado === "cumple") return "cuadra con el minero";
  if (d.estado === "no_cuadra") return "no cuadra todavía";
  if (d.estado === "en_alerta") return "espera a salir de alerta";
  return "en curso";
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

export function idDe(n) {
  return n && n.startsWith("gen_") ? n.slice(4) : null;
}

export function estadoDe(s) {
  if (s.estado === "retirada") return { clase: "retirada", texto: "Retirada", punto: "down" };
  if (s.diagnostico === "alerta") return { clase: "alerta", texto: "En alerta", punto: "warn" };
  if (s.estado === "confirmada") return { clase: "confirmada", texto: (s.evidencia?.etapa || 3) >= 4 ? "Escalar" : "Consistente", punto: "up" };
  if (enDemo(s)) return { clase: "viva", texto: s.evidencia.demo?.estado === "por_empezar" ? "Lista para demo" : "En demo", punto: "up" };
  if (s.estado === "viva") return { clase: "viva", texto: "Viva", punto: "up" };
  return { clase: "incubando", texto: "Incubando", punto: "up" };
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
