import { useMemo, useState } from "react";
import { motion } from "motion/react";
import { Check, Minus, X, Hourglass, ArrowRight, Info } from "lucide-react";
import { scaleLinear } from "d3-scale";
import { line, area, curveMonotoneX } from "d3-shape";
import { useEnVista } from "../lib/vista";
import { useTamano } from "../lib/hooks";
import { Panel, Insignia, Segmentado, EASE } from "../ui/base";
import { usd, num, pct, duracion } from "../lib/fmt";

const VERDE = "#2ee6a6", ROJO = "#ff5d73", AMBAR = "#f5b544";

/* ---------------- rachas: cuántas pérdidas seguidas esperar y cuánto cuestan ---------------- */
function Rachas({ r }) {
  const enVista = useEnVista();
  if (!r) return <p className="muted">Todavía no hay operaciones suficientes para medirlo.</p>;
  const n = Math.max(r.mala, 1);
  return (
    <div className="racha">
      <div className="racha-cifras">
        <div>
          <div className="etq">En un año normal</div>
          <div className="racha-n num">{r.tipica}<small>seguidas</small></div>
          <div className="num down">{usd(r.usd_tipica)}</div>
        </div>
        <div>
          <div className="etq">En un año malo (1 de cada 20)</div>
          <div className="racha-n num">{r.mala}<small>seguidas</small></div>
          <div className="num down">{usd(r.usd_mala)}</div>
        </div>
      </div>
      <div className="racha-fila" role="img" aria-label={`${r.tipica} pérdidas seguidas es lo normal; hasta ${r.mala} en un año malo`}>
        {Array.from({ length: n }, (_, i) => (
          <motion.i key={i} className={i < r.tipica ? "normal" : "malo"} initial={{ opacity: 0, scale: 0.4 }} animate={enVista ? { opacity: 1, scale: 1 } : undefined}
            transition={{ delay: 0.1 + i * 0.035, duration: 0.4, ease: EASE }} />
        ))}
      </div>
      <p className="racha-txt">Gana {num(r.acierto, 0)} de cada 100 operaciones, unas {num(r.ops_anio)} al año. Con esos números, {r.tipica} pérdidas seguidas no significan que esté rota. La más larga de su historial fue de {r.vista}.</p>
    </div>
  );
}

/* ---------------- pruebas y nivel de confianza ---------------- */
function Nivel({ t, v, minimo, falta, detalle, i }) {
  const enVista = useEnVista();
  const ok = v !== null && v !== undefined && v >= minimo;
  const col = v === null || v === undefined ? "rgba(255,255,255,0.2)" : ok ? VERDE : AMBAR;
  return (
    <div className="nivel">
      <div className="nivel-cab"><span>{t}</span><b className="num" style={{ color: v == null ? "var(--dim)" : col }}>{v == null ? falta || "—" : `${num(v, 0)} %`}</b></div>
      <div className="nivel-riel">
        {v != null && <motion.div initial={{ width: 0 }} animate={enVista ? { width: `${Math.max(2, Math.min(100, v))}%` } : undefined} transition={{ duration: 1, ease: EASE, delay: 0.15 + i * 0.08 }} style={{ background: `linear-gradient(90deg, ${col}44, ${col})` }} />}
        <i style={{ left: `${minimo}%` }} />
      </div>
      <div className="nivel-det">{detalle}</div>
    </div>
  );
}

const LIMPIA = {
  pasa: { t: "Validación en años que nadie usó: pasa", I: Check },
  duda: { t: "Validación en años que nadie usó: en duda", I: Minus, x: "No es un fallo: esos años no bastan para confirmarla ni para descartarla." },
  no_pasa: { t: "Validación en años que nadie usó: no pasa", I: X, x: "En esos años no se sostuvo." },
};
const CONF = { alto: "alta", medio: "media", bajo: "baja" };

