import { useEnVista } from "../lib/vista";
import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { ChevronDown, Bot, Timer } from "lucide-react";
import { Panel, Insignia, Cabecera, EASE } from "../ui/base";
import { fechaHora, nombreBonito, num } from "../lib/fmt";

function duracion(a, b) {
  const s = (new Date(b.replace(" ", "T")) - new Date(a.replace(" ", "T"))) / 1000;
  if (!isFinite(s)) return "—";
  if (s < 60) return `${Math.round(s)} s`;
  return `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;
}

function Resumen({ texto }) {
  const bloques = [];
  let tabla = null;
  texto.split("\n").forEach((l, i) => {
    if (l.startsWith("|")) {
      const celdas = l.split("|").slice(1, -1).map((c) => c.trim());
      if (celdas.every((c) => /^-+$/.test(c))) return;
      if (!tabla) { tabla = { cab: celdas, filas: [] }; bloques.push(tabla); }
      else tabla.filas.push(celdas);
      return;
    }
    tabla = null;
    if (l.startsWith("# ")) return;
    if (l.startsWith("## ")) bloques.push(<div key={i} className="ojo" style={{ margin: "14px 0 6px" }}>{l.slice(3)}</div>);
    else if (l.startsWith("- ")) bloques.push(<div key={i} style={{ display: "flex", gap: 8, padding: "2px 0" }}><span className="dim">•</span><span className="muted">{l.slice(2)}</span></div>);
    else if (l.trim()) bloques.push(<p key={i} className="muted" style={{ margin: "4px 0" }}>{l}</p>);
  });
  return (
    <div style={{ fontSize: 12.5, padding: "4px 14px 14px", borderRadius: 12, background: "rgba(0,0,0,0.22)", border: "1px solid var(--line)", marginTop: 10 }}>
      {bloques.map((b, i) =>
        b && b.cab ? (
          <table key={"t" + i} className="tabla" style={{ margin: "6px 0" }}>
            <thead><tr>{b.cab.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{b.filas.map((f, j) => <tr key={j}>{f.map((c, k) => <td key={k} className={k ? "num" : ""}>{k === 0 ? nombreBonito(c) : c}</td>)}</tr>)}</tbody>
          </table>
        ) : b
      )}
    </div>
  );
}

export default function Actividad({ datos }) {
  const enVista = useEnVista();
  const [abierta, setAbierta] = useState(0);
  const conf = datos.config || {};
  const ia = conf.ia || {};
  return (
    <>
      <Cabecera
        ojo="Actividad · historial del trabajador"
        titulo={<span className="grad">Qué hizo y cuándo</span>}
        texto="El trabajador corre dos veces al día. La corrida completa, a las 20:30 de Nueva York (21:30 en verano), agrega los datos nuevos, sigue cada estrategia en papel, busca y afina. La de mediodía (12:00 de Nueva York en invierno) solo busca en otro mercado y sigue afinando, sin tocar el papel."
      />
      <div className="rejilla g-2">
        <Panel>
          <div className="panel-cab"><div><h3>Corridas</h3><div className="sub">Completas y de mediodía, con su resumen</div></div><Timer size={16} className="dim" /></div>
          <div className="corr-leyenda"><span><i className="completa" />Completa</span><span><i className="mediodia" />Mediodía</span></div>
          {datos.corridas.map((c, i) => (
            <div key={c.inicio + i} style={{ borderBottom: "1px solid var(--line)", padding: "10px 0" }}>
              <button onClick={() => setAbierta(abierta === i ? -1 : i)} style={{ width: "100%", display: "flex", alignItems: "center", gap: 12, textAlign: "left" }}>
                <span className={`corr-punto ${c.modo === "mediodia" ? "mediodia" : "completa"}`} />
                <span className="num" style={{ flex: 1 }}>{fechaHora(c.inicio)}</span>
                <Insignia clase={c.modo === "mediodia" ? "incubando" : "neutra"}>{c.modo === "mediodia" ? "mediodía" : "completa"}</Insignia>
                <span className="num dim">{duracion(c.inicio, c.fin)}</span>
                <motion.span animate={{ rotate: abierta === i ? 180 : 0 }} transition={{ duration: 0.3 }} className="dim"><ChevronDown size={16} /></motion.span>
              </button>
              <AnimatePresence initial={false}>
                {abierta === i && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.4, ease: EASE }} style={{ overflow: "hidden" }}>
                    <Resumen texto={c.resumen} />
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ))}
        </Panel>
        <div className="rejilla" style={{ alignContent: "start" }}>
          <Panel>
            <div className="panel-cab"><div><h3>Eventos</h3><div className="sub">Altas, pases a viva y retiros</div></div></div>
            <div className="linea-tiempo">
              {datos.eventos.map((ev, i) => (
                <motion.div key={i} className="evento" initial={{ opacity: 0, x: -8 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: Math.min(i, 10) * 0.05, ease: EASE }}>
                  <span className="bola" style={{ background: ev.tipo === "viva" || ev.tipo === "confirmada" ? "var(--up)" : ev.tipo === "retirada" ? "var(--down)" : "var(--accent)" }} />
                  <div className="cab">
                    <b style={{ fontWeight: 550 }}>{nombreBonito(ev.estrategia || "minero")}</b>
                    <Insignia clase={["viva", "retirada", "confirmada"].includes(ev.tipo) ? ev.tipo : "incubando"}>{ev.tipo === "alta" ? "entra al papel" : ev.tipo}</Insignia>
                  </div>
                  <div className="det">{ev.detalle}</div>
                  <div className="dim num" style={{ fontSize: 11, marginTop: 3 }}>{fechaHora(ev.fecha)}</div>
                </motion.div>
              ))}
            </div>
          </Panel>
          <Panel>
            <div className="panel-cab"><div><h3>Inteligencia artificial</h3><div className="sub">Opcional: solo comenta el resumen, nunca decide</div></div><Bot size={16} className="dim" /></div>
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <Insignia clase={ia.proveedor && ia.proveedor !== "ninguno" ? "viva" : "neutra"}>{ia.proveedor && ia.proveedor !== "ninguno" ? `Activa · ${ia.proveedor}` : "Apagada"}</Insignia>
              <span className="muted" style={{ fontSize: 12.5 }}>Se cambia en minero.json. Con Ollama en tu PC no gasta tokens.</span>
            </div>
          </Panel>
          <Panel>
            <div className="panel-cab"><div><h3>Reglas del trabajador</h3></div></div>
            <table className="tabla">
              <tbody>
                <tr><td className="muted">Perfil</td><td className="der">{String(conf.perfil || "").replace("_", " ")}</td></tr>
                <tr><td className="muted">Mercados</td><td className="der num">{(conf.datos?.simbolos || []).join(" · ")}</td></tr>
                <tr><td className="muted">Velas que prueba</td><td className="der num">{(conf.busqueda?.tfs || []).join(" · ")}</td></tr>
                <tr><td className="muted">Correlación máxima</td><td className="der num">{num(conf.diversidad?.correlacion_max, 2)}</td></tr>
                <tr><td className="muted">Candidatas en papel</td><td className="der num">hasta {conf.papel?.max_candidatas || conf.max_activas}</td></tr>
                <tr><td className="muted">Operaciones para 1 micro</td><td className="der num">{conf.papel?.min_ops_confirmar} consistentes</td></tr>
                <tr><td className="muted">Operaciones para escalar</td><td className="der num">90 consistentes</td></tr>
                <tr><td className="muted">Se retira si su consistencia cae bajo</td><td className="der num">{num(100 * (conf.papel?.p_rota || 0.01), 0)} %</td></tr>
                <tr><td className="muted">Corridas al día</td><td className="der num">2 · 20:30 y 12:00 de Nueva York</td></tr>
              </tbody>
            </table>
          </Panel>
        </div>
      </div>
    </>
  );
}
