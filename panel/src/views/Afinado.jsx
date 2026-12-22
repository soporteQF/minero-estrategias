import { useId, useState } from "react";
import { motion } from "motion/react";
import { scaleLinear } from "d3-scale";
import { line, area, curveStepAfter } from "d3-shape";
import { FlaskConical, Mountain, Sparkles, ShieldCheck, Target, ArrowRight, Check, X, ListOrdered } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { useTamano } from "../lib/hooks";
import Equity from "../charts/Equity";
import { Anillo } from "../charts/Graficos";
import { Panel, Contador, Insignia, EASE } from "../ui/base";
import { usd, num, nombreBonito, signoClase } from "../lib/fmt";

const C_ORIG = "#7d859c";
const C_FINAL = "#46d4ff";

/* mejor puntaje de entrenamiento según avanzan los ensayos */
function CurvaMejor({ curva, alto = 170 }) {
  const [ref, { w }] = useTamano();
  const enVista = useEnVista();
  const uid = useId().replace(/:/g, "");
  const [hover, setHover] = useState(null);
  if (!curva || curva.length < 2) return <div className="dim" style={{ fontSize: 12 }}>Todavía sin datos</div>;
  const m = { t: 10, r: 46, b: 22, l: 4 };
  const xs = curva.map((c) => c[0]), ys = curva.map((c) => c[1]);
  const x = scaleLinear().domain([0, Math.max(...xs)]).range([m.l, w - m.r]);
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const y = scaleLinear().domain([lo - (hi - lo) * 0.15, hi + (hi - lo) * 0.1 || hi + 1]).range([alto - m.b, m.t]).nice();
  const l = line().x((d) => x(d[0])).y((d) => y(d[1])).curve(curveStepAfter);
  const a = area().x((d) => x(d[0])).y0(alto - m.b).y1((d) => y(d[1])).curve(curveStepAfter);
  const ticks = y.ticks(4);
  const xt = x.ticks(5);
  const mover = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - r.left;
    const v = x.invert(px);
    let i = 0;
    while (i < curva.length - 1 && curva[i + 1][0] <= v) i++;
    setHover(i);
  };
  return (
    <div ref={ref} style={{ position: "relative", height: alto }}>
      {w > 0 && enVista && (
        <svg width={w} height={alto} onMouseMove={mover} onMouseLeave={() => setHover(null)} style={{ display: "block", overflow: "visible" }}>
          <defs>
            <linearGradient id={`cm${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={C_FINAL} stopOpacity="0.3" />
              <stop offset="100%" stopColor={C_FINAL} stopOpacity="0" />
            </linearGradient>
          </defs>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} stroke="rgba(255,255,255,0.05)" />
              <text x={w - m.r + 8} y={y(t) + 3.5} fontSize="10.5" fill="var(--dim)" fontFamily="var(--mono)">{num(t, 2)}</text>
            </g>
          ))}
          {xt.map((t) => (
            <text key={t} x={x(t)} y={alto - 4} fontSize="10.5" fill="var(--dim)" textAnchor="middle" fontFamily="var(--mono)">{num(t)}</text>
          ))}
          <motion.path d={a(curva)} fill={`url(#cm${uid})`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.8, duration: 1 }} />
          <motion.path d={l(curva)} fill="none" stroke={C_FINAL} strokeWidth="1.8" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.8, ease: EASE }}
            style={{ filter: `drop-shadow(0 0 6px ${C_FINAL}88)` }} />
          {hover !== null && (
            <g>
              <line x1={x(curva[hover][0])} x2={x(curva[hover][0])} y1={m.t} y2={alto - m.b} stroke="rgba(255,255,255,0.18)" strokeDasharray="3 3" />
              <circle cx={x(curva[hover][0])} cy={y(curva[hover][1])} r="3.5" fill={C_FINAL} stroke="#0b0d14" strokeWidth="2" />
            </g>
          )}
        </svg>
      )}
      {hover !== null && (
        <div className="tooltip" style={{ left: Math.min(Math.max(8, x(curva[hover][0]) - 70), w - 160), top: 0 }}>
          <div className="t-r"><span className="muted">Ensayos</span><b className="num">{num(curva[hover][0])}</b></div>
          <div className="t-r"><span className="muted">Mejor puntaje</span><b className="num">{num(curva[hover][1], 3)}</b></div>
        </div>
      )}
    </div>
  );
}