export function Limpia({ v, clase }) {
  if (!v) {
    const sin = clase !== "indices";
    return (
      <div className="limpia pendiente">
        <div className="limpia-ic"><Hourglass size={15} /></div>
        <div><b>Validación en años que nadie usó: {sin ? "no disponible" : "pendiente"}</b>
          <span>{sin ? "No hay datos guardados de esos años para este mercado." : "Una sola prueba con datos guardados aparte. Aparecerá aquí cuando se haga."}</span></div>
      </div>
    );
  }
  const k = LIMPIA[v.veredicto] || LIMPIA.duda;
  return (
    <div className={`limpia ${v.veredicto}`}>
      <div className="limpia-ic"><k.I size={15} strokeWidth={2.6} /></div>
      <div className="limpia-cuerpo">
        <b>{k.t}</b>
        {k.x && <span>{k.x}</span>}
        <dl className="limpia-datos">
          <div><dt>Periodo</dt><dd>{v.periodo}</dd></div>
          <div><dt>Operaciones</dt><dd className="num">{num(v.ops)}</dd></div>
          <div><dt>Factor de beneficio</dt><dd className={`num ${v.pf >= 1 ? "" : "down"}`}>{num(v.pf, 2)}</dd></div>
          <div><dt>Confianza total</dt><dd>{CONF[v.confianza] || "sin nota"}</dd></div>
        </dl>
        {!CONF[v.confianza] && <span>Es una versión de otra estrategia: se comparó con ella y no recibe nota propia.</span>}
      </div>
    </div>
  );
}

function Confianza({ s }) {
  const v = s.validacion || {}, ev = s.evidencia || {};
  const obl = (v.pruebas || []).filter((p) => !p.informativa);
  const pasan = obl.filter((p) => p.pasa).length;
  const fallan = obl.filter((p) => !p.pasa);
  const vl = s.validacion_limpia;
  return (
    <div className="conf">
      <div className="conf-pruebas">
        <div className="conf-cuadros">{obl.map((p) => <i key={p.prueba} className={p.pasa ? "ok" : "no"} title={`${p.prueba}: ${p.pasa ? "pasa" : "no pasa"}`} />)}</div>
        <div><b className="num">{pasan} de {obl.length}</b> pruebas pasadas{fallan.length ? <span className="muted">. No pasa: {fallan.map((p) => p.prueba).join("; ")}</span> : <span className="muted">. Ninguna fallada.</span>}</div>
      </div>
      <Nivel i={0} t="Que tenga ventaja de verdad" v={ev.p_positiva != null ? 100 * ev.p_positiva : null} minimo={100 * (ev.liston_etapa3 || 0.95)} detalle="Con su historial desde 2022 y lo que lleva en papel." />
      <Nivel i={1} t="Que no sea suerte de tanto buscar" v={v.sharpe_deflactado != null ? 100 * v.sharpe_deflactado : null} minimo={95} detalle={v.pruebas_contadas > 1 ? `Descontando ${num(v.pruebas_contadas)} estrategias probadas. Solo informa.` : "No salió de la búsqueda masiva. Solo informa."} />
      <Nivel i={2} t="Que el papel se parezca a su historial" v={ev.sesiones ? 100 * ev.p_consistencia : null} falta="sin papel aún" minimo={5} detalle="Por debajo de 5 % entra en alerta; por debajo de 1 % se retira." />
      <Limpia v={vl} clase={s.clase} />
    </div>
  );
}

/* ---------------- antes y después ---------------- */
const FILAS = [
  { k: "neto_anual", t: "Gana al año", f: (x) => usd(x), mas: true },
  { k: "dd", t: "Peor caída", f: (x) => usd(x), mas: true },
  { k: "sharpe", t: "Ganancia por riesgo", f: (x) => num(x, 2), mas: true },
  { k: "acierto", t: "Acierto", f: (x) => pct(x, 0), mas: null },
  { k: "racha", t: "Racha en un año malo", f: (x) => `${x}`, mas: false },
  { k: "usd_racha", t: "Lo que cuesta esa racha", f: (x) => usd(x), mas: true },
  { k: "ops_anio", t: "Operaciones al año", f: (x) => num(x), mas: null },
];
const dato = (f, k) => (!f ? null : k === "racha" ? f.racha?.mala : k === "usd_racha" ? f.racha?.usd_mala : f[k]);

const VEREDICTOS = {
  paralela: { t: "Versión para evaluaciones", c: "neutra", x: "Corre en papel al lado de la original, que sigue igual, para compararlas con datos nuevos. No suma en la cartera del Resumen." },
  original: { t: "Se queda la original", c: "neutra", x: "Ninguna variante la superó con las mismas reglas." },
  suerte: { t: "Se queda la original", c: "alerta", x: "Hay una versión con mejores números, pero la mejora no supera lo que saldría por suerte con tantas pruebas." },
  no_aprueba: { t: "Se queda la original", c: "alerta", x: "La mejora supera el listón, pero la versión nueva no aprueba el examen completo." },
  mejora: { t: "Hay una versión mejor", c: "viva", x: "Supera el listón contra la suerte y aprueba el examen. Empieza en papel desde cero, como versión nueva." },
};

