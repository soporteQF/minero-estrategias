import { useEnVista } from "../lib/vista";
import { useMemo, useState } from "react";
import { motion } from "motion/react";
import { AlertTriangle, Activity, Layers, FlaskConical, TrendingDown, Wallet, ArrowUpRight, Database } from "lucide-react";
import Equity from "../charts/Equity";
import { Sparkline, Embudo, Correlacion } from "../charts/Graficos";
import { Panel, Contador, Insignia, Segmentado, Cabecera, Cifra, EASE } from "../ui/base";
import { usd, num, fecha, fechaHora, nombreBonito, partesNombre, estadoDe, etapaDe, signoClase, textoDiag } from "../lib/fmt";
import { NombreEst } from "../ui/etapas";
import { CARTERA } from "../lib/colores";

export function muestreo(v, n = 80) {
  if (!v || v.length <= n) return v || [];
  const paso = v.length / n;
  return Array.from({ length: n }, (_, i) => v[Math.floor(i * paso)]).concat(v[v.length - 1]);
}

export function acumular(v) {
  let s = 0;
  return v.map((x) => (s += x));
}

export function etapasBusqueda(b, nuevas = 0) {
  return [
    { t: "Generadas y probadas", s: "evolución genética", v: b.evaluadas, c: "#8b9bff" },
    { t: "Ganan en entrenamiento", s: "2017 a 2021", v: b.positivas_is, c: "#9aa8ff" },
    { t: "Examinadas a fondo", s: "las mejores, tras PBO", v: b.examinadas, c: "#46d4ff" },
    { t: "Robustas", s: "16 pruebas de estrés", v: b.robustas, c: "#7ee0c3" },
    { t: "Aprobadas", s: "también en datos ciegos", v: b.aprobadas, c: "#2ee6a6" },
    { t: "Entraron al papel", s: "distintas a las activas", v: nuevas, c: "#2ee6a6" },
  ];
}

export function TarjetaEstrategia({ s, color, abrir, retraso = 0 }) {
  const e = estadoDe(s);
  const papel = acumular(s.papel.map((p) => p.pnl));
  const tot = papel[papel.length - 1] || 0;
  return (
    <Panel className="tarjeta" retraso={retraso} onClick={() => abrir(s.nombre)}>
      <motion.div whileHover={{ y: -2 }} transition={{ duration: 0.3, ease: EASE }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "flex-start" }}>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="nombre" style={{ display: "flex", alignItems: "flex-start", gap: 8, minWidth: 0 }}>
              <i style={{ width: 8, height: 8, borderRadius: 3, background: color, display: "inline-block", boxShadow: `0 0 10px ${color}`, flex: "none", marginTop: 5 }} />
              <NombreEst n={s.nombre} grande />
            </div>
            <div className="meta" style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{s.reglas.mercado}</div>
          </div>
          <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>
        </div>
        <div style={{ marginTop: 14 }}>
          <Sparkline valores={[0, ...papel]} color={tot >= 0 ? "#2ee6a6" : s.diagnostico === "alerta" ? "#f5b544" : "#ff5d73"} alto={56} retraso={retraso + 0.2} />
        </div>
        <div className="cifras">
          <Cifra k="En papel" v={usd(tot, { signo: true })} clase={signoClase(tot)} />
          <Cifra k="PF histórico" v={num(s.stats.pf, 2)} />
          <Cifra k="Sesiones" v={s.papel.length} />
        </div>
        <div style={{ marginTop: 14, display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 12 }} className="muted">
          <span>En papel desde {fecha(s.alta)}</span>
          <ArrowUpRight size={15} />
        </div>
      </motion.div>
    </Panel>
  );
}

