import { motion } from "motion/react";
import { Layers, Sparkles } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Contador, Insignia, EASE } from "../ui/base";
import { usd, num, signoClase } from "../lib/fmt";

const NOMBRE = { M5: "5 minutos", M15: "15 minutos", M30: "30 minutos", H1: "1 hora" };

function Tarjeta({ f, i, max, mejor, color }) {
  const enVista = useEnVista();
  const frac = max > 0 ? Math.max(0.04, Math.min(1, f.ret_dd / max)) : 0.04;
  const tono = f.aguanta ? "var(--up)" : "var(--down)";
  return (
    <motion.div
      className={`tf-tarjeta ${f.original ? "suya" : ""} ${f.aguanta || f.aplica === false ? "" : "falla"}`}
      style={{ "--c": color }}
      initial={{ opacity: 0, y: 14, scale: 0.98 }}
      animate={enVista ? { opacity: 1, y: 0, scale: 1 } : undefined}
      transition={{ duration: 0.6, ease: EASE, delay: 0.08 + i * 0.09 }}
      whileHover={{ y: -3 }}
    >
      {f.original && <motion.div className="tf-halo" initial={{ opacity: 0 }} animate={enVista ? { opacity: 1 } : undefined} transition={{ delay: 0.5, duration: 1 }} />}
      <div className="tf-cab">
        <div>
          <div className="tf-nombre">{NOMBRE[f.tf] || f.tf}</div>
          <div className="dim" style={{ fontSize: 11 }}>{f.tf}</div>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
          {f.original && <Insignia clase="incubando">La suya</Insignia>}
          {mejor && <Insignia clase="viva"><Sparkles size={11} style={{ marginRight: 2 }} />Mejor</Insignia>}
          {!f.aguanta && f.aplica !== false && <Insignia clase="retirada">No aguanta</Insignia>}
          {f.aplica === false && <Insignia clase="neutra">No aplica</Insignia>}
        </div>
      </div>

      <div className="tf-pf">
        <span className="dim" style={{ fontSize: 11 }}>Factor de beneficio</span>
        <Contador valor={f.pf} tipo="num" decimales={2} className="tf-grande" />
      </div>

      <div className="tf-riel" title="Ganancia dividida por la peor caída, 2017-2023">
        <motion.div className="tf-barra" style={{ background: `linear-gradient(90deg, transparent, ${tono})` }}
          initial={{ width: 0 }} animate={enVista ? { width: `${frac * 100}%` } : undefined}
          transition={{ duration: 1.1, ease: EASE, delay: 0.3 + i * 0.09 }} />
      </div>
      <div className="tf-fila"><span className="muted">Ganancia / peor caída</span><b className="num">{num(f.ret_dd, 1)}</b></div>
      <div className="tf-fila"><span className="muted">Neto 2017-2023</span><b className={`num ${signoClase(f.neto)}`}>{usd(f.neto, { signo: true })}</b></div>
      <div className="tf-fila"><span className="muted">Operaciones</span><b className="num">{num(f.ops)}</b></div>
      <div className="tf-sep" />
      <div className="tf-fila dim"><span>2024 en adelante</span><span className="num">PF {num(f.ciego_pf, 2)} · <span className={signoClase(f.ciego_neto)}>{usd(f.ciego_neto, { signo: true })}</span></span></div>
    </motion.div>
  );
}

export default function Temporalidades({ t, color }) {
  if (!t || !t.filas) return null;
  const max = Math.max(...t.filas.map((f) => f.ret_dd || 0));
  const orig = t.filas.find((f) => f.original);
  const vecinas = t.filas.filter((f) => !f.original && f.aplica !== false);
  const debilCiego = vecinas.filter((f) => (f.ciego_pf || 0) < 1.15).length;
  let lectura = `Aguanta en ${t.aguantan} de ${t.total}. `;
  if (t.mejor_tf !== t.original) lectura += `En 2017-2023 rindió algo mejor en ${NOMBRE[t.mejor_tf]}, pero se queda en la suya: cambiarla por la mejor sería elegir mirando atrás.`;
  else lectura += `Su temporalidad es también la que mejor rindió.`;
  if (debilCiego === vecinas.length && vecinas.length && (orig?.ciego_pf || 0) >= 1.15)
    lectura += ` Desde 2024 las vecinas apenas empatan, así que la ventaja reciente depende más de su temporalidad.`;
  return (
    <>
      <div className="panel-cab">
        <div>
          <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}><Layers size={16} className="muted" />En otras temporalidades</h3>
          <div className="sub">La misma lógica con velas más cortas y más largas, ajustada para mirar las mismas horas y las mismas distancias en puntos. Si solo funciona en una, es ruido.</div>
        </div>
        <Insignia clase={t.vecinas_pct >= 50 ? "viva" : "retirada"}>{t.aguantan}/{t.total} aguantan</Insignia>
      </div>
      <div className="tf-rejilla" style={{ gridTemplateColumns: `repeat(${t.filas.length}, minmax(0,1fr))` }}>
        {t.filas.map((f, i) => <Tarjeta key={f.tf} f={f} i={i} max={max} mejor={f.tf === t.mejor_tf} color={color} />)}
      </div>
      <p className="tf-lectura">{lectura}</p>
    </>
  );
}