function Liston({ d }) {
  const enVista = useEnVista();
  if (!d) return null;
  const max = Math.max(d.liston * 1.35, (d.t || 0) * 1.1, 1);
  const p = (x) => `${Math.max(0, Math.min(100, (100 * x) / max))}%`;
  const pasa = d.t > d.liston;
  return (
    <div className="liston">
      <div className="liston-cab"><span>Fuerza de la mejora</span><span className="num">{num(d.t, 1)} <span className="dim">de {num(d.liston, 1)} que hacen falta</span></span></div>
      <div className="liston-riel">
        <motion.div initial={{ width: 0 }} animate={enVista ? { width: p(d.t) } : undefined} transition={{ duration: 1.1, ease: EASE }} style={{ background: `linear-gradient(90deg, ${pasa ? VERDE : AMBAR}33, ${pasa ? VERDE : AMBAR})` }} />
        <i style={{ left: p(d.liston) }} />
      </div>
      <div className="nivel-det">El listón sube con cada prueba: aquí se hicieron {num(d.pruebas)}.</div>
    </div>
  );
}

function AntesDespues({ a }) {
  const enVista = useEnVista();
  const [cual, setCual] = useState(a?.elegida ? "elegida" : "tranquila");
  const [per, setPer] = useState("2024+");
  if (!a) {
    return (
      <div className="pendiente">
        <Hourglass size={18} className="dim" />
        <div><b>El ajuste a fondo todavía no pasó por esta estrategia.</b><p className="muted">Va por turnos, primero las que están en papel. Aquí verás la original y la ajustada lado a lado.</p></div>
      </div>
    );
  }
  const v = VEREDICTOS[a.veredicto] || VEREDICTOS.original;
  const alt = a[cual] || null;
  const o = a.original?.[per], n = alt?.ficha?.[per];
  const ops = [a.elegida && { v: "elegida", t: "La mejor del ajuste" }, a.tranquila && { v: "tranquila", t: "Racha más corta" }].filter(Boolean);
  return (
    <>
      <div className={`nota ${v.c === "viva" ? "ok" : v.c === "alerta" ? "warn" : ""} ad-ver`}>
        <Info size={17} className={v.c === "viva" ? "up" : v.c === "alerta" ? "warn" : "muted"} style={{ flex: "none", marginTop: 1 }} />
        <span><b style={{ fontWeight: 560 }}>{v.t}.</b> <span className="muted">{v.x}</span></span>
      </div>
      {!alt ? null : (
        <>
          <div className="ad-mandos">
            {ops.length > 1 && <Segmentado id="ad-cual" valor={cual} onChange={setCual} opciones={ops} />}
            <Segmentado id="ad-per" valor={per} onChange={setPer} opciones={[{ v: "2017-21", t: "2017 a 2021" }, { v: "2022-23", t: "2022 y 2023" }, { v: "2024+", t: "Desde 2024" }]} />
          </div>
          <div className="ad">
            <table className="ad-tabla">
              <thead><tr><th /><th>Original</th><th /><th>{cual === "elegida" ? "Ajustada" : "Racha corta"}</th></tr></thead>
              <tbody>
                {FILAS.map((f, i) => {
                  const x = dato(o, f.k), y = dato(n, f.k);
                  const igual = x == null || y == null || f.mas === null || Math.abs(y - x) < 0.03 * Math.abs(x);
                  const mejor = !igual && (f.mas ? y > x : y < x);
                  return (
                    <motion.tr key={f.k} initial={{ opacity: 0, y: 5 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: i * 0.045, duration: 0.4, ease: EASE }}>
                      <td>{f.t}</td>
                      <td className="num">{x == null ? "—" : f.f(x)}</td>
                      <td className="ad-fl"><ArrowRight size={13} /></td>
                      <td className={`num ${igual ? "" : mejor ? "up" : "down"}`}>{y == null ? "—" : f.f(y)}</td>
                    </motion.tr>
                  );
                })}
              </tbody>
            </table>
            <div className="ad-lado">
              <div className="ojo">Qué cambia</div>
              <ul>{(alt.cambios || []).map((c) => <li key={c}>{c}</li>)}</ul>
              {alt.lote?.micros_max > 1 && <p className="ad-lote">Necesita {alt.lote.micros} {alt.lote.micros === 1 ? "micro" : "micros"} al entrar{alt.lote.micros_max > alt.lote.micros ? ` y hasta ${alt.lote.micros_max} abiertos` : ""}. Las cifras están llevadas al riesgo de 1 micro para poder comparar.</p>}
              {cual === "elegida" ? <Liston d={a.decision} /> : <p className="nivel-det">Es comodidad, no más ganancia: la racha se acorta sin costar más y se cede como mucho 10 % de ganancia por riesgo hasta 2023.</p>}
            </div>
          </div>
          <p className="nivel-det" style={{ marginTop: 12 }}>La versión se elige con datos hasta 2023. Lo de 2024 en adelante se mira al final y no cambia la elección.</p>
        </>
      )}
    </>
  );
}