export default function Resumen({ datos, colores, abrir }) {
  const enVista = useEnVista();
  const [rango, setRango] = useState("todo");
  const [ocultas, setOcultas] = useState({});
  const ests = datos.estrategias;
  const activas = ests.filter((s) => s.estado !== "retirada");
  const listas = activas.filter((s) => etapaDe(s) >= 3 && s.diagnostico !== "alerta").length;
  const mercadosAct = [...new Set(activas.map((s) => s.simbolo).filter(Boolean))].join(" y ");
  const enAlerta = activas.filter((s) => s.diagnostico === "alerta");
  const cart = datos.cartera;
  const papelCart = cart ? acumular(cart.papel.map((p) => p[1])) : [];
  const papelTot = papelCart[papelCart.length - 1] || 0;
  const evaluadas = datos.busquedas.reduce((s, b) => s + (b.evaluadas || 0), 0);
  const aprobadas = datos.busquedas.reduce((s, b) => s + (b.aprobadas || 0), 0);
  const papelDesde = Math.min(...activas.map((s) => s.alta));
  const fin = datos.fechas[datos.fechas.length - 1];
  const nf = datos.fechas.length;

  const desde = useMemo(() => {
    if (rango === "todo") return 0;
    if (rango === "papel") return Math.max(0, datos.fechas.findIndex((t) => t >= papelDesde) - 20);
    const anios = rango === "3a" ? 3 : 1;
    const corte = fin - anios * 10000;
    return Math.max(0, datos.fechas.findIndex((t) => t >= corte));
  }, [rango, datos.fechas, fin, papelDesde]);

  const series = [];
  if (cart && !ocultas.__cartera) series.push({ id: "__cartera", nombre: "Cartera", color: CARTERA, valores: cart.equity });
  activas.forEach((s) => {
    if (!ocultas[s.nombre]) series.push({ id: s.nombre, nombre: nombreBonito(s.nombre), color: colores[s.nombre], valores: s.equity });
  });

  const ultima = datos.busquedas[datos.busquedas.length - 1];
  const nuevasUlt = datos.eventos.filter((e) => e.tipo === "alta" && e.detalle?.startsWith("búsqueda")).length;
  const datosNQ = datos.datos.find((d) => d.sym === "NQ");

  const kpis = [
    { i: Wallet, t: "En papel desde " + fecha(papelDesde, false), v: papelTot, tipo: "usd", signo: true, clase: signoClase(papelTot), spark: [0, ...papelCart], pie: `${activas.length} estrategias, 1 MNQ cada una` },
    { i: Activity, t: "Cartera en 10 años (simulada)", v: cart?.stats.neto, tipo: "usd", spark: muestreo(cart?.equity, 90), pie: `PF ${num(cart?.stats.pf, 2)} · Sharpe ${num(cart?.stats.sharpe, 2)}` },
    { i: TrendingDown, t: "Peor caída de la cartera", v: cart?.stats.dd, tipo: "usd", clase: "down", pie: "desde un máximo, en dinero" },
    { i: Layers, t: "Estrategias activas", v: activas.length, tipo: "num", pie: <><span className="up">{listas} {listas === 1 ? "lista" : "listas"} para 1 micro</span>{enAlerta.length > 0 && <> · <span className="warn">{enAlerta.length} en alerta</span></>}</> },
    { i: FlaskConical, t: "Estrategias probadas", v: evaluadas, tipo: "num", pie: `${num(aprobadas)} aprobadas en ${datos.busquedas.length} búsquedas` },
  ];

  return (
    <>
      <Cabecera
        ojo={`Resumen · datos hasta ${fecha(fin)}`}
        titulo={<span className="grad">El minero, de un vistazo</span>}
        texto={`${activas.length} estrategias en papel${mercadosAct ? ` sobre ${mercadosAct}` : ""}: ${listas} ${listas === 1 ? "lista" : "listas"} para 1 micro${enAlerta.length ? ` y ${enAlerta.length} en alerta` : ""}. Todo lo que ves sale de la última corrida del trabajador.`}
      />

      {enAlerta.map((s) => (
        <motion.div key={s.nombre} className="nota warn" style={{ marginBottom: 16, cursor: "pointer" }} onClick={() => abrir(s.nombre)}
          initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.6, ease: EASE, delay: 0.2 }}>
          <AlertTriangle size={18} className="warn" style={{ flex: "none", marginTop: 1 }} />
          <div>
            <b>{nombreBonito(s.nombre)} va peor de lo esperado en papel.</b>{" "}
            <span className="muted">{textoDiag(s)}
            </span>
          </div>
        </motion.div>
      ))}

      <div className="rejilla g-kpi">
        {kpis.map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.06}>
            <div className="etq"><k.i size={14} strokeWidth={1.8} />{k.t}</div>
            <div className="val">
              <Contador valor={k.v} tipo={k.tipo} signo={k.signo} className={k.clase || ""} />
            </div>
            <div className="pie">{k.pie}</div>
            {k.spark && (
              <div className="kpi-spark" style={{ position: "absolute", right: 18, top: 50, width: 72, opacity: 0.9 }}>
                <Sparkline valores={k.spark} color={k.clase === "down" ? "#ff5d73" : (k.v ?? 0) >= 0 ? "#2ee6a6" : "#ff5d73"} alto={30} retraso={0.3 + i * 0.08} />
              </div>
            )}
          </Panel>
        ))}
      </div>

      <Panel style={{ marginTop: 16 }} retraso={0.15}>
        <div className="panel-cab">
          <div>
            <h3>Curva de capital de la cartera</h3>
            <div className="sub">Suma de las estrategias activas, 1 MNQ cada una, con costos. Pasa el cursor para ver cada día.</div>
          </div>
          <Segmentado id="rango" valor={rango} onChange={setRango} opciones={[{ v: "todo", t: "Todo" }, { v: "3a", t: "3 años" }, { v: "1a", t: "1 año" }, { v: "papel", t: "Papel" }]} />
        </div>
        <div className="leyenda" style={{ marginBottom: 12 }}>
          {[{ id: "__cartera", n: "Cartera", c: CARTERA }, ...activas.map((s) => ({ id: s.nombre, n: partesNombre(s.nombre).titulo, c: colores[s.nombre] }))].map((l) => (
            <button key={l.id} className={!ocultas[l.id] ? "on" : ""} onClick={() => setOcultas((o) => ({ ...o, [l.id]: !o[l.id] }))}>
              <i style={{ background: l.c, opacity: ocultas[l.id] ? 0.3 : 1 }} />
              {l.n}
            </button>
          ))}
        </div>
        {series.length > 0 ? (
          <Equity fechas={datos.fechas} series={series} periodos={rango === "papel" ? null : datos.periodos} papelDesde={papelDesde} desde={desde} alto={330} />
        ) : (
          <div className="muted" style={{ height: 200, display: "grid", placeItems: "center" }}>Activa al menos una curva</div>
        )}
      </Panel>

      <div className="rejilla g-3" style={{ marginTop: 16 }}>
        {activas.slice().sort((a, b) => etapaDe(b) - etapaDe(a) || b.papel.reduce((t, p) => t + p.pnl, 0) - a.papel.reduce((t, p) => t + p.pnl, 0)).map((s, i) => (
          <TarjetaEstrategia key={s.nombre} s={s} color={colores[s.nombre]} abrir={abrir} retraso={i * 0.08} />
        ))}
      </div>

      <div className="rejilla g-2" style={{ marginTop: 16 }}>
        {ultima && (
          <Panel>
            <div className="panel-cab">
              <div>
                <h3>Embudo de la última búsqueda</h3>
                <div className="sub">{fechaHora(ultima.fecha)} · solo pasa lo que sobrevive a cada filtro</div>
              </div>
              <Insignia clase="neutra">PBO {num(ultima.pbo, 2)}</Insignia>
            </div>
            <Embudo etapas={etapasBusqueda(ultima, nuevasUlt)} />
          </Panel>
        )}
        {datos.correlacion && (
          <Panel>
            <div className="panel-cab">
              <div>
                <h3>Qué tan parecidas son</h3>
                <div className="sub">Correlación de resultados diarios. Sobre 0,6 el minero no deja entrar a una nueva.</div>
              </div>
            </div>
            <Correlacion nombres={datos.correlacion.nombres} matriz={datos.correlacion.matriz} corto={(n) => partesNombre(n).titulo} />
          </Panel>
        )}
      </div>

      <div className="rejilla g-2b" style={{ marginTop: 16 }}>
        <Panel>
          <div className="panel-cab"><div><h3>Actividad reciente</h3><div className="sub">Lo último que decidió el trabajador</div></div></div>
          <div className="linea-tiempo">
            {datos.eventos.slice(0, 5).map((ev, i) => (
              <motion.div key={i} className="evento" initial={{ opacity: 0, x: -8 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: i * 0.07, ease: EASE, duration: 0.5 }}>
                <span className="bola" style={{ background: ev.tipo === "viva" ? "var(--up)" : ev.tipo === "retirada" ? "var(--down)" : "var(--accent)" }} />
                <div className="cab">
                  <b style={{ fontWeight: 550 }}>{nombreBonito(ev.estrategia || "minero")}</b>
                  <Insignia clase={ev.tipo === "viva" ? "viva" : ev.tipo === "retirada" ? "retirada" : "incubando"}>{ev.tipo === "alta" ? "entra al papel" : ev.tipo}</Insignia>
                  <span className="dim num" style={{ fontSize: 11.5 }}>{fechaHora(ev.fecha)}</span>
                </div>
                <div className="det">{ev.detalle}</div>
              </motion.div>
            ))}
          </div>
        </Panel>
        <Panel>
          <div className="panel-cab"><div><h3>Datos del mercado</h3><div className="sub">Velas de 1 minuto que usa el minero</div></div><Database size={16} className="dim" /></div>
          <table className="tabla">
            <thead><tr><th>Mercado</th><th>Desde</th><th>Hasta</th><th className="der">Velas</th></tr></thead>
            <tbody>
              {datos.datos.map((d) => (
                <tr key={d.sym}>
                  <td><b>{d.sym}</b> <span className="dim" style={{ fontSize: 11 }}>{{ indices: "índice", cripto: "cripto", forex: "forex" }[d.clase || "indices"]}</span></td>
                  <td className="num muted">{fechaHora(d.desde).split(" · ")[0]}</td>
                  <td className="num">{fechaHora(d.hasta)}</td>
                  <td className="num der muted">{num(d.filas)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {datosNQ && <div className="sub" style={{ marginTop: 12 }}>NQ tiene {num(datosNQ.sesiones)} sesiones. Cada noche se agregan las nuevas.</div>}
        </Panel>
      </div>
    </>
  );
}