function Delta({ o, f, d = 2, dinero = false, invertir = false }) {
  if (o === null || o === undefined || f === null || f === undefined) return null;
  const dif = f - o;
  const bueno = invertir ? dif < 0 : dif > 0;
  if (Math.abs(dif) < (dinero ? 1 : 0.005)) return <span className="dim">igual</span>;
  return <span className={bueno ? "up" : "down"}>{dif > 0 ? "+" : "−"}{dinero ? usd(Math.abs(dif)) : num(Math.abs(dif), d)}</span>;
}

function Comparacion({ filas }) {
  const enVista = useEnVista();
  const nombre = { IS: "2017 a 2021", OOS: "2022 y 2023", CIEGO: "2024 hasta el papel", PAPEL: "desde el alta" };
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="tabla tabla-comp">
        <thead>
          <tr>
            <th>Periodo</th>
            <th className="der">PF original</th><th className="der">PF final</th><th className="der">Cambio</th>
            <th className="der">Neto original</th><th className="der">Neto final</th>
            <th className="der">Peor caída original</th><th className="der">Peor caída final</th>
          </tr>
        </thead>
        <tbody>
          {filas.map((r, i) => (
            <motion.tr key={r.k} initial={{ opacity: 0, x: -8 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: 0.1 + i * 0.08, ease: EASE }}
              className={r.k === "CIEGO" || r.k === "PAPEL" ? "fila-oculta" : ""}>
              <td>
                <b style={{ fontWeight: 550 }}>{r.t}</b> <span className="dim">· {nombre[r.k]}</span>
                {(r.k === "CIEGO" || r.k === "PAPEL") && <span style={{ marginLeft: 8 }}><Insignia clase="incubando">no se usó para elegir</Insignia></span>}
              </td>
              <td className="num der muted">{num(r.original.pf, 2)}</td>
              <td className="num der" style={{ fontWeight: 600 }}>{num(r.final.pf, 2)}</td>
              <td className="num der"><Delta o={r.original.pf} f={r.final.pf} /></td>
              <td className={`num der muted`}>{usd(r.original.neto, { signo: true })}</td>
              <td className={`num der ${signoClase(r.final.neto)}`}>{usd(r.final.neto, { signo: true })}</td>
              <td className="num der muted">{usd(r.original.dd)}</td>
              <td className="num der down">{usd(r.final.dd)}</td>
            </motion.tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Guarda({ icono: I, t, v, s, ok }) {
  return (
    <div className="guarda">
      <div className={`gi ${ok ? "ok" : "no"}`}><I size={14} strokeWidth={2} /></div>
      <div style={{ minWidth: 0 }}>
        <div className="dim" style={{ fontSize: 11.5 }}>{t}</div>
        <div className="num" style={{ fontSize: 17, fontWeight: 550, marginTop: 2 }}>{v}</div>
        {s && <div className="dim" style={{ fontSize: 11 }}>{s}</div>}
      </div>
    </div>
  );
}

export default function Afinado({ datos, colores }) {
  const lista = datos.afinar || [];
  const [sel, setSel] = useState(Math.max(0, lista.findIndex((a) => a.estado === "afinando")));
  if (!lista.length) return null;
  const a = lista[sel] || lista[0];
  const f = a.final || {};
  const orig = datos.estrategias.find((s) => s.nombre === a.base);
  const total = a.meta?.total || 30000;
  const pruebas = f.pruebas || [];
  const pasan = pruebas.filter((p) => p.pasa).length;
  const comp = f.comparacion || [];
  const est = { afinando: ["incubando", "Afinando"], terminado: ["viva", "Versión final lista"], "en cola": ["neutra", "En cola"] }[a.estado] || ["neutra", a.estado];
  const series = [];
  if (orig) series.push({ id: "orig", nombre: "Original", color: C_ORIG, valores: orig.equity });
  if (f.equity) series.push({ id: "final", nombre: "Versión final", color: C_FINAL, valores: f.equity });

  return (
    <section style={{ marginTop: 26 }}>
      <div className="afinado-cab">
        <div>
          <div className="ojo" style={{ display: "flex", alignItems: "center", gap: 8 }}><FlaskConical size={13} />Modo afinar</div>
          <h2 className="afinado-tit">Una estrategia, miles de variantes, <span className="grad">una versión final</span></h2>
          <p className="muted" style={{ margin: "6px 0 0", maxWidth: 760, fontSize: 13.5 }}>
            El minero mueve todo lo que se puede mover alrededor de una estrategia que ya funciona: filtros, entradas, salidas, stops, horario y temporalidad.
            Elige sin mirar 2024 en adelante ni el papel, prefiere mesetas antes que picos y cuenta cada ensayo. Cuando deja una versión final, pasa a la siguiente.
          </p>
        </div>
        <div className="cola">
          {lista.map((x, i) => (
            <button key={x.base} className={sel === i ? "on" : ""} onClick={() => setSel(i)}>
              {sel === i && <motion.div layoutId="marco-af" className="marco" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
              <span className="txt">
                <small className="dim" style={{ display: "flex", alignItems: "center", gap: 5 }}><ListOrdered size={11} />{i + 1}º en la cola</small>
                <b>{nombreBonito(x.base)}</b>
                <small className="num">{x.estado === "en cola" ? "todavía no empieza" : `${num(x.ensayos_total)} ensayos`}</small>
              </span>
            </button>
          ))}
        </div>
      </div>

      {a.estado === "en cola" ? (
        <Panel><div className="muted">Empieza cuando termine la anterior.</div></Panel>
      ) : (
        <>
          <div className="rejilla g-af">
            <Panel>
              <div className="panel-cab">
                <div><h3>{nombreBonito(a.base)}</h3><div className="sub">Desde {a.inicio} · {a.corridas?.length || 0} {(a.corridas?.length || 0) === 1 ? "tanda" : "tandas"}</div></div>
                <Insignia clase={est[0]} punto={a.estado === "afinando" ? "up" : undefined}>{est[1]}</Insignia>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                <Anillo valor={Math.min(a.ensayos_total, total)} max={total} color={C_FINAL} tam={118} grosor={8}>
                  <div>
                    <div className="num" style={{ fontSize: 20, fontWeight: 600, lineHeight: 1 }}><Contador valor={a.ensayos_total} tipo="num" /></div>
                    <div className="dim" style={{ fontSize: 10.5, marginTop: 3 }}>de {num(total)}</div>
                  </div>
                </Anillo>
                <div style={{ fontSize: 12.5, display: "grid", gap: 7 }}>
                  <div className="t-r"><span className="muted">Cada noche</span><b className="num">+{num(a.meta?.por_noche)}</b></div>
                  <div className="t-r"><span className="muted">Vecinas medidas</span><b className="num">{num(a.ensayos_total_meseta || 0)}</b></div>
                  <div className="t-r"><span className="muted">Final sin cambios</span><b className="num">{a.corridas?.length ? a.corridas[a.corridas.length - 1].estable : 0} de {a.meta?.estable_corridas} tandas</b></div>
                </div>
              </div>
            </Panel>
            <Panel>
              <div className="panel-cab"><div><h3>Mejor puntaje en entrenamiento</h3><div className="sub">Cómo sube la mejor variante a medida que se prueban más. Solo 2017 a 2021.</div></div></div>
              <CurvaMejor curva={a.curva} />
            </Panel>
          </div>

          {f.huella ? (
            <>
              <div className="rejilla g-2" style={{ marginTop: 16 }}>
                <Panel>
                  <div className="panel-cab">
                    <div><h3>Original contra versión final</h3><div className="sub">1 MNQ con costos. Las dos con las mismas reglas de costos y los mismos datos.</div></div>
                  </div>
                  {series.length > 0 && <Equity fechas={datos.fechas} series={series} periodos={datos.periodos} papelDesde={orig?.alta} alto={270} conCaida={false} />}
                  <div className="leyenda" style={{ marginTop: 8 }}>
                    <button className="on"><i style={{ background: C_ORIG }} />Original</button>
                    <button className="on"><i style={{ background: C_FINAL }} />Versión final</button>
                  </div>
                </Panel>
                <Panel>
                  <div className="panel-cab"><div><h3>Qué cambió</h3><div className="sub">Respecto de la original, en palabras</div></div></div>
                  <div style={{ display: "grid", gap: 8 }}>
                    {(f.cambios || []).length === 0 && <div className="muted">Ningún cambio superó a la original.</div>}
                    {(f.cambios || []).map((c, i) => (
                      <motion.div key={c} className="cambio" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.07, ease: EASE }}>
                        <ArrowRight size={13} style={{ color: C_FINAL, flex: "none", marginTop: 2 }} />
                        <span>{c.charAt(0).toUpperCase() + c.slice(1)}</span>
                      </motion.div>
                    ))}
                  </div>
                </Panel>
              </div>

              <Panel style={{ marginTop: 16 }}>
                <div className="panel-cab">
                  <div><h3>Periodo por periodo</h3><div className="sub">La elección usó solo entrenamiento y fuera de muestra. Ciego y papel se miraron una sola vez, al final.</div></div>
                  <Insignia clase={f.veredicto?.clase === "mejora" ? "viva" : f.veredicto?.clase === "igual" ? "neutra" : "alerta"}>{f.veredicto?.clase === "mejora" ? "Mejora fuera de muestra" : f.veredicto?.clase === "igual" ? "Sin cambios" : "No mejora fuera de muestra"}</Insignia>
                </div>
                {f.veredicto && (
                  <motion.div className={`nota ${f.veredicto.clase === "mejora" ? "ok" : f.veredicto.clase === "igual" ? "ok" : "warn"}`} style={{ marginBottom: 14 }}
                    initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: EASE }}>
                    <span><b>{{ mejora: "Mejora de verdad.", mixto: "Sin prueba clara.", peor: "La original sigue siendo mejor.", igual: "La original se queda." }[f.veredicto.clase]}</b> {f.veredicto.texto}</span>
                  </motion.div>
                )}
                <Comparacion filas={comp} />
              </Panel>

              <div className="rejilla g-guardas" style={{ marginTop: 16 }}>
                <Guarda icono={ShieldCheck} t="Examen de robustez" v={`${pasan}/${pruebas.length}`} s="walk-forward y temporalidades incluidos" ok={pasan === pruebas.length} />
                <Guarda icono={Mountain} t="Meseta (vecinas)" v={num(f.meseta, 2)} s={`ganancia/caída mediana de 12 vecinas en 2022-2023 · ${f.vecinas_pos}% rentables`} ok={f.vecinas_pos >= 80} />
                <Guarda icono={Sparkles} t="Sharpe deflactado" v={num(f.sharpe_deflactado, 2)} s={`contando ${num(f.ensayos_contados)} ensayos`} ok={f.sharpe_deflactado >= 0.95} />
                <Guarda icono={Target} t="PBO del lote" v={f.pbo === null || f.pbo === undefined ? "—" : `${num(f.pbo * 100, 0)}%`} s="menos de 50 % es aceptable" ok={f.pbo < 0.5} />
              </div>

              {f.reglas && (
                <Panel style={{ marginTop: 16 }}>
                  <div className="panel-cab"><div><h3>Reglas de la versión final</h3><div className="sub">Lo que operaría, en palabras</div></div>
                    {(f.estadisticos || []).length > 0 && <div style={{ display: "flex", gap: 6 }}>{f.estadisticos.map((t) => <span key={t} className="chip-est">{t}</span>)}</div>}</div>
                  <div className="reglas-final">
                    <div><div className="dim ojo-mini">Horario</div><div>{f.reglas.horario}</div></div>
                    <div><div className="dim ojo-mini">Entra si</div>{f.reglas.entrada.map((r) => <div key={r} className="rf"><Check size={12} className="up" />{r}</div>)}</div>
                    <div><div className="dim ojo-mini">Sale así</div>{f.reglas.salida.map((r) => <div key={r} className="rf"><X size={12} className="down" />{r}</div>)}</div>
                  </div>
                </Panel>
              )}
            </>
          ) : (
            <Panel style={{ marginTop: 16 }}><div className="muted">Todavía ninguna variante pasa las 16 pruebas. El minero sigue probando cada noche.</div></Panel>
          )}
        </>
      )}
    </section>
  );
}