/* ---------------- para evaluaciones: cerrar la mitad a 1.5 veces el riesgo ---------------- */
function Barra({ t, v, max, c, sub, i }) {
  const enVista = useEnVista();
  return (
    <div className="ev-b">
      <div className="ev-bt"><span>{t}</span><b className="num" style={{ color: c }}>{num(v, 0)} de cada 100</b></div>
      <div className="nivel-riel"><motion.div initial={{ width: 0 }} animate={enVista ? { width: `${(100 * v) / max}%` } : undefined} transition={{ duration: 1, ease: EASE, delay: 0.1 + i * 0.12 }} style={{ background: `linear-gradient(90deg, ${c}33, ${c})` }} /></div>
      {sub && <div className="nivel-det">{sub}</div>}
    </div>
  );
}

function Evaluacion({ e }) {
  const [per, setPer] = useState("2024+");
  const [k, setK] = useState(0);
  const p = e[per], filas = p.mitad.filter((q) => q.original != null);
  const q = filas[Math.min(k, filas.length - 1)];
  const max = Math.max(...["2017-23", "2024+"].flatMap((x) => e[x].mitad.flatMap((y) => [y.pasa, y.original || 0]))) * 1.12;
  return (
    <>
      <div className="ad-mandos">
        <Segmentado id="ev-per" valor={per} onChange={setPer} opciones={[{ v: "2017-23", t: "2017 a 2023" }, { v: "2024+", t: "Desde 2024" }]} />
        {filas.length > 1 && <Segmentado id="ev-k" valor={k} onChange={setK} opciones={filas.map((x, i) => ({ v: i, t: `${x.micros} micros` }))} />}
      </div>
      {!q ? <p className="muted">En estos años no hay tamaños comparables a la misma velocidad.</p> : (
        <div className="ev">
          <Barra i={0} t="Original" v={q.original} max={max} c="#8b93a7" />
          <Barra i={1} t="Cerrando la mitad a 1.5 veces el riesgo" v={q.pasa} max={max} c={q.pasa >= q.original ? VERDE : ROJO} />
          <p className="nivel-det">Evaluaciones de 50K que pasaría en unas {num(q.sesiones, 0)} sesiones, promedio de {e.firmas} firmas con sus reglas. Se comparan a la misma velocidad, porque con más tamaño siempre se va más rápido y se falla más.</p>
          <div className={`nota ${e.sirve ? "ok" : ""}`}><Info size={16} className={e.sirve ? "up" : "muted"} style={{ flex: "none", marginTop: 1 }} /><span>{e.sirve ? "Ayuda en los dos periodos. Es solo para evaluaciones: con capital propio, en promedio, no gana más." : "No ayuda de forma clara en los dos periodos: mejor la original."}</span></div>
        </div>
      )}
    </>
  );
}

/* ---------------- ¿meseta o pico? ---------------- */
const FORMAS = {
  meseta: { t: "Meseta", c: VERDE, x: "moverlo un poco casi no cambia nada" },
  irregular: { t: "Irregular", c: AMBAR, x: "aguanta, con altibajos" },
  pico: { t: "Pico", c: ROJO, x: "solo ese número funciona" },
  fragil: { t: "Frágil", c: ROJO, x: "en ese número no gana" },
};

