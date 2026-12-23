import { useMemo, useState, useEffect } from "react";
import { motion, AnimatePresence, LayoutGroup, MotionConfig } from "motion/react";
import { useAhora } from "./lib/hooks";
import { usd, pct, hace, fechaHora } from "./lib/fmt";
import { Sparkline } from "./charts/Graficos";
import { EASE } from "./ui/base";
import Resumen from "./views/Resumen";
import Estrategias from "./views/Estrategias";
import Laboratorio from "./views/Laboratorio";
import Biblioteca from "./views/Biblioteca";
import Papel from "./views/Papel";
import Carteras from "./views/Carteras";
import Actividad from "./views/Actividad";

import { COLORES } from "./lib/colores";


const PESTANAS = [
  { k: "resumen", t: "Resumen" },
  { k: "estrategias", t: "Estrategias" },
  { k: "papel", t: "Papel" },
  { k: "biblioteca", t: "Biblioteca" },
  { k: "carteras", t: "Carteras" },
  { k: "laboratorio", t: "Laboratorio" },
  { k: "actividad", t: "Actividad" },
];

function proximoCiclo(ahora) {
  // el trabajador corre dos veces al día: 01:30 UTC (completa) y 17:00 UTC (mediodía en Nueva York: busca y afina)
  const d = new Date(ahora);
  const op = [[1, 30, "completa"], [17, 0, "de mediodía"]].map(([h, m, t]) => {
    const p = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), h, m));
    if (p.getTime() <= ahora) p.setUTCDate(p.getUTCDate() + 1);
    return { ms: p.getTime() - ahora, t };
  });
  return op.sort((a, b) => a.ms - b.ms)[0];
}

// El reloj vive solo aquí: antes useAhora(30000) en App volvía a dibujar toda la vista cada 30 s (C16)
function ProximaCorrida({ generado }) {
  const ahora = useAhora(30000);
  const prox = proximoCiclo(ahora);
  const falta = prox.ms;
  const hh = Math.floor(falta / 3600000), mm = Math.floor((falta % 3600000) / 60000);
  return (
    <div className="pastilla" title={`Próxima corrida ${prox.t}. Datos exportados ${fechaHora(generado.replace("T", " ").slice(0, 16))} UTC (${hace(generado)})`}>
      <span className="punto up" />
      <span>
        Próxima corrida en <b className="num">{hh} h {String(mm).padStart(2, "0")} min</b>
      </span>
      <span className="dim pastilla-hace">· {hace(generado)}</span>
    </div>
  );
}

function Logo() {
  return (
    <div className="logo">
      <svg width="20" height="20" viewBox="0 0 32 32">
        <defs>
          <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#8b9bff" />
            <stop offset="1" stopColor="#2ee6a6" />
          </linearGradient>
        </defs>
        <motion.path
          d="M4 23 L11 14 L17 19 L28 7"
          fill="none"
          stroke="url(#lg)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 1.4, ease: EASE }}
        />
        <motion.circle cx="28" cy="7" r="2.8" fill="#2ee6a6" initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 1.2 }} />
      </svg>
    </div>
  );
}

export default function App({ datos }) {
  const [vista, setVista] = useState(() => (location.hash.slice(1).split("/")[0] || "resumen"));
  const [elegida, setElegida] = useState(() => location.hash.split("/")[1] || datos.estrategias[0]?.nombre);

  useEffect(() => {
    const h = vista === "estrategias" ? `#estrategias/${elegida}` : `#${vista}`;
    if (location.hash !== h) history.replaceState(null, "", h);
  }, [vista, elegida]);

  const colores = useMemo(() => {
    const c = {};
    datos.estrategias.forEach((s, i) => (c[s.nombre] = COLORES[i % COLORES.length]));
    return c;
  }, []);

  const abrir = (nombre) => {
    setElegida(nombre);
    setVista("estrategias");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const mk = datos.mercado;
  const alertas = datos.estrategias.filter((s) => s.diagnostico === "alerta").length;

  const ctx = { datos, colores, abrir };

  return (
    <MotionConfig reducedMotion="user">
      <div className="fondo">
        <div className="aurora a1" />
        <div className="aurora a2" />
        <div className="aurora a3" />
        <div className="grid" />
        <div className="grano" />
      </div>
      <div className="app">
        <header className="barra">
          <div className="marca">
            <Logo />
            <div>
              Minero
              <small>Laboratorio de estrategias</small>
            </div>
          </div>
          <LayoutGroup id="pestanas">
            <nav className="pestanas">
              {PESTANAS.map((p) => (
                <button key={p.k} className={`pestana ${vista === p.k ? "activa" : ""}`} onClick={() => setVista(p.k)}>
                  {vista === p.k && <motion.div layoutId="fp" className="fondo-pestana" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
                  <span>
                    {p.t}
                    {p.k === "estrategias" && alertas > 0 && (
                      <span style={{ marginLeft: 6, display: "inline-block", width: 6, height: 6, borderRadius: 6, background: "var(--warn)", verticalAlign: "middle", boxShadow: "0 0 8px var(--warn)" }} />
                    )}
                  </span>
                </button>
              ))}
            </nav>
          </LayoutGroup>
          <div className="derecha">
            {mk && (
              <div className="ticker" title={`Último dato: ${fechaHora(mk.ts)} (hora de Nueva York)`}>
                <span className="sym">NQ</span>
                <span className="num" style={{ fontSize: 13, fontWeight: 550 }}>{new Intl.NumberFormat("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(mk.precio)}</span>
                <span className={`num ${mk.cambio >= 0 ? "up" : "down"}`} style={{ fontSize: 12 }}>{pct(mk.cambio, 2, true)}</span>
                <div className="ticker-spark" style={{ width: 70 }}>
                  <Sparkline valores={mk.intradia} color={mk.cambio >= 0 ? "#2ee6a6" : "#ff5d73"} alto={22} relleno={false} />
                </div>
              </div>
            )}
            <ProximaCorrida generado={datos.generado} />
          </div>
        </header>

        <AnimatePresence mode="wait">
          <motion.main
            key={vista + (vista === "estrategias" ? elegida : "")}
            initial={{ opacity: 0, y: 10, filter: "blur(4px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            exit={{ opacity: 0, y: -8, filter: "blur(4px)" }}
            transition={{ duration: 0.45, ease: EASE }}
          >
            {vista === "resumen" && <Resumen {...ctx} />}
            {vista === "estrategias" && <Estrategias {...ctx} elegida={elegida} setElegida={setElegida} />}
            {vista === "papel" && <Papel {...ctx} />}
            {vista === "biblioteca" && <Biblioteca {...ctx} />}
            {vista === "carteras" && <Carteras {...ctx} />}
            {vista === "laboratorio" && <Laboratorio {...ctx} />}
            {vista === "actividad" && <Actividad {...ctx} />}
          </motion.main>
        </AnimatePresence>

        <footer className="pie-pagina">
          <span>Minero · panel privado · los resultados son simulados (backtest y papel), no operaciones reales.</span>
          <span className="num">Exportado {fechaHora(datos.generado.replace("T", " ").slice(0, 16))} UTC</span>
        </footer>
      </div>
    </MotionConfig>
  );
}
