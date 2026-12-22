import { useMemo, useState } from "react";
import { motion, AnimatePresence, LayoutGroup } from "motion/react";
import { Wallet, Target, Banknote, Layers, Link2 } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Panel, Insignia, Cabecera, EASE } from "../ui/base";
import { usd, num, nombreBonito, fechaHora, estadoDe } from "../lib/fmt";
import Equity from "../charts/Equity";
import { NombreEst, Escalera, Consistencia } from "../ui/etapas";
import { duracion, ETAPAS } from "../lib/fmt";

const USOS = [
  { v: "real", t: "Capital propio", i: Wallet, col: "#2ee6a6" },
  { v: "evaluacion", t: "Pasar evaluación", i: Target, col: "#8b9bff" },
  { v: "fondeada", t: "Cuenta fondeada", i: Banknote, col: "#f5b544" },
];

const EXPLICA = {
  real: "Arma la combinación que más mejora el Sharpe de 2017 a 2023, sumando una estrategia a la vez y solo si se mueve distinto (correlación diaria menor a 0,5) de las que ya están. 2024 en adelante se mide al final.",
  evaluacion: "Parte de la estrategia que mejor pasa una evaluación de 50K y suma otras si suben la probabilidad de pasar rápido en esa misma cuenta, con las mismas reglas de la firma.",
  fondeada: "Parte de la que más cobra en una cuenta fondeada y suma otras si suben lo cobrado sin quemar más cuentas, siempre con estrategias poco correlacionadas.",
};

function Metrica({ t, v, c, s }) {
  return (
    <div className="cart-met">
      <div className="etq">{t}</div>
      <div className={`num v ${c || ""}`}>{v}</div>
      {s && <div className="dim" style={{ fontSize: 11 }}>{s}</div>}
    </div>
  );
}

