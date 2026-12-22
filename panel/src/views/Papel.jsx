import { useMemo, useState } from "react";
import { motion, LayoutGroup } from "motion/react";
import { FlaskConical, BadgeCheck, Hourglass, Ban, Sigma } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Panel, Contador, Insignia, Segmentado, Cabecera, EASE } from "../ui/base";
import { usd, num, fecha, nombreBonito, estadoDe, signoClase } from "../lib/fmt";
import { Sparkline } from "../charts/Graficos";
import { Evidencia } from "./Estrategias";
import { Hermanos } from "./Biblioteca";
import { acumular } from "./Resumen";

const ORDEN = { confirmada: 0, viva: 1, incubando: 2, retirada: 3 };
const FILTROS = [
  { v: "activas", t: "En curso" },
  { v: "confirmada", t: "Confirmadas" },
  { v: "retirada", t: "Retiradas" },
  { v: "todas", t: "Todas" },
];

function origenCorto(o) {
  if (!o) return "";
  const m = o.match(/familia (F\d+) para (.+)$/);
  if (m) return `${m[1]} · ${m[2]}`;
  const b = o.match(/busqueda_(\d{4})(\d{2})(\d{2})/);
  if (b) return `búsqueda del ${fecha(Number(b[1] + b[2] + b[3]), false)}`;
  return o.length > 40 ? o.slice(0, 40) + "…" : o;
}

