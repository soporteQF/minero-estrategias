import { Fragment, useMemo, useState } from "react";
import { motion, AnimatePresence, LayoutGroup } from "motion/react";
import { Library, Layers, Wallet, Target, Banknote, ChevronDown, Crown, Sparkles } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Panel, Contador, Insignia, Segmentado, Cabecera, EASE } from "../ui/base";
import { usd, num, nombreBonito, fechaHora, enDemo, etapaDe } from "../lib/fmt";
import { NombreEst } from "../ui/etapas";
import { BotonPine, EtapaPine, AvisosPine } from "../ui/Pine";
import { Limpia } from "./Ficha";

const ANIOS = { pasa: ["viva", "2014-16: pasa"], duda: ["neutra", "2014-16: en duda"], no_pasa: ["alerta", "2014-16: no pasa"] };

const USOS = [
  { v: "real", t: "Capital propio", i: Wallet },
  { v: "evaluacion", t: "Pasar evaluación", i: Target },
  { v: "fondeada", t: "Cuenta fondeada", i: Banknote },
];

const EXPLICA = {
  real: "Rendimiento anual de 2024 en adelante sobre el capital que pide cada micro para que el peor año probable (95 %) no caiga más del 20 % de la cuenta. Ese capital se mide con 2017 a 2023.",
  evaluacion: "Probabilidad de pasar la evaluación de 50K en 2024 en adelante, con el manejo (micros, stop y meta diaria) elegido en 2017 a 2023. Si la mitad de los intentos tarda más de 20 sesiones, el puntaje baja.",
  fondeada: "Lo que se cobra en promedio por cada cuenta fondeada en 2024 en adelante, con el manejo que más cobra sin quemar más de la mitad de las cuentas en 2017 a 2023.",
};

const COLOR_FAM = ["#8b9bff", "#2ee6a6", "#f5b544", "#ff7ab6", "#5fd3ff", "#c49bff", "#ff9a62", "#9be15d"];

function colorFam(f) {
  const n = parseInt((f || "F01").slice(1), 10) || 1;
  return COLOR_FAM[(n - 1) % COLOR_FAM.length];
}

// "FTMO FTMO Challenge 2-Step 50K (CFD)" -> "Challenge 2-Step 50K"; "Combine 50K -> Express Funded" -> "Combine 50K"
function prog(f) {
  let p = (f.programa || "").replace(/\s*->.*$/, "").replace(/\s*\([^)]*\)/g, "").trim();
  if (p.toLowerCase().startsWith((f.firma || "").toLowerCase())) p = p.slice(f.firma.length).trim();
  return p;
}

function firmasDe(items) {
  const m = new Map();
  items.forEach((x) => (x.usos?.firmas || []).forEach((f) => m.set(f.regla, `${f.firma} ${prog(f)}`)));
  return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
}

// +10 % por cada mercado hermano donde la misma estrategia también aguanta (nunca resta)
export function factorHermanos(x) {
  const h = x.usos?.hermanos || {};
  return 1 + 0.1 * Object.values(h).filter((v) => v.aguanta).length;
}

export function Hermanos({ h, sym }) {
  const e = Object.entries(h || {});
  if (!e.length) return null;
  return (
    <span className="hermanos" title={`La misma estrategia en otros mercados de su clase. Aguanta si gana en 2017-2023 (PF 1,05 o más) y no pierde de 2024 en adelante.`}>
      {e.map(([k, v]) => <span key={k} className={`herm ${v.aguanta ? "si" : "no"}`}>{k}</span>)}
    </span>
  );
}

function fila(x, uso, regla) {
  const u = x.usos || {};
  if (uso === "real") {
    const r = u.real || {};
    return { puntaje: r.puntaje, r };
  }
  const fs = u.firmas || [];
  const f = regla === "mejor"
    ? fs.reduce((best, y) => ((y[uso]?.puntaje ?? -1) > (best?.[uso]?.puntaje ?? -1) ? y : best), null)
    : fs.find((y) => y.regla === regla);
  if (!f || !f[uso]) return { puntaje: null };
  return { puntaje: f[uso].puntaje, f, d: f[uso] };
}

function Barra({ v, max, color }) {
  const enVista = useEnVista();
  const w = max > 0 && v !== null && v !== undefined ? Math.max(0.02, Math.min(1, v / max)) : 0;
  return (
    <div className="bib-riel">
      <motion.div className="bib-barra" initial={{ width: 0 }} animate={enVista ? { width: `${w * 100}%` } : undefined}
        transition={{ duration: 0.9, ease: EASE }} style={{ background: `linear-gradient(90deg, ${color}26, ${color})` }} />
    </div>
  );
}