function Curva({ d }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const [i, setI] = useState(null);
  const f = FORMAS[d.forma] || FORMAS.irregular;
  const alto = 86, k = i ?? d.centro;
  const x = scaleLinear().domain([0, d.x.length - 1]).range([6, Math.max(7, w - 6)]);
  const y = scaleLinear().domain([Math.min(0, ...d.y), Math.max(...d.y, 0.1) * 1.12]).range([alto - 6, 6]);
  const l = line().x((_, j) => x(j)).y((v) => y(v)).curve(curveMonotoneX);
  const a = area().x((_, j) => x(j)).y0(y(0)).y1((v) => y(v)).curve(curveMonotoneX);
  const mover = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    setI(Math.max(0, Math.min(d.x.length - 1, Math.round(x.invert(e.clientX - r.left)))));
  };
  const dec = d.unidad === "puntos" ? 1 : Number.isInteger(d.x[k]) ? 0 : 2;
  return (
    <div className="curva">
      <div className="curva-cab"><b>{d.que}</b><span className="insignia" style={{ color: f.c, background: `${f.c}1c`, borderColor: `${f.c}44` }}>{f.t}</span></div>
      <div className="curva-val num">{num(d.x[k], dec)} {d.unidad}<span className="dim"> · {num(d.y[k], 2)}{k === d.centro ? " (actual)" : ""}</span></div>
      <div ref={ref} onPointerMove={mover} onPointerLeave={() => setI(null)} style={{ height: alto, touchAction: "pan-y" }}>
        {w > 0 && enVista && (
          <svg width={w} height={alto} style={{ display: "block" }}>
            <line x1="0" x2={w} y1={y(0)} y2={y(0)} stroke="rgba(255,255,255,0.12)" />
            <motion.path d={a(d.y)} fill={f.c} initial={{ opacity: 0 }} animate={{ opacity: 0.1 }} transition={{ duration: 0.9, delay: 0.3 }} />
            <motion.path d={l(d.y)} fill="none" stroke={f.c} strokeWidth="1.8" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.2, ease: EASE }} />
            <line x1={x(k)} x2={x(k)} y1="4" y2={alto - 4} stroke="rgba(255,255,255,0.28)" strokeDasharray="2 3" />
            <circle cx={x(k)} cy={y(d.y[k])} r="4" fill="#05060a" stroke={f.c} strokeWidth="2" />
          </svg>
        )}
      </div>
      <div className="nivel-det">{f.x}</div>
    </div>
  );
}

/* ---------------- lo que falta para la siguiente etapa ---------------- */
function FaltaDemo({ ev }) {
  const d = ev.demo || {};
  const hay = d.estado !== "por_empezar" && d.ops > 0;
  const L = [
    { ok: true, t: "Pasó los años que nadie usó, con confianza alta" },
    { ok: d.sesiones >= d.min_sesiones, t: `${d.sesiones || 0} de ${d.min_sesiones} sesiones en tu cuenta demo` },
    { ok: d.ops >= d.min_ops, t: `${d.ops || 0} de ${d.min_ops} operaciones tuyas que coinciden con las del minero` },
    { ok: hay && d.tomadas_pct >= 80, t: hay ? `Tomaste el ${num(d.tomadas_pct, 0)} % de sus operaciones, y pide 80 %` : "Tomar al menos el 80 % de sus operaciones" },
    { ok: hay && d.sobrecosto <= d.sobrecosto_max, t: hay ? `Entrar y salir te costó ${usd(d.sobrecosto)} más por operación, y el máximo es ${usd(d.sobrecosto_max)}` : "Que entrar y salir a precios reales no se coma más de la mitad de la ganancia esperada" },
  ];
  const t = ev.sesiones_para_etapa3;
  return (
    <div className="falta">
      <div className="ojo">Para llegar a 1 micro o evaluación barata, camino corto{t ? <span className="falta-t"> · a su ritmo, {duracion(t)}</span> : null}</div>
      {L.map((x) => <div key={x.t} className="falta-f"><span className={`check ${x.ok ? "ok" : "esp"}`}>{x.ok ? <Check size={12} strokeWidth={2.8} /> : <Hourglass size={11} />}</span>{x.t}</div>)}
    </div>
  );
}