export default function Papel({ datos, colores, abrir }) {
  const enVista = useEnVista();
  const [filtro, setFiltro] = useState("activas");
  const ests = datos.estrategias;
  const bib = useMemo(() => {
    const m = {};
    (datos.biblioteca?.items || []).forEach((x) => (m[x.nombre] = x));
    return m;
  }, [datos]);
  const cuenta = (e) => ests.filter((s) => s.estado === e).length;
  const activas = ests.filter((s) => s.estado !== "retirada");
  const lista = ests
    .filter((s) => (filtro === "todas" ? true : filtro === "activas" ? s.estado !== "retirada" : s.estado === filtro))
    .slice()
    .sort((a, b) => (ORDEN[a.estado] ?? 9) - (ORDEN[b.estado] ?? 9) || (b.evidencia?.llr ?? -99) - (a.evidencia?.llr ?? -99));
  const papelTot = activas.reduce((t, s) => t + s.papel.reduce((a, p) => a + p.pnl, 0), 0);
  const ev0 = activas.find((s) => s.evidencia)?.evidencia;

  return (
    <>
      <Cabecera
        ojo="Papel · confirmación estadística"
        titulo={<span className="grad">Candidatas siguiéndose en vivo</span>}
        texto="Cada candidata opera en papel desde su alta, con los datos de cada día. Una prueba secuencial compara lo que hace con lo que prometía su historia: con al menos 30 operaciones y evidencia suficiente pasa a confirmada; si rinde como una estrategia sin ventaja, se retira. Como corren muchas a la vez, el listón de cada una sube para no confirmar alguna por suerte."
      />

      <div className="rejilla g-kpi">
        {[
          { i: FlaskConical, t: "En curso", v: activas.length - cuenta("confirmada"), p: `${cuenta("incubando")} incubando · ${cuenta("viva")} con 30 operaciones o más` },
          { i: BadgeCheck, t: "Confirmadas", v: cuenta("confirmada"), p: "pasaron la prueba secuencial" },
          { i: Ban, t: "Retiradas", v: cuenta("retirada"), p: "rotas en papel o sin ventaja" },
          { i: Sigma, t: "Papel acumulado", v: papelTot, tipo: "usd", signo: true, c: signoClase(papelTot), p: "suma de las que siguen, 1 micro cada una" },
          ev0 && { i: Hourglass, t: "Error aceptado por candidata", v: 100 * ev0.alfa, tipo: "num", d: 2, sufijo: " %", p: `5 % repartido entre ${ev0.candidatas} candidatas` },
        ].filter(Boolean).map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.05}>
            <div className="etq"><k.i size={14} strokeWidth={1.8} />{k.t}</div>
            <div className="val"><Contador valor={k.v} tipo={k.tipo || "num"} signo={k.signo} decimales={k.d || 0} className={k.c || ""} />{k.sufijo && <span className="dim" style={{ fontSize: 15 }}>{k.sufijo}</span>}</div>
            <div className="pie">{k.p}</div>
          </Panel>
        ))}
      </div>

      <div style={{ margin: "18px 0 12px", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <Segmentado id="papel-filtro" valor={filtro} onChange={setFiltro} opciones={FILTROS.map((f) => ({ v: f.v, t: f.t }))} />
        <div className="dim" style={{ fontSize: 12 }}>La barra va de "retirar" (izquierda) a "confirmar" (derecha); la raya del medio es "sin evidencia todavía".</div>
      </div>

      <Panel>
        <div className="tabla-scroll">
          <table className="tabla papel-tabla">
            <thead>
              <tr>
                <th>Estrategia</th>
                <th style={{ minWidth: 190 }}>Camino a la confirmación</th>
                <th className="der">Operaciones</th>
                <th className="der">Papel</th>
                <th className="der">Por sesión</th>
                <th className="der">Para confirmar</th>
                <th style={{ width: 70 }} />
              </tr>
            </thead>
            <tbody>
              <LayoutGroup id="papel-lista">
                {lista.map((s, i) => {
                  const e = estadoDe(s);
                  const ev = s.evidencia;
                  const ac = acumular(s.papel.map((p) => p.pnl));
                  const tot = ac[ac.length - 1] || 0;
                  const ops = s.papel.reduce((a, p) => a + p.ops, 0);
                  const b = bib[s.nombre];
                  const anios = ev?.sesiones_esperadas ? ev.sesiones_esperadas / 252 : null;
                  return (
                    <motion.tr key={s.nombre} layout className="papel-fila" onClick={() => abrir(s.nombre)}
                      initial={{ opacity: 0, y: 6 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ duration: 0.45, ease: EASE, delay: Math.min(i, 14) * 0.03 }}>
                      <td>
                        <div className="bib-nombre">
                          <b>{nombreBonito(s.nombre)}</b>
                          <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>
                        </div>
                        <div className="dim" style={{ fontSize: 11, marginTop: 3, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                          <span>{s.simbolo} · {s.tf} · desde {fecha(s.alta, false)}</span>
                          {origenCorto(s.origen) && <span>· {origenCorto(s.origen)}</span>}
                          <Hermanos h={b?.usos?.hermanos} />
                        </div>
                      </td>
                      <td>{ev ? <Evidencia ev={ev} compacta /> : <span className="dim">sin datos</span>}</td>
                      <td className="der num">
                        {ops}<span className="dim"> / {ev?.min_ops || 30}</span>
                      </td>
                      <td className={`der num ${signoClase(tot)}`}>{usd(tot, { signo: true })}</td>
                      <td className="der num">
                        <span className={signoClase(ev?.mu_papel)}>{ev?.mu_papel != null ? usd(ev.mu_papel, { signo: true, decimales: 1 }) : "—"}</span>
                        <div className="dim" style={{ fontSize: 10.5 }}>esperado {ev?.mu_esperado != null ? usd(ev.mu_esperado, { signo: true, decimales: 1 }) : "—"}</div>
                      </td>
                      <td className="der num dim">{s.estado === "confirmada" ? <span className="up">lista</span> : s.estado === "retirada" ? "—" : anios ? (anios < 1 ? `${num(ev.sesiones_esperadas)} ses.` : `${num(anios, 1)} años`) : "—"}</td>
                      <td style={{ width: 70 }}><Sparkline valores={[0, ...ac]} color={colores[s.nombre]} alto={22} relleno={false} /></td>
                    </motion.tr>
                  );
                })}
              </LayoutGroup>
            </tbody>
          </table>
        </div>
        <div className="dim" style={{ fontSize: 11.5, marginTop: 12, lineHeight: 1.55 }}>
          "Para confirmar" es lo que tardaría si sigue rindiendo exactamente lo que prometía su historia. Con ventajas pequeñas por sesión, el papel solo confirma despacio; por eso la biblioteca suma también la evidencia de los mercados hermanos, que no hay que esperar. Una candidata que se rompe de verdad se retira mucho antes, por la banda de caída esperada.
        </div>
      </Panel>
    </>
  );
}
