import { useEnVista } from "../lib/vista";
import { useMemo, useState } from "react";
import { motion, LayoutGroup } from "motion/react";
import { Check, X, LogIn, LogOut, Clock, AlertTriangle, ShieldCheck, Sparkles } from "lucide-react";
import Equity from "../charts/Equity";
import { Abanico, Barras, Histograma, MapaMeses, Dispersion, Anillo, Sparkline } from "../charts/Graficos";
import { Panel, Contador, Insignia, Segmentado, Cabecera, EASE } from "../ui/base";
import { usd, num, pct, fecha, fechaHora, nombreBonito, estadoDe, signoClase, textoDiag } from "../lib/fmt";
import { acumular } from "./Resumen";
import Temporalidades from "./Temporalidades";
import Cuentas from "./Cuentas";

function Prueba({ p, i }) {
  const enVista = useEnVista();
  const v = typeof p.valor === "number" ? p.valor : 0;
  let f;
  if (p.umbral > 0) f = Math.max(0.03, Math.min(1, v / (p.umbral * 2)));
  else f = v > 0 ? 0.8 : 0.15;
  return (
    <motion.div className="prueba" initial={{ opacity: 0, y: 6 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: i * 0.04, duration: 0.45, ease: EASE }}>
      <div className={`check ${p.pasa ? "ok" : "no"}`}>{p.pasa ? <Check size={13} strokeWidth={2.6} /> : <X size={13} strokeWidth={2.6} />}</div>
      <div>
        <div className="n">{p.prueba}</div>
        <div className="riel">
          <motion.div className="barra-p" initial={{ width: 0 }} animate={enVista ? { width: `${f * 100}%` } : undefined} transition={{ duration: 1, ease: EASE, delay: 0.2 + i * 0.04 }}
            style={{ background: p.pasa ? "linear-gradient(90deg, rgba(46,230,166,0.3), #2ee6a6)" : "linear-gradient(90deg, rgba(255,93,115,0.3), #ff5d73)" }} />
          <div className="umbral" style={{ left: "50%" }} />
        </div>
      </div>
      <div style={{ textAlign: "right" }}>
        <div className="num" style={{ fontSize: 13, fontWeight: 550 }}>{num(p.valor, Math.abs(p.valor) < 20 && !Number.isInteger(p.valor) ? 2 : 0)}</div>
        <div className="num dim" style={{ fontSize: 10.5 }}>mín. {num(p.umbral, p.umbral < 20 && !Number.isInteger(p.umbral) ? 2 : 0)}</div>
      </div>
    </motion.div>
  );
}

export function Evidencia({ ev, compacta = false }) {
  const enVista = useEnVista();
  if (!ev || ev.umbral_confirmar == null) return null;
  const A = ev.umbral_confirmar, B = ev.umbral_retirar;
  const pos = (x) => Math.max(0, Math.min(1, (x - B) / (A - B)));
  const f = pos(ev.llr), cero = pos(0);
  const opsF = Math.min(1, (ev.ops || 0) / (ev.min_ops || 30));
  const anios = ev.sesiones_esperadas ? ev.sesiones_esperadas / 252 : null;
  const col = ev.llr >= 0 ? "#2ee6a6" : "#ff5d73";
  return (
    <div className={`evidencia ${compacta ? "compacta" : ""}`}>
      <div className="ev-riel">
        <div className="ev-zona ret" style={{ width: `${cero * 100}%` }} />
        <div className="ev-zona conf" style={{ left: `${cero * 100}%`, width: `${(1 - cero) * 100}%` }} />
        <motion.div className="ev-marca" initial={{ left: `${cero * 100}%` }} animate={enVista ? { left: `${f * 100}%` } : undefined} transition={{ duration: 1.2, ease: EASE }}
          style={{ background: col, boxShadow: `0 0 12px ${col}` }} />
        <div className="ev-cero" style={{ left: `${cero * 100}%` }} />
      </div>
      <div className="ev-ejes num"><span>retirar</span><span>sin evidencia</span><span>confirmar</span></div>
      {!compacta && (
        <div className="ev-datos">
          <div><div className="etq">Evidencia</div><div className="num v" style={{ color: col }}>{num(ev.llr, 2)} <span className="dim">de {num(A, 1)}</span></div></div>
          <div>
            <div className="etq">Operaciones en papel</div>
            <div className="num v">{ev.ops} <span className="dim">de {ev.min_ops || 30} mínimas</span></div>
            <div className="mini-riel"><motion.div initial={{ width: 0 }} animate={enVista ? { width: `${opsF * 100}%` } : undefined} transition={{ duration: 1, ease: EASE }} /></div>
          </div>
          <div><div className="etq">Por sesión en papel</div><div className={`num v ${signoClase(ev.mu_papel)}`}>{usd(ev.mu_papel, { signo: true, decimales: 1 })} <span className="dim">esperado {usd(ev.mu_esperado, { signo: true, decimales: 1 })}</span></div></div>
          <div><div className="etq">Si rinde lo prometido</div><div className="num v">{anios ? (anios < 1 ? `${num(ev.sesiones_esperadas)} sesiones` : `${num(anios, 1)} años`) : "—"}</div><div className="dim" style={{ fontSize: 11 }}>para confirmarse con {num(100 * (1 - ev.alfa), ev.alfa < 0.01 ? 1 : 0)} % de confianza</div></div>
        </div>
      )}
    </div>
  );
}

