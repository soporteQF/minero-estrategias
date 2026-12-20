import { Fragment, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Building2, Trophy, Wallet, AlertTriangle, ChevronDown } from "lucide-react";
import { useEnVista } from "../lib/vista";
import { Insignia, Contador, EASE } from "../ui/base";
import { usd, num, pct, signoClase } from "../lib/fmt";

function BarraPasa({ e, c }) {
  const enVista = useEnVista();
  const v = c ?? e;
  if (v === null || v === undefined) return <span className="dim">—</span>;
  const col = v >= 50 ? "#2ee6a6" : v >= 35 ? "#8b9bff" : "#f5b544";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, justifyContent: "flex-end" }}>
      <div className="pasa-riel" title={`2017-2023: ${num(e, 0)} % · 2024 en adelante: ${num(c, 0)} %`}>
        {e !== null && e !== undefined && <div className="pasa-marca" style={{ left: `${Math.min(100, e)}%` }} />}
        <motion.div initial={{ width: 0 }} animate={enVista ? { width: `${Math.min(100, v)}%` } : undefined} transition={{ duration: 1, ease: EASE }}
          style={{ height: "100%", background: `linear-gradient(90deg, ${col}33, ${col})`, borderRadius: 4 }} />
      </div>
      <span className="num" style={{ width: 38, textAlign: "right" }}>{num(v, 0)}%</span>
    </div>
  );
}

function precioTexto(p) {
  if (!p) return "—";
  if (p.evaluacion === null || p.evaluacion === undefined) return null;
  return `${usd(p.evaluacion)}${p.periodo === "mensual" ? "/mes" : ""}${p.activacion ? ` + ${usd(p.activacion)}` : ""}`;
}

