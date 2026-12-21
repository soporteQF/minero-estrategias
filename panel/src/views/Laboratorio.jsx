import { useEnVista } from "../lib/vista";
import { useState } from "react";
import { motion } from "motion/react";
import { Dna, Cpu, CalendarClock, Gauge } from "lucide-react";
import { Embudo, Anillo } from "../charts/Graficos";
import { Panel, Contador, Insignia, Cabecera, EASE } from "../ui/base";
import { usd, num, fechaHora, nombreBonito } from "../lib/fmt";
import { etapasBusqueda } from "./Resumen";
import Afinado from "./Afinado";

function BarraPF({ v, max = 3 }) {
  const enVista = useEnVista();
  if (v === null || v === undefined) return <span className="dim">—</span>;
  const f = Math.min(1, v / max);
  const col = v >= 1.5 ? "#2ee6a6" : v >= 1.1 ? "#8b9bff" : "#ff5d73";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, justifyContent: "flex-end" }}>
      <div style={{ width: 60, height: 4, borderRadius: 4, background: "rgba(255,255,255,0.06)", overflow: "hidden" }}>
        <motion.div initial={{ width: 0 }} animate={enVista ? { width: `${f * 100}%` } : undefined} transition={{ duration: 0.9, ease: EASE }} style={{ height: "100%", background: col, borderRadius: 4 }} />
      </div>
      <span className="num" style={{ width: 36, textAlign: "right" }}>{num(v, 2)}</span>
    </div>
  );
}