export function LoQueFalta({ s }) {
  const ev = s.evidencia;
  if (!ev || s.estado === "retirada") return null;
  const etapa = ev.etapa || 2;
  if (etapa >= 4) return null;
  if (etapa <= 2 && ev.ruta === "corta") return <FaltaDemo ev={ev} />;
  const meta = etapa <= 2 ? ev.min_ops || 30 : 90;
  const L = [];
  const f = Math.max(0, meta - (ev.ops || 0));
  L.push({ ok: f === 0, t: f === 0 ? `Ya tiene ${ev.ops} operaciones en papel (pide ${meta})` : `${f} operaciones más en papel (lleva ${ev.ops || 0} de ${meta})` });
  if (etapa <= 2) {
    const l = ev.liston_etapa3 || 0.95;
    L.push({ ok: ev.p_positiva >= l, t: `Seguridad de que tiene ventaja: ${num(100 * (ev.p_positiva || 0), 0)} %, y pide ${num(100 * l, 0)} %` });
    L.push({ ok: ev.sesiones > 0 && ev.p_papel >= 0.9, t: ev.sesiones > 0 ? `Que el papel solo vaya ganando: ${num(100 * (ev.p_papel || 0), 0)} %, y pide 90 %` : "Que el papel solo vaya ganando: todavía sin operaciones" });
  } else {
    L.push({ ok: ev.rinde_pct >= 50, t: `Rendir al menos la mitad de lo esperado${ev.rinde_pct != null ? `: ahora rinde ${num(ev.rinde_pct, 0)} %` : ""}` });
  }
  const t = etapa <= 2 ? ev.sesiones_para_etapa3 : ev.sesiones_para_etapa4;
  return (
    <div className="falta">
      <div className="ojo">{etapa <= 2 ? "Para llegar a 1 micro o evaluación barata" : "Para escalar tamaño"}{t ? <span className="falta-t"> · a su ritmo, {duracion(t)}</span> : null}</div>
      {L.map((x) => <div key={x.t} className="falta-f"><span className={`check ${x.ok ? "ok" : "esp"}`}>{x.ok ? <Check size={12} strokeWidth={2.8} /> : <Hourglass size={11} />}</span>{x.t}</div>)}
    </div>
  );
}

export default function Ficha({ s }) {
  const sens = useMemo(() => s.ajuste?.sensibilidad || [], [s]);
  const malas = sens.filter((d) => d.forma === "pico" || d.forma === "fragil").length;
  return (
    <>
      <div className="rejilla g-2b" style={{ marginBottom: 16 }}>
        <Panel retraso={0.08}>
          <div className="panel-cab"><div><h3>Pérdidas seguidas que debes esperar</h3><div className="sub">Barajando sus operaciones, con 1 micro. Sirve para saber qué es normal antes de operarla.</div></div></div>
          <Rachas r={s.rachas} />
        </Panel>
        <Panel retraso={0.14}>
          <div className="panel-cab"><div><h3>Pruebas y confianza</h3><div className="sub">La raya marca el mínimo de cada una</div></div></div>
          <Confianza s={s} />
        </Panel>
      </div>
      <Panel style={{ marginBottom: 16 }} retraso={0.18}>
        <div className="panel-cab">
          <div><h3>Antes y después del ajuste a fondo</h3><div className="sub">Parciales, protección, objetivos, sumas, pausas, filtros, horarios y temporalidad, sobre esta estrategia</div></div>
          {s.ajuste?.calculado && <Insignia clase="neutra">{s.ajuste.calculado.slice(0, 10)}</Insignia>}
        </div>
        <AntesDespues a={s.ajuste} key={s.nombre} />
      </Panel>
      {s.ajuste?.evaluacion && (
        <Panel style={{ marginBottom: 16 }} retraso={0.1}>
          <div className="panel-cab"><div><h3>Para pasar evaluaciones</h3><div className="sub">La misma estrategia asegurando la mitad por el camino. Es una regla fija, igual para todas: no se eligió para esta.</div></div></div>
          <Evaluacion e={s.ajuste.evaluacion} />
        </Panel>
      )}
      {sens.length > 0 && (
        <Panel style={{ marginBottom: 16 }} retraso={0.1}>
          <div className="panel-cab">
            <div><h3>¿Meseta o pico?</h3><div className="sub">Qué pasa con la ganancia por riesgo de 2017 a 2023 si mueves cada número poco a poco. {malas ? `${malas} ${malas === 1 ? "número es delicado" : "números son delicados"}.` : "Ningún número es delicado."}</div></div>
          </div>
          <div className="curvas">{sens.map((d, i) => <Curva key={d.que + i} d={d} />)}</div>
        </Panel>
      )}
    </>
  );
}