export default function Cuentas({ prop }) {
  const enVista = useEnVista();
  const [abierta, setAbierta] = useState(null);
  if (!prop || !prop.cuentas?.length) {
    return <div className="muted">Todavía no se cruzó con las reglas de fondeo. Se calcula en la próxima corrida nocturna.</div>;
  }
  const cs = prop.cuentas;
  const mejor = cs[0];
  const mc = mejor.ciego || mejor.entreno || {};
  const r = prop.dinero_real || {};
  return (
    <>
      <div className="rejilla g-cuentas">
        <motion.div className="mejor-cuenta" initial={{ opacity: 0, y: 10 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ duration: 0.6, ease: EASE }}>
          <div className="mc-brillo" />
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10, position: "relative" }}>
            <div>
              <div className="dim" style={{ fontSize: 11, display: "flex", gap: 6, alignItems: "center" }}><Trophy size={12} />La que mejor le calza</div>
              <div style={{ fontSize: 19, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 4 }}>{mejor.firma} <span className="muted" style={{ fontWeight: 450 }}>{mejor.programa}</span></div>
            </div>
            {mejor.no_verificado?.length > 0 && <Insignia clase="alerta">{mejor.no_verificado.length} sin verificar</Insignia>}
          </div>
          <div className="mc-cifras">
            <div><div className="dim">Pasa la evaluación</div><div className="num grande"><Contador valor={mc.pasa_pct || 0} tipo="num" decimales={0} />%</div></div>
            <div><div className="dim">Sesiones para pasar</div><div className="num grande">{num(mc.ses_pasar_med, 0)}</div></div>
            <div><div className="dim">Cobrado por cuenta comprada</div><div className="num grande up">{usd(mc.pagado_medio)}</div></div>
            <div><div className="dim">Neto del precio</div><div className={`num grande ${signoClase(mc.valor_esperado)}`}>{mc.valor_esperado === null || mc.valor_esperado === undefined ? "—" : usd(mc.valor_esperado, { signo: true })}</div></div>
          </div>
          <div className="dim" style={{ fontSize: 11.5, position: "relative" }}>
            Cifras de 2024 en adelante. Manejo en la evaluación: {mejor.eval.micros} micros{mejor.eval.stop_dia ? `, stop diario ${usd(mejor.eval.stop_dia)}` : ""}{mejor.eval.meta_dia ? `, meta diaria ${usd(mejor.eval.meta_dia)}` : ""}.
          </div>
        </motion.div>
        <motion.div className="real-cuenta" initial={{ opacity: 0, y: 10 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ duration: 0.6, ease: EASE, delay: 0.1 }}>
          <div className="dim" style={{ fontSize: 11, display: "flex", gap: 6, alignItems: "center" }}><Wallet size={12} />Dinero real, sin reglas de firma</div>
          {r.micros_sugeridos > 0 ? (
            <div style={{ fontSize: 15, fontWeight: 550, marginTop: 6 }}>Con {usd(r.capital)}: <span className="up">{r.micros_sugeridos} {r.micros_sugeridos === 1 ? "micro" : "micros"}</span></div>
          ) : (
            <div style={{ fontSize: 15, fontWeight: 550, marginTop: 6 }}>Con {usd(r.capital)} <span className="warn-t">no alcanza para 1 micro</span></div>
          )}
          <div className="t-r" style={{ marginTop: 12, fontSize: 12.5 }}><span className="muted">Ganancia esperada al año, por micro</span><b className="num up">{usd(r.anual_por_micro)}</b></div>
          <div className="t-r" style={{ marginTop: 6, fontSize: 12.5 }}><span className="muted">Caída en un año malo (95 %), por micro</span><b className="num down">−{usd(r.dd95_por_micro)}</b></div>
          <div className="t-r" style={{ marginTop: 6, fontSize: 12.5 }}><span className="muted">Capital necesario por micro</span><b className="num">{usd(r.capital_para_1_micro)}</b></div>
          <div className="dim" style={{ fontSize: 11, marginTop: 10 }}>Tamaño para que la caída de un año malo no pase del 20 % del capital.</div>
        </motion.div>
      </div>

      <div style={{ overflowX: "auto", marginTop: 16 }}>
        <table className="tabla tabla-cuentas">
          <thead>
            <tr>
              <th>Cuenta 50K</th><th className="der">Pasa</th><th className="der">Sesiones</th><th className="der">Cobra si pasa</th>
              <th className="der">Cobrado por cuenta</th><th className="der">Precio</th><th className="der">Neto por cuenta</th><th>Manejo eval</th><th />
            </tr>
          </thead>
          <tbody>
            {cs.map((f, i) => {
              const c = f.ciego || f.entreno || {};
              const pt = precioTexto(f.precio);
              const abiertaEsta = abierta === f.regla;
              return (
                <Fragment key={f.regla}>
                  <motion.tr initial={{ opacity: 0, x: -6 }} animate={enVista ? { opacity: 1, x: 0 } : undefined} transition={{ delay: 0.05 + Math.min(i, 12) * 0.04 }}
                    onClick={() => setAbierta(abiertaEsta ? null : f.regla)} style={{ cursor: "pointer" }}>
                    <td>
                      <b style={{ fontWeight: 550 }}>{f.firma}</b> <span className="muted">{f.programa}</span>
                      {f.mercado === "cfd" && <span style={{ marginLeft: 6 }}><Insignia clase="neutra">CFD</Insignia></span>}
                    </td>
                    <td className="der"><BarraPasa e={f.entreno?.pasa_pct} c={f.ciego?.pasa_pct} /></td>
                    <td className="num der">{num(c.ses_pasar_med, 0)}</td>
                    <td className="num der muted">{c.cobra_si_pasa_pct === null || c.cobra_si_pasa_pct === undefined ? "—" : pct(c.cobra_si_pasa_pct, 0)}</td>
                    <td className="num der up">{usd(c.pagado_medio)}</td>
                    <td className="num der muted" style={{ whiteSpace: "nowrap" }}>{pt || <span className="warn-t">sin verificar</span>}</td>
                    <td className={`num der ${signoClase(c.valor_esperado)}`} style={{ fontWeight: 550 }}>{c.valor_esperado === null || c.valor_esperado === undefined ? "—" : usd(c.valor_esperado, { signo: true })}</td>
                    <td className="num muted" style={{ whiteSpace: "nowrap" }}>{f.eval.micros} µ · {f.eval.stop_dia ? usd(f.eval.stop_dia) : "sin stop"} · {f.eval.meta_dia ? usd(f.eval.meta_dia) : "sin meta"}</td>
                    <td style={{ width: 70 }}>
                      <span style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
                        {f.no_verificado?.length > 0 && <AlertTriangle size={13} className="warn-t" />}
                        <ChevronDown size={14} className="dim" style={{ transform: abiertaEsta ? "rotate(180deg)" : "none", transition: "transform .25s" }} />
                      </span>
                    </td>
                  </motion.tr>
                  <AnimatePresence>
                    {abiertaEsta && (
                      <tr className="fila-detalle">
                        <td colSpan={9}>
                          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.3, ease: EASE }} style={{ overflow: "hidden" }}>
                            <div className="detalle-cuenta">
                              <div>
                                <div className="ojo-mini dim">2017-2023 contra 2024 en adelante</div>
                                <div className="t-r"><span className="muted">Pasa</span><span className="num">{num(f.entreno?.pasa_pct, 0)} % → {num(f.ciego?.pasa_pct, 0)} %</span></div>
                                <div className="t-r"><span className="muted">Cobrado por cuenta</span><span className="num">{usd(f.entreno?.pagado_medio)} → {usd(f.ciego?.pagado_medio)}</span></div>
                                <div className="t-r"><span className="muted">Sin adaptar (1 micro, sin stop ni meta)</span><span className="num">pasa {num(f.sin_adaptar?.pasa_pct, 0)} %</span></div>
                                <div className="t-r"><span className="muted">Manejo en la fondeada</span><span className="num">{f.fondeada ? `${f.fondeada.micros} µ · ${f.fondeada.stop_dia ? usd(f.fondeada.stop_dia) : "sin stop"} · ${f.fondeada.meta_dia ? usd(f.fondeada.meta_dia) : "sin meta"}` : "no simulada"}</span></div>
                              </div>
                              <div>
                                <div className="ojo-mini dim" style={{ display: "flex", gap: 6, alignItems: "center" }}><Building2 size={11} />Lo que no se pudo verificar en la web de la firma</div>
                                {f.no_verificado?.length ? f.no_verificado.map((n) => <div key={n} className="nv"><AlertTriangle size={11} className="warn-t" />{n}</div>)
                                  : <div className="up" style={{ fontSize: 12.5 }}>Todo verificado en las fuentes de la firma.</div>}
                              </div>
                            </div>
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
    </>
  );
}
