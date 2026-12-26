import { motion } from "motion/react";
import { useEnVista } from "../lib/vista";
import { EASE } from "./base";
import { usd, num, partesNombre, ETAPAS, duracion, signoClase, demoTexto } from "../lib/fmt";

// Nombre en dos partes: la idea en una línea (con elipsis) y el detalle debajo
export function NombreEst({ n, grande = false, extra = null }) {
  const { titulo, detalle } = partesNombre(n);
  return (
    <span className={`nom-est ${grande ? "grande" : ""}`} title={detalle ? `${titulo} · ${detalle}` : titulo}>
      <span className="nom-tit">{titulo}{extra}</span>
      {detalle && <span className="nom-det">{detalle}</span>}
    </span>
  );
}

// Escalera de etapas: examen y ciego -> papel -> 1 micro o evaluación barata -> escalar tamaño
export function Escalera({ etapa, compacta = false, conteos = null }) {
  const enVista = useEnVista();
  return (
    <div className={`escalera ${compacta ? "compacta" : ""} ${etapa === 0 ? "rota" : ""}`}>
      {ETAPAS.map((e, i) => {
        const hecho = etapa >= e.n, actual = etapa === e.n;
        return (
          <motion.div key={e.n} className={`peldano ${hecho ? "hecho" : ""} ${actual ? "actual" : ""}`}
            initial={{ opacity: 0, y: 6 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: 0.06 * i, duration: 0.45, ease: EASE }}>
            <div className="peldano-num num">{conteos ? conteos[e.n] ?? 0 : e.n}</div>
            <div className="peldano-txt">
              <b>{e.t}</b>
              {!compacta && <small>{e.s}</small>}
            </div>
            {i < ETAPAS.length - 1 && <div className="peldano-linea" />}
          </motion.div>
        );
      })}
    </div>
  );
}

// Medidor de consistencia: 0 = imposible si siguiera igual, 100 = idéntico a su historial. Escala de raíz para
// que se vean las zonas de 1 % (rota) y 5 % (alerta).
export function Consistencia({ ev, compacta = false }) {
  const enVista = useEnVista();
  if (!ev || ev.p_consistencia === undefined) return <span className="dim">sin datos</span>;
  const pos = (p) => Math.sqrt(Math.max(0, Math.min(1, p)));
  const p = ev.p_consistencia;
  const col = p < 0.01 ? "#ff5d73" : p < 0.05 ? "#f5b544" : "#2ee6a6";
  const sinPapel = !ev.sesiones;
  return (
    <div className={`consist ${compacta ? "compacta" : ""}`}>
      <div className="consist-riel">
        <div className="consist-zona rota" style={{ width: `${pos(0.01) * 100}%` }} />
        <div className="consist-zona alerta" style={{ left: `${pos(0.01) * 100}%`, width: `${(pos(0.05) - pos(0.01)) * 100}%` }} />
        <div className="consist-zona ok" style={{ left: `${pos(0.05) * 100}%`, width: `${(1 - pos(0.05)) * 100}%` }} />
        {!sinPapel && (
          <motion.div className="consist-marca" initial={{ left: "70%" }} animate={enVista ? { left: `${pos(p) * 100}%` } : undefined}
            transition={{ duration: 1.1, ease: EASE }} style={{ background: col, boxShadow: `0 0 12px ${col}` }} />
        )}
      </div>
      {!compacta && <div className="consist-ejes num"><span>rota</span><span>alerta</span><span>como su historial</span></div>}
    </div>
  );
}

// Avance de la demo: sesiones y operaciones que cuadran con el minero
export function AvanceDemo({ d, compacta = false }) {
  const enVista = useEnVista();
  if (!d) return null;
  const col = d.estado === "no_cuadra" || d.estado === "en_alerta" ? "#f5b544" : "#2ee6a6";
  const F = [["sesiones", d.sesiones || 0, d.min_sesiones], ["operaciones", d.ops || 0, d.min_ops]];
  return (
    <div className={`demo-av ${compacta ? "compacta" : ""}`}>
      {F.map(([t, v, m], i) => (
        <div key={t} className="demo-f">
          <span className="num">{Math.min(v, 999)}<span className="dim"> de {m} {t}</span></span>
          <div className="demo-riel"><motion.div initial={{ width: 0 }} animate={enVista ? { width: `${Math.min(100, (100 * v) / m)}%` } : undefined}
            transition={{ duration: 0.9, ease: EASE, delay: 0.1 * i }} style={{ background: col, boxShadow: `0 0 10px ${col}66` }} /></div>
        </div>
      ))}
    </div>
  );
}

export function Evidencia({ ev, estado }) {
  const enVista = useEnVista();
  if (!ev || ev.prueba !== "consistencia") return null;
  const etapa = estado === "retirada" ? 0 : ev.etapa || 2;
  const opsF = Math.min(1, (ev.ops || 0) / 90);
  const prox = etapa <= 2 ? ev.sesiones_para_etapa3 : etapa === 3 ? ev.sesiones_para_etapa4 : null;
  const corta = etapa === 2 && ev.ruta === "corta";
  return (
    <div className="evid">
      <Escalera etapa={etapa} />
      <div className="evid-grid">
        <div>
          {corta ? <>
            <div className="etq">Tu demo · {demoTexto(ev.demo)}</div>
            <AvanceDemo d={ev.demo} />
          </> : <>
          <div className="etq">Operaciones en papel</div>
          <div className="num v">{ev.ops} <span className="dim">· 30 para la etapa 3, 90 para escalar</span></div>
          <div className="ops-riel">
            <motion.div className="ops-barra" initial={{ width: 0 }} animate={enVista ? { width: `${opsF * 100}%` } : undefined} transition={{ duration: 1, ease: EASE }} />
            <i style={{ left: `${(30 / 90) * 100}%` }} /><i style={{ left: "100%" }} />
          </div>
          </>}
        </div>
        <div>
          <div className="etq">Consistencia con su historial</div>
          <div className="num v">{ev.sesiones ? `${num(100 * ev.p_consistencia, 0)} %` : "—"}</div>
          <Consistencia ev={ev} />
        </div>
        <div>
          <div className="etq">Por sesión en papel</div>
          <div className={`num v ${signoClase(ev.mu_papel)}`}>{ev.mu_papel != null ? usd(ev.mu_papel, { signo: true, decimales: 1 }) : "—"}</div>
          <div className="dim" style={{ fontSize: 11.5 }}>esperado {usd(ev.mu_esperado, { signo: true, decimales: 1 })} (2022 en adelante){ev.rinde_pct != null ? ` · rinde ${num(ev.rinde_pct, 0)} %` : ""}</div>
        </div>
        <div>
          <div className="etq">{etapa >= 4 ? "Etapa más alta" : etapa === 0 ? "Retirada" : "Próxima etapa"}</div>
          <div className="num v">{etapa >= 4 || etapa === 0 ? "—" : prox ? `en ${duracion(prox)}` : "al cumplir"}</div>
          <div className="dim" style={{ fontSize: 11.5 }}>{num(ev.ops_por_sesion, 2)} operaciones por sesión{ev.sesiones_para_detectar ? ` · notaría que perdió la ventaja en ${duracion(ev.sesiones_para_detectar)}` : ""}</div>
        </div>
      </div>
    </div>
  );
}
