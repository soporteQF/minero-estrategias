import { useMemo, useState } from "react";
import { motion } from "motion/react";
import { FlaskConical, BadgeCheck, TrendingUp, Ban, Sigma } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Panel, Contador, Insignia, Segmentado, Cabecera, EASE } from "../ui/base";
import { usd, num, fecha, estadoDe, signoClase, etapaDe, duracion, ETAPAS } from "../lib/fmt";
import { Sparkline } from "../charts/Graficos";
import { NombreEst, Escalera, Consistencia } from "../ui/etapas";
import { Hermanos } from "./Biblioteca";
import { acumular } from "./Resumen";

const FILTROS = [
  { v: "activas", t: "En curso" },
  { v: "retirada", t: "Retiradas" },
  { v: "todas", t: "Todas" },
];

function origenCorto(o) {
  if (!o) return "";
  const m = o.match(/familia (F\d+) para (.+)$/);
  if (m) return `${m[1]} · ${m[2]}`;
  const b = o.match(/busqueda_(\d{4})(\d{2})(\d{2})/);
  if (b) return `búsqueda del ${fecha(Number(b[1] + b[2] + b[3]), false)}`;
  return o.length > 34 ? o.slice(0, 34) + "…" : o;
}

const papelDe = (s) => s.papel.reduce((a, p) => a + p.pnl, 0);