function textoManejo(m) {
  if (!m) return "—";
  const p = [`${m.micros} micro${m.micros === 1 ? "" : "s"}`];
  if (m.stop_dia) p.push(`stop ${usd(m.stop_dia)}`);
  if (m.meta_dia) p.push(`meta ${usd(m.meta_dia)}`);
  return p.join(" · ");
}

function Podio({ filas, uso }) {
  const enVista = useEnVista();
  return (
    <div className="bib-podio">
      {filas.slice(0, 3).map((r, i) => {
        const x = r.x;
        const col = colorFam(x.familia);
        let grande, pie;
        if (uso === "real") {
          grande = `${num(r.puntaje, 1)} %`;
          pie = `al año sobre ${usd(r.r.capital_por_micro)} por micro`;
        } else if (uso === "evaluacion") {
          grande = `${num(r.d.pasa_pct, 0)} %`;
          pie = `pasa en ${r.f.firma}, mediana ${num(r.d.ses, 0)} sesiones`;
        } else {
          grande = usd(r.d.cobrado);
          pie = `por cuenta en ${r.f.firma}, ${num(r.d.quema_pct, 0)} % se queman`;
        }
        return (
          <motion.div key={x.huella} className={`bib-carta ${i === 0 ? "oro" : ""}`} style={{ "--fam": col }}
            initial={{ opacity: 0, y: 14, scale: 0.98 }} animate={enVista ? { opacity: 1, y: 0, scale: 1 } : undefined}
            transition={{ duration: 0.6, ease: EASE, delay: 0.08 * i }}>
            <div className="bib-carta-brillo" />
            <div className="bib-carta-cab">
              <span className="bib-puesto num">{i === 0 ? <Crown size={13} /> : `#${i + 1}`}</span>
              <span className="chip-fam" style={{ "--fam": col }}>{x.familia}</span>
            </div>
            <div className="bib-carta-nombre"><NombreEst n={x.nombre} grande /></div>
            <div className="dim" style={{ fontSize: 11.5 }}>{x.simbolo} · {x.tf} · {x.estado === "en biblioteca" ? "guardada" : x.estado === "viva" ? "en papel" : x.estado}</div>
            <div className="bib-carta-cifra num">{grande}</div>
            <div className="muted" style={{ fontSize: 12 }}>{pie}</div>
          </motion.div>
        );
      })}
    </div>
  );
}