export default function Laboratorio({ datos, abrir }) {
  const enVista = useEnVista();
  const bs = [...datos.busquedas].reverse();
  const [sel, setSel] = useState(0);
  const b = bs[sel];
  const conf = datos.config || {};
  const bq = conf.busqueda || {};

  // qué candidatas están hoy en el registro (por nombre o por el id que guarda su descripción)
  const enRegistro = {};
  datos.estrategias.forEach((s) => {
    enRegistro[s.nombre] = s.nombre;
    const m = (s.descripcion || "").match(/gen_[0-9a-f]{10}/);
    if (m) enRegistro[m[0]] = s.nombre;
  });

  const evaluadas = datos.busquedas.reduce((s, x) => s + (x.evaluadas || 0), 0);
  const aprobadas = datos.busquedas.reduce((s, x) => s + (x.aprobadas || 0), 0);
  const nuevas = datos.estrategias.length;

  return (
    <>
      <Cabecera
        ojo="Laboratorio · generación y examen"
        titulo={<span className="grad">Dónde nacen las estrategias</span>}
        texto="El minero cruza y muta reglas en varias islas, se queda con las que ganan en entrenamiento y las somete a dieciséis pruebas antes de mirar los datos ciegos. Casi todas se quedan en el camino, y eso es lo que se busca."
      />

      <div className="rejilla g-kpi">
        {[
          { i: Dna, t: "Estrategias probadas", v: evaluadas, p: `en ${datos.busquedas.length} búsquedas` },
          { i: Gauge, t: "Aprobadas", v: aprobadas, p: `${num((aprobadas / Math.max(1, evaluadas)) * 100, 2)} % de lo probado` },
          { i: Cpu, t: "En el registro", v: nuevas, p: "solo entran las distintas" },
          { i: CalendarClock, t: "Probadas cada noche", v: (bq.cada_noche?.islas || 0) * (bq.cada_noche?.poblacion || 0) * ((bq.cada_noche?.generaciones || 0) + 1), p: `${bq.cada_noche?.islas} islas × ${bq.cada_noche?.poblacion} × ${bq.cada_noche?.generaciones} generaciones` },
          { i: CalendarClock, t: "Probadas cada domingo", v: (bq.semanal?.islas || 0) * (bq.semanal?.poblacion || 0) * ((bq.semanal?.generaciones || 0) + 1), p: `${bq.semanal?.islas} islas × ${bq.semanal?.poblacion} × ${bq.semanal?.generaciones} generaciones` },
        ].map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.05}>
            <div className="etq"><k.i size={14} strokeWidth={1.8} />{k.t}</div>
            <div className="val"><Contador valor={k.v} tipo="num" /></div>
            <div className="pie">{k.p}</div>
          </Panel>
        ))}
      </div>

      <Afinado datos={datos} />

      <div className="afinado-cab" style={{ marginTop: 30, marginBottom: 14 }}>
        <div>
          <div className="ojo">Búsquedas desde cero</div>
          <h2 className="afinado-tit">Estrategias nuevas, de reglas al azar</h2>
        </div>
        {(bq.simbolos || []).length > 1 && (
          <div className="muted" style={{ fontSize: 12.5, maxWidth: 420, textAlign: "right" }}>
            Cada noche cambia de mercado: {bq.simbolos.join(" · ")}
          </div>
        )}
      </div>

      <div className="selector">
        {bs.map((x, i) => (
          <button key={x.carpeta} className={sel === i ? "on" : ""} onClick={() => setSel(i)}>
            {sel === i && <motion.div layoutId="marco-b" className="marco" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
            <span className="txt">
              <b>Búsqueda del {fechaHora(x.fecha)}</b>
              <small className="num">{x.simbolo || "NQ"} · {num(x.evaluadas)} probadas · {x.aprobadas} aprobadas</small>
            </span>
          </button>
        ))}
      </div>

      {b && (
        <>
          <div className="rejilla g-2">
            <Panel key={b.carpeta + "e"}>
              <div className="panel-cab">
                <div><h3>Embudo</h3><div className="sub">Cada barra es lo que sobrevive al filtro anterior (escala de raíz para que se vean todas)</div></div>
              </div>
              <Embudo etapas={etapasBusqueda(b, (b.candidatas || []).filter((c) => enRegistro[c.nombre]).length)} />
            </Panel>
            <Panel key={b.carpeta + "p"}>
              <div className="panel-cab"><div><h3>Riesgo de sobreajuste</h3><div className="sub">Probabilidad de que la mejor del lote sea suerte (PBO)</div></div></div>
              <div style={{ display: "flex", gap: 22, alignItems: "center" }}>
                <Anillo valor={b.pbo} max={1} color={b.pbo < 0.5 ? "#2ee6a6" : "#ff5d73"} tam={120} grosor={9}>
                  <div>
                    <div className="num" style={{ fontSize: 24, fontWeight: 600 }}>{num(b.pbo * 100, 0)}%</div>
                    <div className="dim" style={{ fontSize: 11 }}>PBO</div>
                  </div>
                </Anillo>
                <div className="muted" style={{ fontSize: 13 }}>
                  {b.pbo < 0.5
                    ? "Por debajo del 50 %: elegir la mejor del lote en entrenamiento suele seguir funcionando fuera de él."
                    : "Sobre el 50 %: el lote se parece demasiado a ruido; ninguna se da por buena solo por este número."}
                  <div className="dim" style={{ marginTop: 8, fontSize: 12 }}>Perfil {String(b.perfil || "").replace("_", " ")}</div>
                </div>
              </div>
            </Panel>
          </div>

          <Panel style={{ marginTop: 16 }} key={b.carpeta + "t"}>
            <div className="panel-cab">
              <div><h3>Candidatas examinadas</h3><div className="sub">Factor de beneficio en cada tramo: entrenamiento, fuera de muestra y ciego</div></div>
            </div>
            <div style={{ overflowX: "auto" }}>
              <table className="tabla">
                <thead>
                  <tr><th>Candidata</th><th className="der">Complejidad</th><th className="der">PF entrenamiento</th><th className="der">PF fuera</th><th className="der">PF ciego</th><th className="der">Neto ciego</th><th className="der">Sharpe defl.</th><th>Resultado</th></tr>
                </thead>
                <tbody>
                  {(b.candidatas || []).map((c, i) => {
                    const reg = enRegistro[c.nombre];
                    return (
                      <motion.tr key={c.nombre + i} initial={{ opacity: 0, y: 4 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: Math.min(i, 15) * 0.03 }}
                        style={{ cursor: reg ? "pointer" : "default" }} onClick={() => reg && abrir(reg)}>
                        <td className="num">{reg ? <b style={{ fontFamily: "var(--sans)", fontWeight: 550 }}>{nombreBonito(reg)}</b> : c.nombre}</td>
                        <td className="num der muted">{num(c.complejidad)}</td>
                        <td className="der"><BarraPF v={c.is_pf} /></td>
                        <td className="der"><BarraPF v={c.oos_pf} /></td>
                        <td className="der"><BarraPF v={c.ciego_pf} /></td>
                        <td className={`num der ${c.ciego_neto >= 0 ? "up" : "down"}`}>{usd(c.ciego_neto, { signo: true })}</td>
                        <td className="num der">{num(c.sharpe_defl, 2)}</td>
                        <td>
                          {reg ? <Insignia clase="viva">En el registro</Insignia>
                            : c.aprobada ? <Insignia clase="neutra">Aprobada, muy parecida a una activa</Insignia>
                              : <Insignia clase="retirada">No pasó</Insignia>}
                        </td>
                      </motion.tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>

        </>
      )}
    </>
  );
}