export default function Carteras({ datos, colores, abrir }) {
  const enVista = useEnVista();
  const C = datos.carteras;
  const [uso, setUso] = useState("real");
  const porNombre = useMemo(() => {
    const m = {};
    datos.estrategias.forEach((s) => (m[s.nombre] = s));
    return m;
  }, [datos]);

  if (!C || !C.carteras?.length) {
    return (
      <>
        <Cabecera ojo="Carteras" titulo={<span className="grad">Combinaciones por uso</span>} texto="Aquí aparecen las combinaciones de estrategias poco correlacionadas para cada uso." />
        <Panel><div className="muted">Se calculan en la próxima corrida completa.</div></Panel>
      </>
    );
  }

  const k = C.carteras.find((x) => x.uso === uso) || C.carteras[0];
  const U = USOS.find((u) => u.v === k.uso);
  const series = [];
  const sel = k.estrategias.filter((n) => porNombre[n]);
  if (sel.length) {
    const L = porNombre[sel[0]].equity.length;
    const suma = Array.from({ length: L }, (_, i) => sel.reduce((t, n) => t + (porNombre[n].equity[i] || 0), 0));
    series.push({ id: "__cartera", nombre: "Cartera", color: U.col, valores: suma });
    sel.forEach((n) => series.push({ id: n, nombre: nombreBonito(n), color: colores[n], valores: porNombre[n].equity }));
  }

  return (
    <>
      <Cabecera
        ojo="Carteras · combinaciones por uso"
        titulo={<span className="grad">Estrategias que se cubren entre sí</span>}
        texto={`Combinaciones de hasta 4 estrategias que se mueven distinto, una por cada uso. ${C.nota === "solo con confirmadas" ? "Se arman solo con estrategias confirmadas." : `Mientras haya menos de 3 confirmadas, se arman con las ${C.candidatas} que están en papel; cuando se confirmen, solo con esas.`}`}
      />

      <LayoutGroup id="cart-uso">
        <div className="bib-usos" style={{ marginBottom: 14 }}>
          {USOS.filter((u) => C.carteras.some((x) => x.uso === u.v)).map((u) => (
            <button key={u.v} className={uso === u.v ? "on" : ""} onClick={() => setUso(u.v)}>
              {uso === u.v && <motion.div layoutId="cart-uso-sel" className="bib-uso-sel" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
              <u.i size={15} strokeWidth={1.9} /><span>{u.t}</span>
            </button>
          ))}
        </div>
      </LayoutGroup>

      <AnimatePresence mode="wait">
        <motion.div key={k.uso} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.35, ease: EASE }}>
          <div className="muted bib-explica">{EXPLICA[k.uso]}</div>

          {k.consistencia && (
            <Panel style={{ marginBottom: 16 }}>
              <div className="panel-cab">
                <div>
                  <h3>Escalera de la cartera</h3>
                  <div className="sub">Misma prueba que cada estrategia, con todas juntas: suman sus operaciones, así que llega antes a las 30. Para subir de etapa, cada pieza tiene que haber operado algo en papel y ninguna puede estar en alerta.</div>
                </div>
              </div>
              <Escalera etapa={k.consistencia.etapa || 2} />
              <div className="evid-grid">
                <div><div className="etq">Operaciones en papel, todas juntas</div><div className="num v">{k.consistencia.ops} <span className="dim">· {num(k.consistencia.ops_por_sesion, 2)} por sesión</span></div></div>
                <div><div className="etq">Consistencia con su historial</div><div className="num v">{k.consistencia.sesiones ? `${num(100 * k.consistencia.p_consistencia, 0)} %` : "—"}</div><Consistencia ev={k.consistencia} compacta /></div>
                <div><div className="etq">Próxima etapa</div><div className="num v">{(k.consistencia.etapa || 2) >= 4 ? "la más alta" : k.consistencia.sesiones_para_etapa3 ? `en ${duracion(k.consistencia.sesiones_para_etapa3)}` : "al cumplirse"}</div>
                  <div className="dim" style={{ fontSize: 11.5 }}>{(k.consistencia.etapa || 2) < 4 ? ETAPAS[Math.min(3, k.consistencia.etapa || 2)].t : ""}</div></div>
                <div><div className="etq">Qué falta</div><div className="dim" style={{ fontSize: 12.5, lineHeight: 1.45 }}>
                  {k.consistencia.frenada_por?.length ? `En alerta: ${k.consistencia.frenada_por.map(nombreBonito).join(", ")}. ` : ""}
                  {k.consistencia.sin_papel?.length ? `Sin operaciones en papel todavía: ${k.consistencia.sin_papel.length} de ${k.estrategias.length}.` : (k.consistencia.etapa || 2) >= 3 ? "Nada: se comporta como prometía." : "Juntar las 30 operaciones."}
                </div></div>
              </div>
            </Panel>
          )}

          <div className="rejilla g-2 g-cart">
            <Panel>
              <div className="panel-cab">
                <div>
                  <h3>{U.t}: {k.estrategias.length} estrategias</h3>
                  <div className="sub">{k.firma ? `En ${k.firma}. ` : ""}Correlación más alta entre ellas: {num(k.correlacion_max, 2)}</div>
                </div>
                <Layers size={16} className="dim" />
              </div>
              <div className="cart-lista">
                {k.estrategias.map((n, i) => {
                  const s = porNombre[n];
                  const e = s ? estadoDe(s) : null;
                  return (
                    <motion.button key={n} className="cart-item" onClick={() => s && abrir(n)}
                      initial={{ opacity: 0, x: -8 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: i * 0.07, duration: 0.45, ease: EASE }}>
                      <span className="cart-num num" style={{ background: `${colores[n] || U.col}22`, color: colores[n] || U.col }}>{i + 1}</span>
                      <span style={{ flex: 1, minWidth: 0, textAlign: "left" }}>
                        <NombreEst n={n} />
                      </span>
                      <span className="dim num" style={{ fontSize: 11, flex: "none" }}>{s ? `${s.simbolo} · ${s.tf}` : ""}</span>
                      {e && <Insignia clase={e.clase} punto={e.punto}>{e.texto}</Insignia>}
                      {i > 0 && <Link2 size={13} className="dim" />}
                    </motion.button>
                  );
                })}
              </div>

              {k.uso === "real" && (
                <div className="cart-mets">
                  <Metrica t="Sharpe 2017-23" v={num(k.entreno?.sharpe, 2)} s={`sola, la mejor: ${num(Math.max(...(k.sola || []).map((x) => x.entreno?.sharpe || 0)), 2)}`} />
                  <Metrica t="Sharpe 2024 en adelante" v={num(k.ciego?.sharpe, 2)} c={k.ciego?.sharpe > 0 ? "up" : "down"} />
                  <Metrica t="Al año, 2024 en adelante" v={usd(k.ciego?.anual, { signo: true })} c="up" s="1 micro de cada una" />
                  <Metrica t="Peor caída, 2024 en adelante" v={usd(k.ciego?.dd)} c="down" />
                  <Metrica t="Capital sugerido" v={usd(k.capital_para_1_micro)} s="para 1 micro de cada una" />
                </div>
              )}
              {k.uso === "evaluacion" && k.combinada && (
                <div className="cart-mets">
                  <Metrica t="Pasa (2024 en adelante)" v={`${num(k.combinada.ciego?.pasa_pct ?? k.combinada.pasa_pct, 0)} %`} c="up" s={`sola: ${num(k.mejor_sola?.resultado?.ciego?.pasa_pct ?? k.mejor_sola?.resultado?.pasa_pct, 0)} %`} />
                  <Metrica t="Sesiones (mediana)" v={num(k.combinada.ciego?.ses ?? k.combinada.ses, 0)} s={`sola: ${num(k.mejor_sola?.resultado?.ciego?.ses ?? k.mejor_sola?.resultado?.ses, 0)}`} />
                  <Metrica t="Se quema" v={`${num(k.combinada.ciego?.quema_pct ?? k.combinada.quema_pct, 0)} %`} c="down" />
                </div>
              )}
              {k.uso === "fondeada" && k.combinada && (
                <div className="cart-mets">
                  <Metrica t="Cobrado por cuenta" v={usd(k.combinada.cobrado ?? k.combinada.ciego_cobrado)} c="up" s={`sola: ${usd(k.mejor_sola?.resultado?.cobrado ?? k.mejor_sola?.resultado?.ciego_cobrado)}`} />
                  <Metrica t="Se quema" v={`${num(k.combinada.quema_pct, 0)} %`} c="down" />
                </div>
              )}
            </Panel>
            <Panel>
              <div className="panel-cab"><div><h3>Curva combinada</h3><div className="sub">1 micro de cada una, con costos. La línea gruesa es la cartera.</div></div></div>
              {series.length > 0 ? <Equity fechas={datos.fechas} series={series} periodos={datos.periodos} alto={300} /> : <div className="dim">Sin curva.</div>}
            </Panel>
          </div>
          <div className="dim" style={{ fontSize: 11, marginTop: 10 }}>Calculadas {fechaHora(C.calculado)} · {C.confirmadas} confirmadas, {C.candidatas} candidatas consideradas.</div>
        </motion.div>
      </AnimatePresence>
    </>
  );
}