export default function Biblioteca({ datos }) {
  const enVista = useEnVista();
  const b = datos.biblioteca || { items: [] };
  const items = b.items || [];
  const [uso, setUso] = useState("real");
  const [regla, setRegla] = useState("mejor");
  const [soloRep, setSoloRep] = useState(true);
  const [abierta, setAbierta] = useState(null);
  const [ver, setVer] = useState(12);

  const firmas = useMemo(() => firmasDe(items), [items]);
  const familias = new Set(items.map((x) => x.familia)).size;
  const enPapel = items.filter((x) => x.estado !== "en biblioteca").length;
  const puntuadas = items.filter((x) => x.usos).length;

  const filas = useMemo(() => {
    const out = items.map((x) => ({ x, ...fila(x, uso, regla) })).filter((r) => r.puntaje !== null && r.puntaje !== undefined);
    out.forEach((r) => (r.orden = r.puntaje * factorHermanos(r.x) * (1 + 0.1 * Math.min(r.x.ops_semana || 0, 5) / 5)));
    out.sort((a, b) => b.orden - a.orden);
    const vistas = new Set();
    out.forEach((r) => { r.rep = !vistas.has(r.x.familia); vistas.add(r.x.familia); });
    return soloRep ? out.filter((r) => r.rep) : out;
  }, [items, uso, regla, soloRep]);
  const max = filas.length ? Math.max(...filas.map((r) => r.puntaje)) : 0;

  if (!items.length) {
    return (
      <>
        <Cabecera ojo="Biblioteca" titulo={<span className="grad">Estrategias guardadas</span>} texto="Aquí se guarda toda estrategia que aprueba las 16 pruebas." />
        <Panel><div className="muted">Todavía está vacía. Se llena en la próxima corrida nocturna.</div></Panel>
      </>
    );
  }

  const colUso = { real: "#2ee6a6", evaluacion: "#8b9bff", fondeada: "#f5b544" }[uso];

  return (
    <>
      <Cabecera
        ojo="Biblioteca"
        titulo={<span className="grad">Todo lo que aprobó, ordenado por uso</span>}
        texto="Cada estrategia que pasa las 16 pruebas se guarda aquí, aunque se parezca a otra. Una misma estrategia puede servir para tu capital, para pasar una evaluación o para cobrar en una cuenta fondeada, y cada uso se mide distinto."
      />

      <div className="rejilla g-kpi">
        {[
          { i: Library, t: "Guardadas", v: items.length, p: `${puntuadas} puntuadas por uso` },
          { i: Layers, t: "Familias", v: familias, p: "grupos de estrategias que se mueven parecido" },
          { i: Target, t: "Cuentas comparadas", v: firmas.length, p: "programas de 50K con sus reglas investigadas" },
        ].map((k, i) => (
          <Panel key={k.t} className="kpi" retraso={i * 0.05}>
            <div className="etq"><k.i size={14} strokeWidth={1.8} />{k.t}</div>
            <div className="val"><Contador valor={k.v} tipo="num" /></div>
            <div className="pie">{k.p}</div>
          </Panel>
        ))}
      </div>

      <div className="bib-controles">
        <LayoutGroup id="bib-uso">
          <div className="bib-usos">
            {USOS.map((u) => (
              <button key={u.v} className={uso === u.v ? "on" : ""} onClick={() => { setUso(u.v); setAbierta(null); }}>
                {uso === u.v && <motion.div layoutId="bib-uso-sel" className="bib-uso-sel" transition={{ type: "spring", stiffness: 380, damping: 34 }} />}
                <u.i size={15} strokeWidth={1.9} /><span>{u.t}</span>
              </button>
            ))}
          </div>
        </LayoutGroup>
        <label className="bib-toggle">
          <input type="checkbox" checked={soloRep} onChange={(e) => setSoloRep(e.target.checked)} />
          <span className="bib-toggle-riel"><span /></span>
          Solo la mejor de cada familia
        </label>
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={uso} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.35, ease: EASE }}>
          <div className="muted bib-explica">{EXPLICA[uso]}</div>

          {uso !== "real" && (
            <div className="bib-firmas">
              <button className={regla === "mejor" ? "on" : ""} onClick={() => setRegla("mejor")}>La mejor firma para cada una</button>
              {firmas.map(([id, n]) => (
                <button key={id} className={regla === id ? "on" : ""} onClick={() => setRegla(id)}>{n}</button>
              ))}
            </div>
          )}


          <Panel style={{ marginTop: 16 }}>
            <div className="panel-cab">
              <div>
                <h3>Ranking {USOS.find((u) => u.v === uso).t.toLowerCase()}</h3>
                <div className="sub">{filas.length} estrategias{soloRep ? ", una por familia" : ""}. Cifras de 2024 en adelante, nunca usadas para elegir. El orden suma un 10 % por cada mercado hermano (en verde) donde la misma estrategia también aguanta y hasta un 10 % a las que operan más seguido, porque se confirman antes.</div>
              </div>
            </div>
            <div className="tabla-scroll">
              <table className="tabla bib-tabla">
                <thead>
                  <tr>
                    <th style={{ width: 34 }}>#</th>
                    <th>Estrategia</th>
                    {uso === "real" && <><th className="der">Al año sobre capital</th><th className="der">Capital por micro</th><th className="der">Gana por micro al año</th><th className="der">Peor caída por micro</th></>}
                    {uso === "evaluacion" && <><th>Firma</th><th className="der">Pasa</th><th className="der">Sesiones</th><th className="der">Se quema</th><th>Manejo</th></>}
                    {uso === "fondeada" && <><th>Firma</th><th className="der">Cobrado por cuenta</th><th className="der">Llega a retirar</th><th className="der">Se quema</th><th>Manejo</th></>}
                    <th style={{ width: 28 }} />
                  </tr>
                </thead>
                <tbody>
                  {filas.slice(0, ver).map((r, i) => {
                    const x = r.x;
                    const abierto = abierta === x.huella;
                    const col = colorFam(x.familia);
                    return (
                      <Fragment key={x.huella}>
                        <motion.tr className={`bib-fila ${abierto ? "abierta" : ""}`} onClick={() => setAbierta(abierto ? null : x.huella)}
                          initial={{ opacity: 0, x: -6 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ duration: 0.4, ease: EASE, delay: Math.min(i, 12) * 0.025 }}>
                          <td className="num dim">{i + 1}</td>
                          <td>
                            <div className="bib-nombre">
                              <span className="chip-fam" style={{ "--fam": col }}>{x.familia}</span>
                              <NombreEst n={x.nombre} />
                              {x.estado !== "en biblioteca" && <Insignia clase={x.estado}>{x.estado === "viva" ? "en papel" : x.estado}</Insignia>}
                              {ANIOS[x.validacion_limpia?.veredicto] && <Insignia clase={ANIOS[x.validacion_limpia.veredicto][0]}>{ANIOS[x.validacion_limpia.veredicto][1]}</Insignia>}
                              {(x.estadisticos || []).map((t) => <span key={t} className="chip-est">{t}</span>)}
                            </div>
                            <div className="dim" style={{ fontSize: 11, marginTop: 2, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                              <span>{x.simbolo} · {x.tf} · {x.resumen?.pruebas || "—"} pruebas · {num(x.ops_semana, 1)} operaciones por semana</span>
                              <Hermanos h={x.usos?.hermanos} />
                            </div>
                          </td>
                          {uso === "real" && (
                            <>
                              <td className="der"><div className="bib-celda-barra"><Barra v={r.puntaje} max={max} color={colUso} /><span className="num">{num(r.puntaje, 1)} %</span></div></td>
                              <td className="der num">{usd(r.r.capital_por_micro)}</td>
                              <td className="der num up">{usd(r.r.anual_por_micro_ciego)}</td>
                              <td className="der num down">{usd(r.r.dd_ciego_por_micro)}</td>
                            </>
                          )}
                          {uso !== "real" && (
                            <>
                              <td className="nowrap">{r.f.firma} <span className="muted">{prog(r.f)}</span>{r.f.mercado === "cfd" && <span style={{ marginLeft: 6 }}><Insignia clase="neutra">CFD</Insignia></span>}</td>
                              {uso === "evaluacion" ? (
                                <>
                                  <td className="der"><div className="bib-celda-barra"><Barra v={r.d.pasa_pct} max={100} color={colUso} /><span className="num">{num(r.d.pasa_pct, 0)} %</span></div></td>
                                  <td className="der num">{num(r.d.ses, 0)}</td>
                                  <td className="der num down">{num(r.d.quema_pct, 0)} %</td>
                                </>
                              ) : (
                                <>
                                  <td className="der"><div className="bib-celda-barra"><Barra v={r.d.cobrado} max={max} color={colUso} /><span className="num">{usd(r.d.cobrado)}</span></div></td>
                                  <td className="der num">{num(r.d.cobra_pct, 0)} %</td>
                                  <td className="der num down">{num(r.d.quema_pct, 0)} %</td>
                                </>
                              )}
                              <td className="dim nowrap" style={{ fontSize: 12 }}>{textoManejo(r.d.manejo)}</td>
                            </>
                          )}
                          <td><ChevronDown size={14} className="dim" style={{ transform: abierto ? "rotate(180deg)" : "none", transition: "transform .25s" }} /></td>
                        </motion.tr>
                        <AnimatePresence>
                          {abierto && (
                            <tr className="bib-detalle">
                              <td colSpan={9}>
                                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: EASE }} style={{ overflow: "hidden" }}>
                                  <Detalle x={x} est={(datos.estrategias || []).find((e) => e.nombre === x.nombre)} />
                                </motion.div>
                              </td>
                            </tr>
                          )}
                        </AnimatePresence>
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {filas.length > ver && (
              <button className="boton-sec" style={{ marginTop: 12 }} onClick={() => setVer(ver + 20)}>Ver {Math.min(20, filas.length - ver)} más</button>
            )}
          </Panel>
        </motion.div>
      </AnimatePresence>
    </>
  );
}

function Detalle({ x, est }) {
  const u = x.usos || {};
  const R = x.resumen || {};
  const reglas = x.reglas || {};
  const periodos = [["IS", "2017 a 2021"], ["OOS", "2022 y 2023"], ["CIEGO", "2024 en adelante"]];
  const viva = est && est.estado !== "retirada";
  return (
    <div className="bib-det">
      {x.pine && (
        <div className="bib-pine">
          <div className="bib-pine-cab">
            <span className="dim bib-det-tit" style={{ margin: 0 }}>Para TradingView{x.pine.codigo ? ` · ${x.pine.simbolo_tv} en ${x.pine.tf?.replace("M", "")} min` : ""}</span>
            <div className="pine-acciones"><BotonPine pine={x.pine} tipo="estrategia" secundario compacto /><BotonPine pine={x.pine} tipo="indicador" compacto /></div>
          </div>
          {x.pine.codigo && <EtapaPine etapa={viva ? (enDemo(est) ? "demo" : etapaDe(est)) : "biblioteca"} />}
          <AvisosPine pine={x.pine} />
        </div>
      )}
      <div>
        {["NQ", "ES"].includes(x.simbolo) && <div style={{ marginBottom: 14 }}><Limpia v={x.validacion_limpia} clase="indices" /></div>}
        <div className="dim bib-det-tit">Cómo opera</div>
        <ul className="bib-reglas">
          {(reglas.entrada || []).concat(reglas.salida || []).slice(0, 7).map((t, i) => <li key={i}>{t}</li>)}
        </ul>
        <div className="dim bib-det-tit" style={{ marginTop: 14 }}>Por periodo (1 micro)</div>
        <table className="tabla compacta">
          <thead><tr><th>Periodo</th><th className="der">Ops</th><th className="der">PF</th><th className="der">Neto</th><th className="der">Caída</th></tr></thead>
          <tbody>
            {periodos.map(([k, t]) => R[k] && (
              <tr key={k}><td className="muted">{t}</td><td className="der num">{num(R[k].ops)}</td><td className="der num">{num(R[k].pf, 2)}</td>
                <td className="der num">{usd(R[k].neto)}</td><td className="der num down">{usd(R[k].dd)}</td></tr>
            ))}
          </tbody>
        </table>
        {u.hermanos && Object.keys(u.hermanos).length > 0 && (
          <>
            <div className="dim bib-det-tit" style={{ marginTop: 14 }}>En mercados hermanos (misma estrategia, sin tocar)</div>
            <table className="tabla compacta">
              <thead><tr><th>Mercado</th><th className="der">PF 2017-23</th><th className="der">PF 2024+</th><th className="der">Neto 2024+</th><th className="der">Aguanta</th></tr></thead>
              <tbody>
                {Object.entries(u.hermanos).map(([k, v]) => (
                  <tr key={k}><td className="muted">{k}</td><td className="der num">{num(v.pf, 2)}</td><td className="der num">{num(v.pf_ciego, 2)}</td>
                    <td className={`der num ${v.neto_ciego >= 0 ? "up" : "down"}`}>{usd(v.neto_ciego)}</td><td className="der">{v.aguanta ? <span className="up">sí</span> : <span className="dim">no</span>}</td></tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        <div className="dim" style={{ fontSize: 11, marginTop: 8 }}>Guardada {fechaHora(x.fecha)} · {x.origen}{x.nombre.startsWith("gen_") ? ` · id ${x.nombre.slice(4)}` : ""}</div>
      </div>
      <div>
        <div className="dim bib-det-tit">En cada cuenta de 50K (2024 en adelante)</div>
        <table className="tabla compacta">
          <thead><tr><th>Cuenta</th><th className="der">Pasa</th><th className="der">Sesiones</th><th className="der">Cobrado si fondeada</th><th className="der">Se quema</th></tr></thead>
          <tbody>
            {(u.firmas || []).slice().sort((a, b) => (b.evaluacion?.puntaje ?? -1) - (a.evaluacion?.puntaje ?? -1)).map((f) => (
              <tr key={f.regla}>
                <td className="nowrap">{f.firma} <span className="muted">{prog(f)}</span>{f.no_verificado > 0 && <span className="warn" title="datos de la regla sin verificar"> *</span>}</td>
                <td className="der num">{num(f.evaluacion?.pasa_pct, 0)} %</td>
                <td className="der num">{num(f.evaluacion?.ses, 0)}</td>
                <td className="der num">{f.fondeada ? usd(f.fondeada.cobrado) : "—"}</td>
                <td className="der num down">{f.fondeada ? `${num(f.fondeada.quema_pct, 0)} %` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="dim" style={{ fontSize: 11, marginTop: 8 }}>* La regla tiene datos que no se pudieron verificar en la web de la firma.</div>
      </div>
    </div>
  );
}
