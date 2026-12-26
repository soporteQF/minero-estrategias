import { num, usd, velas } from "./fmt.js";

// Traduce las reglas de una estrategia a un dibujo y a tres frases. Solo dice lo que está en sus reglas.
const PUNTO = { NQ: 2, ES: 5, YM: 0.5 }; // dólares por punto con 1 micro
const hoja = (e) => (!e ? [] : e.y ? e.y.flatMap(hoja) : e.o ? e.o.flatMap(hoja) : [e]);
const lados = (c) => { const k = ["gt", "xa", "lt", "xb"].find((q) => c[q]); return k ? [k, c[k][0], c[k][1], c.atr || 0] : [null]; };

// contra qué nivel se mide el precio: [cómo se llama en el dibujo, cómo se dice]
const NIVEL = {
  noise_up: () => ["Zona normal del día", "la zona normal: lo que el precio suele moverse a esa hora"],
  pdh: () => ["Máximo de ayer", "el máximo de ayer"],
  onh: () => ["Máximo de la noche", "el máximo de la noche"],
  or_high: (z) => [`Máximo de los primeros ${z.min} min`, `el máximo de los primeros ${z.min} minutos`],
  donch_hi: (z) => [`Máximo de ${z.n} velas`, `el máximo de las ${z.n} velas anteriores`],
  rth_open: () => ["Apertura de las 9:30", "la apertura de las 9:30"],
  high: () => ["Máximo de la vela", "el máximo de esa vela"],
  previa_h: () => ["Techo de la caja previa", "el techo de la caja de los 90 minutos antes de abrir"],
};
const ESPECIAL = {
  cisd: { f: "barrido", nivel: "Mínimo de la hora anterior", entra: "cuando la vela de 1 hora perfora el mínimo de la anterior y cierra otra vez dentro: el barrido falló." },
  vww: { f: "retesteo", nivel: "Banda del VWAP", entra: "cuando el precio, ya instalado sobre la banda del VWAP, vuelve a tocarla y cierra otra vez encima." },
  orv: { f: "retesteo", nivel: "VWAP", entra: "cuando, pasada la primera hora, el precio vuelve cerca del VWAP sin cerrar debajo y retoma la subida." },
  dual: { f: "retesteo", nivel: "Los dos VWAP", entra: "cuando la tendencia ya es alcista, el precio retrocede y una vela vuelve a cerrar sobre los dos VWAP." },
  emv: { f: "cruce", nivel: "VWAP", entra: "cuando la media de 9 velas cruza el VWAP hacia arriba y una vela cierra sobre las dos." },
  aper: { f: "ruptura", nivel: "Techo de los 5 min previos", entra: "cuando, recién abierto el mercado, una vela cierra sobre el techo previo y el precio ya se alejó más de lo normal." },
  previa: { f: "ruptura", nivel: "Techo de la caja previa", entra: "al romper el techo de la caja de los 90 minutos antes de abrir, si la caja no es demasiado ancha." },
};
const BAJO = (z) => ({ vwap: "el VWAP, el precio medio del día", vwap_eth: "el VWAP de 24 horas", noise_up: "la zona normal", ema: `la media de ${z.n} velas` })[z.i] || "la banda del VWAP";
const n1 = (v) => num(v, 1).replace(/\.0$/, "");
const junta = (xs, u = "o") => (xs.length < 2 ? xs[0] : `${xs.slice(0, -1).join(", ")} ${u} ${xs.at(-1)}`);

export function opera(s) {
  const p = s?.spec, cs = hoja(p?.entrada_larga);
  if (!cs.length || !p.stop) return null;
  const vela = velas(s.tf).replace(/^velas de /, ""), stopEnt = p.orden?.tipo === "stop" ? p.orden.nivel : null;
  let f = "ruptura", nivel, entra;
  const esp = cs.map((c) => ESPECIAL[lados(c)[1]?.i]).find(Boolean);
  if (esp) ({ f, nivel, entra } = esp);
  else {
    // el nivel más alto que tiene que superar el cierre; la zona normal manda si está
    const ns = cs.map(lados).filter(([k, a, b]) => (k === "gt" || k === "xa") && a.i === "close" && NIVEL[b?.i]);
    const m = ns.find(([, , b]) => b.i === "noise_up") || ns.find(([k]) => k === "xa") || ns[0];
    if (!m) return null;
    const [t, d] = NIVEL[m[2].i](m[2]);
    nivel = t;
    if (m[2].i === "noise_up") f = "zona";
    entra = `cuando una vela de ${vela} cierra ${m[2].i === "rth_open" ? "bien por encima de" : f === "zona" ? "fuera de" : m[3] > 0.3 ? "con holgura sobre" : "sobre"} ${d}.`;
    if (stopEnt) entra = entra.replace(/\.$/, `, y el precio supera después ${NIVEL[stopEnt.i]?.(stopEnt)[1] || "ese máximo"}.`);
  }
  const t = p.stop, us = PUNTO[s.simbolo];
  const stop = t.pts ? `a ${num(t.pts)} puntos.${us ? ` Si lo toca, pierdes unos ${usd(t.pts * us)} con 1 micro.` : ""}`
    : t.atr && !t.nivel ? `a ${n1(t.atr)} veces lo que mide una vela normal.`
    : t.pct ? `a ${num(t.pct, 2)} % del precio de entrada.`
    : t.nivel?.i === "orv_st" ? "a la mitad del rango de la primera hora." : f === "barrido" ? "detrás del extremo del barrido." : "detrás del punto donde retrocedió.";
  const o = p.objetivo, sale = [], parcial = p.gestion?.parcial?.[0];
  const antes = parcial ? `cierra ${parcial.frac === 0.5 ? "la mitad" : `el ${num(100 * parcial.frac, 0)} %`} al ganar ${n1(parcial.r)} veces lo arriesgado, y el resto ` : "";
  if (o?.r) sale.push(`al ganar ${n1(o.r)} veces lo arriesgado`); else if (o?.nivel) sale.push("al llegar a su objetivo, medido con el mismo movimiento");
  if (p.trailing) sale.push("con un stop que va siguiendo al precio");
  const b = [...new Set(hoja(p.salida_larga).map(lados).filter(([k]) => k).map(([, , z]) => BAJO(z)))];
  if (b.length) sale.push(`si una vela cierra bajo ${junta(b)}`);
  const cierre = p.sesion.cierre.replace(/^0/, "");
  return {
    f, nivel, entra: entra + (p.lados === "ambos" ? " Hacia abajo es igual, en venta." : ""), stop,
    sale: sale.length ? `${antes}${junta(sale)}. Si no, a las ${cierre}.` : `a las ${cierre}, sin objetivo: deja correr la ganancia.`,
    r: o?.r || null, vuelve: hoja(p.salida_larga).some((c) => lados(c)[2]?.i === "noise_up"), desde: p.sesion.inicio.replace(/^0/, ""), hasta: p.sesion.ultima_entrada.replace(/^0/, ""), cierre, otras: Math.max(0, (s.reglas?.entrada?.length || 1) - 1),
  };
}