function Regla({ icono: I, color, children }) {
  return (
    <div className="regla">
      <div className="ic" style={{ background: `${color}1f`, color }}><I size={14} strokeWidth={2} /></div>
      <div style={{ paddingTop: 2 }}>{children}</div>
    </div>
  );
}

const CLASES = [
  { v: "todas", t: "Todas" },
  { v: "indices", t: "Índices" },
  { v: "cripto", t: "Cripto" },
  { v: "forex", t: "Forex" },
];
const NOMBRE_CLASE = { indices: "índices", cripto: "cripto", forex: "forex" };

export default function Estrategias({ datos, colores, elegida, setElegida }) {
  const enVista = useEnVista();
  const todas = datos.estrategias;
  const [clase, setClase] = useState("todas");
  const cuenta = (c) => (c === "todas" ? todas.length : todas.filter((x) => (x.clase || "indices") === c).length);
  const ests = clase === "todas" ? todas : todas.filter((x) => (x.clase || "indices") === clase);
  const s = ests.find((x) => x.nombre === elegida) || ests[0] || todas[0];
  const [rango, setRango] = useState("todo");
  const [verOps, setVerOps] = useState(12);
  const color = colores[s.nombre];
  const e = estadoDe(s);
  const v = s.validacion || {};
  const pruebas = v.pruebas || [];
  const pasan = pruebas.filter((p) => p.pasa).length;
  const papelAc = acumular(s.papel.map((p) => p.pnl));
  const papelTot = papelAc[papelAc.length - 1] || 0;
  const opsPapel = s.papel.reduce((a, p) => a + p.ops, 0);
  const fin = datos.fechas[datos.fechas.length - 1];

  const desde = useMemo(() => {
    if (rango === "todo") return 0;
    if (rango === "papel") return Math.max(0, datos.fechas.findIndex((t) => t >= s.alta) - 20);
    const corte = fin - (rango === "3a" ? 3 : 1) * 10000;
    return Math.max(0, datos.fechas.findIndex((t) => t >= corte));
  }, [rango, datos.fechas, fin, s.alta]);

  const filas = [
    { k: "Entrenamiento", s: "2017 a 2021", d: v.IS },
    { k: "Fuera de muestra", s: "2022 y 2023", d: v.OOS },
    { k: "Ciego", s: "2024 en adelante", d: v.CIEGO },
    { k: "Papel", s: `desde ${fecha(s.alta, false)}`, d: { ops: opsPapel, neto: s.papel_stats.neto, pf: s.papel_stats.pf, dd: s.papel_stats.dd, sharpe: s.papel_stats.sharpe }, papel: true },
  ];

  const horas = s.por_hora.map(([h, pnl, n]) => ({ k: h, v: pnl, n }));
  const tieneMM = v.multimercado && Object.keys(v.multimercado).length;
  const estres = [
    v.mc_dias && { t: "Probabilidad de un año perdedor", v: pct(v.mc_dias.prob_anio_perdedor, 1), c: v.mc_dias.prob_anio_perdedor < 10 ? "up" : "warn" },
    v.sharpe_deflactado !== undefined && { t: "Sharpe deflactado", v: num(v.sharpe_deflactado, 2), c: v.sharpe_deflactado > 0.9 ? "up" : "warn", s: "probabilidad de que la ventaja sea real" },
    v.base_siempre && { t: "Ventaja por operación", v: usd(v.base_siempre.media_op - Math.max(0, v.base_siempre.media_op_base), { signo: true }), c: "up", s: "frente a entrar siempre a la misma hora" },
    tieneMM && { t: "En otros mercados (PF)", v: Object.entries(v.multimercado).map(([k, x]) => `${k} ${num(x.pf, 2)}`).join(" · "), c: "" },
  ].filter(Boolean);

  const filtro = (
    <div className="filtro-clase">
      <Segmentado id="clase-est" valor={clase} onChange={setClase}
        opciones={CLASES.map((c) => ({ v: c.v, t: <>{c.t} <span className="cnt num">{cuenta(c.v)}</span></> }))} />
    </div>
  );

  if (!ests.length) {
    const rot = (datos.config?.busqueda?.simbolos || []).filter((x) => (datos.datos || []).some((d) => d.sym === x && d.clase === clase));
    return (
      <>
        {filtro}
        <Panel className="vacio-clase" retraso={0.05}>
          <Sparkles size={20} className="dim" />
          <div>
            <b>Todavía no hay estrategias de {NOMBRE_CLASE[clase]}.</b>
            <p className="muted">La búsqueda de cada noche va rotando de mercado{rot.length ? ` y pasa por ${rot.join(", ")}` : ""}. Cuando una estrategia de {NOMBRE_CLASE[clase]} apruebe las 16 pruebas y no se parezca a las que ya están, aparece aquí.</p>
          </div>
        </Panel>
      </>
    );
  }

  return (
    <>
      {filtro}
      <LayoutGroup id="sel-estrategia">
        <div className="selector" style={{ marginTop: 14 }}>
          {ests.map((x) => {
            const ex = estadoDe(x);
            const on = x.nombre === s.nombre;
            const ac = acumular(x.papel.map((p) => p.pnl));
            return (
              <button key={x.nombre} className={on ? "on" : ""} onClick={() => setElegida(x.nombre)}>
                {on && <motion.div layoutId="marco" className="marco" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
                <span className={`punto ${ex.punto}`} style={{ position: "relative" }} />
                <span className="txt">
                  <b>{nombreBonito(x.nombre)}</b>
                  <small className="num">{x.simbolo} · {x.tf} · papel <span className={signoClase(ac[ac.length - 1] || 0)}>{usd(ac[ac.length - 1] || 0, { signo: true })}</span></small>
                </span>
                <span style={{ width: 54, position: "relative" }}>
                  <Sparkline valores={[0, ...ac]} color={colores[x.nombre]} alto={22} relleno={false} />
                </span>
              </button>
            );
          })}
        </div>
      </LayoutGroup>

      <Cabecera
        ojo={`Estrategia · ${s.reglas.mercado}`}
        titulo={
          <span style={{ display: "inline-flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
            <span className="grad">{nombreBonito(s.nombre)}</span>
            <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>
            {(s.estadisticos || []).map((t) => <span key={t} className="chip-est">{t}</span>)}
          </span>
        }
        texto={s.descripcion}
      />

      {s.diagnostico_texto && (
        <motion.div className={`nota ${s.diagnostico === "alerta" ? "warn" : "ok"}`} style={{ marginBottom: 16 }} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.6, ease: EASE, delay: 0.15 }}>
          {s.diagnostico === "alerta" ? <AlertTriangle size={18} className="warn" style={{ flex: "none" }} /> : <ShieldCheck size={18} className="up" style={{ flex: "none" }} />}
          <span><b style={{ fontWeight: 550 }}>{s.diagnostico === "alerta" ? "Va peor de lo esperado en papel." : "Va dentro de lo esperado."}</b> <span className="muted">{textoDiag(s)}</span></span>
        </motion.div>
      )}

      {s.evidencia && (
        <Panel style={{ marginBottom: 16 }} retraso={0.1}>
          <div className="panel-cab">
            <div>
              <h3>Camino a la confirmación</h3>
              <div className="sub">Prueba secuencial: compara cada sesión en papel con lo que prometía su historia. Se confirma al cruzar la línea con al menos {s.evidencia.min_ops || 30} operaciones y se retira si cae del otro lado. La exigencia sube con el número de candidatas en papel ({s.evidencia.candidatas || 25}).</div>
            </div>
            <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>
          </div>
          <Evidencia ev={s.evidencia} />
        </Panel>
      )}

      <div className="rejilla g-kpi">
        {[
          { t: "En papel", v: papelTot, tipo: "usd", signo: true, c: signoClase(papelTot), p: `${s.papel.length} sesiones · ${opsPapel} operaciones` },
          { t: "Neto histórico", v: s.stats.neto, tipo: "usd", p: `${num(s.ops_total)} operaciones desde 2016` },
          { t: "Factor de beneficio", v: s.stats.pf, tipo: "num", d: 2, p: "ganancias entre pérdidas" },
          { t: "Sharpe anual", v: s.stats.sharpe, tipo: "num", d: 2, p: `${num(s.stats.dias_pos, 0)}% de días con operación en verde` },
          { t: "Peor caída", v: s.stats.dd, tipo: "usd", c: "down", p: "desde un máximo, en 10 años" },
        ].map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.05}>
            <div className="etq">{k.t}</div>
            <div className="val"><Contador valor={k.v} tipo={k.tipo} signo={k.signo} decimales={k.d || 0} className={k.c || ""} /></div>
            <div className="pie">{k.p}</div>
          </Panel>
        ))}
      </div>

      <div className="rejilla g-2" style={{ marginTop: 16 }}>
        <Panel retraso={0.1}>
          <div className="panel-cab">
            <div>
              <h3>Curva de capital</h3>
              <div className="sub">1 MNQ con costos. Cada tramo de color es un periodo que la estrategia no vio al crearse, salvo el entrenamiento.</div>
            </div>
            <Segmentado id="rango-e" valor={rango} onChange={setRango} opciones={[{ v: "todo", t: "Todo" }, { v: "3a", t: "3 años" }, { v: "1a", t: "1 año" }, { v: "papel", t: "Papel" }]} />
          </div>
          <Equity fechas={datos.fechas} series={[{ id: s.nombre, nombre: nombreBonito(s.nombre), color, valores: s.equity }]} periodos={rango === "papel" ? null : datos.periodos} papelDesde={s.alta} desde={desde} alto={300} />
        </Panel>
        <Panel retraso={0.18}>
          <div className="panel-cab"><div><h3>Cómo opera</h3><div className="sub">Las reglas exactas, en palabras</div></div></div>
          <Regla icono={Clock} color="#8b9bff">{s.reglas.horario}</Regla>
          <div className="ojo" style={{ margin: "16px 0 8px" }}>Entra cuando se cumple todo esto</div>
          {s.reglas.entrada.map((r, i) => <Regla key={i} icono={LogIn} color="#2ee6a6">{r}</Regla>)}
          <div className="ojo" style={{ margin: "16px 0 8px" }}>Sale así</div>
          {s.reglas.salida.map((r, i) => <Regla key={i} icono={LogOut} color="#ff8fb1">{r}</Regla>)}
        </Panel>
      </div>

      <div className="rejilla g-2" style={{ marginTop: 16 }}>
        <Panel>
          <div className="panel-cab">
            <div>
              <h3>Papel contra lo esperado</h3>
              <div className="sub">Abanico de 3.000 caminos simulados con su historia. La línea es lo que hizo de verdad desde el {fecha(s.alta)}.</div>
            </div>
          </div>
          <Abanico banda={s.banda} papel={s.papel} alto={300} />
          <div className="leyenda" style={{ marginTop: 10 }}>
            <button className="on"><i style={{ background: "rgba(139,155,255,0.6)" }} />Rango normal</button>
            <button className="on"><i style={{ background: "rgba(255,93,115,0.6)" }} />Zona de alerta</button>
            <button className="on"><i style={{ background: "#c9d0ff" }} />Esperado</button>
          </div>
        </Panel>
        <Panel>
          <div className="panel-cab">
            <div>
              <h3>Examen de robustez</h3>
              <div className="sub">Perfil {s.perfil.replace("_", " ")} · la raya marca el mínimo exigido</div>
            </div>
            <Anillo valor={pasan} max={pruebas.length || 1} color={pasan === pruebas.length ? "#2ee6a6" : "#f5b544"} tam={64} grosor={5}>
              <div className="num" style={{ fontSize: 14, fontWeight: 600, lineHeight: 1 }}>{pasan}/{pruebas.length}</div>
            </Anillo>
          </div>
          <div style={{ maxHeight: 360, overflow: "auto", paddingRight: 6 }}>
            {pruebas.map((p, i) => <Prueba key={p.prueba} p={p} i={i} />)}
          </div>
        </Panel>
      </div>

      <Panel style={{ marginTop: 16 }}>
        <div className="panel-cab"><div><h3>Por periodo</h3><div className="sub">El mismo sistema medido en tramos que no se tocan</div></div></div>
        <table className="tabla">
          <thead><tr><th>Periodo</th><th className="der">Operaciones</th><th className="der">Neto</th><th className="der">Al año</th><th className="der">PF</th><th className="der">Acierto</th><th className="der">Peor caída</th><th className="der">Sharpe</th></tr></thead>
          <tbody>
            {filas.map((f, i) => f.d && (
              <motion.tr key={f.k} initial={{ opacity: 0 }} animate={enVista ? { opacity: 1 } : undefined} transition={{ delay: i * 0.08 }}>
                <td><b style={{ fontWeight: 550 }}>{f.k}</b> <span className="dim">· {f.s}</span>{f.papel && <span style={{ marginLeft: 8 }}><Insignia clase="viva">real</Insignia></span>}</td>
                <td className="num der">{num(f.d.ops)}</td>
                <td className={`num der ${signoClase(f.d.neto)}`}>{usd(f.d.neto, { signo: true })}</td>
                <td className="num der muted">{f.d.neto_anual !== undefined ? usd(f.d.neto_anual) : "—"}</td>
                <td className="num der">{num(f.d.pf, 2)}</td>
                <td className="num der muted">{f.d.acierto !== undefined ? pct(f.d.acierto, 0) : "—"}</td>
                <td className="num der down">{usd(f.d.dd)}</td>
                <td className="num der">{num(f.d.sharpe, 2)}</td>
              </motion.tr>
            ))}
          </tbody>
        </table>
        {estres.length > 0 && (
          <div style={{ display: "grid", gridTemplateColumns: `repeat(${estres.length}, minmax(0,1fr))`, gap: 12, marginTop: 18 }}>
            {estres.map((x, i) => (
              <motion.div key={x.t} initial={{ opacity: 0, y: 8 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: 0.1 + i * 0.07, ease: EASE }}
                style={{ padding: "12px 14px", borderRadius: 12, background: "rgba(255,255,255,0.025)", border: "1px solid var(--line)" }}>
                <div className="dim" style={{ fontSize: 11.5 }}>{x.t}</div>
                <div className={`num ${x.c}`} style={{ fontSize: 17, fontWeight: 550, marginTop: 4 }}>{x.v}</div>
                {x.s && <div className="dim" style={{ fontSize: 11 }}>{x.s}</div>}
              </motion.div>
            ))}
          </div>
        )}
      </Panel>

      <Panel style={{ marginTop: 16 }}>
        <div className="panel-cab">
          <div>
            <h3>Por tipo de cuenta</h3>
            <div className="sub">Cada firma con sus reglas de 50K. El manejo (micros, stop y meta diaria) se eligió con 2017-2023; las cifras son de 2024 en adelante, que no se usaron para elegir. Primero van las de precio verificado. Toca una fila para ver qué falta verificar.</div>
          </div>
          {s.prop?.fecha && <Insignia clase="neutra">calculado el {s.prop.fecha}</Insignia>}
        </div>
        <Cuentas prop={s.prop} />
      </Panel>

      {v.temporalidades && (
        <Panel style={{ marginTop: 16 }}>
          <Temporalidades t={v.temporalidades} color={color} />
        </Panel>
      )}

      <div className="rejilla g-2b" style={{ marginTop: 16 }}>
        <Panel>
          <div className="panel-cab"><div><h3>Mes a mes</h3><div className="sub">Resultado de cada mes desde 2017. Pasa el cursor para ver la cifra.</div></div></div>
          <MapaMeses meses={s.meses} />
        </Panel>
        <Panel>
          <div className="panel-cab">
            <div><h3>Un año cualquiera</h3><div className="sub">2.000 años armados al azar con sus propios días de 2017 a 2023</div></div>
            <Insignia clase={s.mc_anual.prob_perdida < 10 ? "viva" : "alerta"}>{pct(s.mc_anual.prob_perdida, 1)} pierde</Insignia>
          </div>
          <Histograma mc={s.mc_anual} />
        </Panel>
      </div>

      <div className="rejilla g-2b" style={{ marginTop: 16 }}>
        <Panel>
          <div className="panel-cab"><div><h3>Según la hora de entrada</h3><div className="sub">Resultado total por hora de Nueva York</div></div></div>
          <Barras datos={horas} etiqueta={(d) => `${d.k}:00`} extra={(d) => <div className="t-r"><span className="muted">Operaciones</span><b className="num">{num(d.n)}</b></div>} />
        </Panel>
        <Panel>
          <div className="panel-cab"><div><h3>Cuánto sufre y cuánto llega a ganar</h3><div className="sub">Cada punto es una operación: lo peor que estuvo (izquierda) y lo mejor (arriba)</div></div></div>
          <Dispersion puntos={s.dispersion} />
        </Panel>
      </div>

      <Panel style={{ marginTop: 16 }}>
        <div className="panel-cab"><div><h3>Últimas operaciones</h3><div className="sub">Las marcadas como papel ocurrieron después del alta</div></div></div>
        <table className="tabla">
          <thead><tr><th>Entrada</th><th>Salida</th><th>Lado</th><th className="der">Precio entrada</th><th className="der">Precio salida</th><th>Motivo</th><th className="der">Resultado</th></tr></thead>
          <tbody>
            {[...s.operaciones].reverse().slice(0, verOps).map((o, i) => (
              <motion.tr key={o.e + i} initial={{ opacity: 0, x: -6 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: Math.min(i, 12) * 0.03 }}>
                <td className="num">{fechaHora(o.e)} {o.papel && <Insignia clase="viva">papel</Insignia>}</td>
                <td className="num muted">{fechaHora(o.s).split(" · ")[1]}</td>
                <td>{o.dir > 0 ? <span className="up">Compra</span> : <span className="down">Venta</span>}</td>
                <td className="num der muted">{num(o.pe, 2)}</td>
                <td className="num der muted">{num(o.ps, 2)}</td>
                <td className="muted">{o.razon}</td>
                <td className={`num der ${signoClase(o.pnl)}`} style={{ fontWeight: 550 }}>{usd(o.pnl, { signo: true })}</td>
              </motion.tr>
            ))}
          </tbody>
        </table>
        {verOps < s.operaciones.length && (
          <button className="pastilla" style={{ marginTop: 14 }} onClick={() => setVerOps(s.operaciones.length)}>Ver las {s.operaciones.length}</button>
        )}
      </Panel>
    </>
  );
}