export default function Papel({ datos, colores, abrir }) {
  const enVista = useEnVista();
  const [filtro, setFiltro] = useState("activas");
  const ests = datos.estrategias;
  const bib = useMemo(() => {
    const m = {};
    (datos.biblioteca?.items || []).forEach((x) => (m[x.nombre] = x));
    return m;
  }, [datos]);
  const activas = ests.filter((s) => s.estado !== "retirada");
  const conteos = { 1: (datos.biblioteca?.items || []).length };
  activas.forEach((s) => { const e = etapaDe(s); for (let k = 2; k <= e; k++) conteos[k] = (conteos[k] || 0) + 1; });
  const papelTot = activas.reduce((t, s) => t + papelDe(s), 0);
  const lista = ests
    .filter((s) => (filtro === "todas" ? true : filtro === "activas" ? s.estado !== "retirada" : s.estado === filtro))
    .slice()
    .sort((a, b) => etapaDe(b) - etapaDe(a) || (a.diagnostico === "alerta") - (b.diagnostico === "alerta") || papelDe(b) - papelDe(a));
  const grupos = [4, 3, 2, 0].map((e) => ({ e, xs: lista.filter((s) => etapaDe(s) === e) })).filter((g) => g.xs.length);
  const nombreGrupo = { 4: "Escalar tamaño", 3: "Listas para 1 micro o evaluación barata", 2: "En papel", 0: "Retiradas" };

  return (
    <>
      <Cabecera
        ojo="Papel · escalera de confianza"
        titulo={<span className="grad">Cada estrategia, en su etapa</span>}
        texto="El examen y el periodo ciego ya dijeron que la estrategia gana. El papel responde otra pregunta, que sí se contesta en semanas: ¿se sigue comportando como su historial de 2022 en adelante, o se rompió? El riesgo sube solo cuando sube la evidencia."
      />

      <Panel style={{ marginBottom: 16 }}>
        <div className="panel-cab">
          <div><h3>Escalera</h3><div className="sub">Cuántas estrategias llegaron a cada etapa. Es una recomendación: el minero no opera dinero real.</div></div>
        </div>
        <Escalera etapa={9} conteos={conteos} />
      </Panel>

      <div className="rejilla g-kpi">
        {[
          { i: FlaskConical, t: "En papel", v: activas.length, p: `${activas.filter((s) => (s.evidencia?.ops || 0) < 30).length} con menos de 30 operaciones` },
          { i: BadgeCheck, t: "Listas para 1 micro", v: conteos[3] || 0, p: "consistentes con su historial" },
          { i: TrendingUp, t: "Para escalar", v: conteos[4] || 0, p: "90 operaciones y siguen igual" },
          { i: Ban, t: "Retiradas", v: ests.filter((s) => s.estado === "retirada").length, p: "rotas en papel" },
          { i: Sigma, t: "Papel acumulado", v: papelTot, tipo: "usd", signo: true, c: signoClase(papelTot), p: "las que siguen, 1 micro cada una" },
        ].map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.05}>
            <div className="etq"><k.i size={14} strokeWidth={1.8} />{k.t}</div>
            <div className="val"><Contador valor={k.v} tipo={k.tipo || "num"} signo={k.signo} className={k.c || ""} /></div>
            <div className="pie">{k.p}</div>
          </Panel>
        ))}
      </div>

      <div className="papel-controles">
        <Segmentado id="papel-filtro" valor={filtro} onChange={setFiltro} opciones={FILTROS} />
        <div className="dim leyenda-consist"><span className="lc rota" />rota <span className="lc alerta" />alerta <span className="lc ok" />como su historial</div>
      </div>

      <Panel>
        <div className="tabla-scroll">
          <table className="tabla papel-tabla">
            <thead>
              <tr>
                <th>Estrategia</th>
                <th className="col-consist">Consistencia</th>
                <th className="der">Operaciones</th>
                <th className="der">Papel</th>
                <th className="der">Por sesión</th>
                <th className="der">Próxima etapa</th>
                <th className="col-spark" />
              </tr>
            </thead>
            {grupos.map((g) => (
              <tbody key={g.e}>
                <tr className="fila-grupo"><td colSpan={7}><span className="num">{g.e || "—"}</span>{nombreGrupo[g.e]}<span className="cnt num">{g.xs.length}</span></td></tr>
                {g.xs.map((s, i) => {
                  const e = estadoDe(s);
                  const ev = s.evidencia || {};
                  const ac = acumular(s.papel.map((p) => p.pnl));
                  const tot = ac[ac.length - 1] || 0;
                  const b = bib[s.nombre];
                  const et = etapaDe(s);
                  const prox = et <= 2 ? ev.sesiones_para_etapa3 : et === 3 ? ev.sesiones_para_etapa4 : null;
                  return (
                    <motion.tr key={s.nombre} className="papel-fila" onClick={() => abrir(s.nombre)}
                      initial={{ opacity: 0, y: 6 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ duration: 0.45, ease: EASE, delay: Math.min(i, 14) * 0.03 }}>
                      <td className="col-nombre">
                        <div className="papel-nom">
                          <NombreEst n={s.nombre} />
                          <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>
                        </div>
                        <div className="papel-meta">
                          <span>{s.simbolo} · {s.tf} · desde {fecha(s.alta, false)}</span>
                          {origenCorto(s.origen) && <span className="dim">{origenCorto(s.origen)}</span>}
                          <Hermanos h={b?.usos?.hermanos} />
                        </div>
                      </td>
                      <td className="col-consist">
                        <Consistencia ev={ev} compacta />
                        <div className="num dim" style={{ fontSize: 10.5, marginTop: 5 }}>{ev.sesiones ? `${num(100 * ev.p_consistencia, 0)} %` : "sin operaciones todavía"}</div>
                      </td>
                      <td className="der num">{ev.ops ?? 0}<span className="dim"> / {(ev.ops || 0) >= 30 ? 90 : 30}</span></td>
                      <td className={`der num ${signoClase(tot)}`}>{usd(tot, { signo: true })}</td>
                      <td className="der num">
                        <span className={signoClase(ev.mu_papel)}>{ev.mu_papel != null ? usd(ev.mu_papel, { signo: true, decimales: 1 }) : "—"}</span>
                        <div className="dim" style={{ fontSize: 10.5 }}>esperado {ev.mu_esperado != null ? usd(ev.mu_esperado, { signo: true, decimales: 1 }) : "—"}</div>
                      </td>
                      <td className="der num">
                        {et === 0 ? <span className="dim">—</span> : et >= 4 ? <span className="up">la más alta</span> : prox ? <span>{duracion(prox)}</span> : <span className="dim">al cumplirse</span>}
                        <div className="dim" style={{ fontSize: 10.5 }}>{et > 0 && et < 4 ? ETAPAS[et].t : ""}</div>
                      </td>
                      <td className="col-spark"><Sparkline valores={[0, ...ac]} color={colores[s.nombre]} alto={22} relleno={false} /></td>
                    </motion.tr>
                  );
                })}
              </tbody>
            ))}
          </table>
        </div>
        <div className="dim nota-pie">
          "Próxima etapa" es el tiempo que tarda en juntar las operaciones que faltan al ritmo de su historial. La consistencia compara lo que hace en papel con lo que hizo de 2022 en adelante: si cae bajo el 1 %, se retira. Lo que esta prueba no da es certeza: una estrategia que perdió la ventaja sin romperse se nota recién con el tiempo, por eso el tamaño sube por etapas.
        </div>
      </Panel>
    </>
  );
}
