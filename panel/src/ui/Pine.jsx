import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Copy, Check, Download, Code2, ChevronDown, AlertTriangle } from "lucide-react";
import { Panel, EASE } from "./base";
import { num, usd, signoClase } from "../lib/fmt";

function copiar(texto, listo) {
  const fallar = () => {
    const t = document.createElement("textarea");
    t.value = texto; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    try { document.execCommand("copy"); listo(); } catch { /* nada */ }
    document.body.removeChild(t);
  };
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(texto).then(listo, fallar);
  else fallar();
}

function descargar(nombre, texto) {
  const url = URL.createObjectURL(new Blob([texto], { type: "text/plain" }));
  const a = document.createElement("a");
  a.href = url; a.download = `${nombre}.pine`; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function BotonPine({ pine, compacto = false, tipo = "auto", secundario = false }) {
  const [ok, setOk] = useState(false);
  const usarInd = tipo === "indicador" || (tipo === "auto" && pine?.codigo_indicador);
  const codigo = usarInd ? pine?.codigo_indicador : pine?.codigo;
  if (!codigo) return null;
  const etiqueta = usarInd ? "Copiar indicador" : (secundario ? "Copiar estrategia (probador)" : "Copiar Pine");
  return (
    <button
      className={`${secundario ? "boton-sec" : "boton-pine"} ${ok ? "hecho" : ""} ${compacto ? "compacto" : ""}`}
      onClick={(ev) => { ev.stopPropagation(); copiar(codigo, () => { setOk(true); setTimeout(() => setOk(false), 2200); }); }}
      title={usarInd ? "Copia el indicador para operar en vivo en TradingView" : "Copia el script de estrategia para el Probador de estrategias de TradingView"}
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={ok ? "s" : "n"} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.18 }} style={{ display: "inline-flex", alignItems: "center", gap: 7 }}>
          {ok ? <Check size={15} /> : <Copy size={15} />}
          {ok ? "Copiado" : etiqueta}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

export function PanelPine({ pine, nombre }) {
  const [ver, setVer] = useState(false);
  const [cual, setCual] = useState("indicador");
  if (!pine) return null;
  const cc = pine.concordancia;
  const ctl = pine.control || [];
  return (
    <Panel style={{ marginBottom: 16 }} retraso={0.12}>
      <div className="panel-cab">
        <div>
          <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}><Code2 size={17} className="acento" /> Para TradingView</h3>
          <div className="sub">
            {pine.codigo
              ? `Pine Script v6 generado por el minero el ${pine.generado}. Se vuelve a generar solo si la estrategia cambia.`
              : "Esta estrategia usa bloques que TradingView no puede reproducir con fidelidad, así que no se generó el script."}
          </div>
        </div>
        {pine.codigo && (
          <div className="pine-acciones">
            <button className="boton-sec" title="Descarga los dos scripts" onClick={() => { descargar(nombre + "_estrategia", pine.codigo); if (pine.codigo_indicador) setTimeout(() => descargar(nombre + "_indicador", pine.codigo_indicador), 300); }}><Download size={15} /> Descargar</button>
            {pine.codigo_indicador && <BotonPine pine={pine} tipo="estrategia" secundario />}
            <BotonPine pine={pine} tipo={pine.codigo_indicador ? "indicador" : "estrategia"} />
          </div>
        )}
      </div>

      {!pine.codigo && (pine.faltantes || []).map((f) => (
        <div key={f} className="nota warn" style={{ marginTop: 10 }}><AlertTriangle size={16} className="warn" style={{ flex: "none" }} /><span>{f}</span></div>
      ))}

      {pine.codigo && (
        <>
          <ol className="pine-pasos">
            <li>Abre <b>{pine.simbolo_tv}</b> o <b>{pine.micro_tv}</b> en velas de <b>{pine.tf?.replace("M", "")} min</b> con el horario extendido activado.</li>
            {pine.codigo_indicador ? (
              <>
                <li><b>Para operar:</b> pega el <b>indicador</b> en el Editor de Pine y pulsa <b>Añadir al gráfico</b>. Marca las señales LARGO y CORTO al cierre de la vela, la entrada, el stop y la salida con sus precios, y una tabla con el estado de hoy. Para avisos, crea una alerta con <b>Cualquier llamada a alert()</b>.</li>
                <li><b>Para comprobar:</b> pega también el <b>script de estrategia</b> y en el Probador de estrategias revisa que las operaciones de abajo salgan el mismo día, a la misma hora y en la misma dirección. Si tu plan lo permite, activa <b>Bar Magnifier</b>.</li>
              </>
            ) : (
              <>
                <li>En el Editor de Pine, pega el script, guárdalo y pulsa <b>Añadir al gráfico</b>. Si tu plan lo permite, activa <b>Bar Magnifier</b> en Propiedades.</li>
                <li>En el Probador de estrategias, revisa que las operaciones de abajo aparezcan el mismo día, a la misma hora y en la misma dirección.</li>
              </>
            )}
          </ol>

          <div className="pine-datos">
            {cc && (
              <div className="pine-dato">
                <span className="muted">Vela a vela contra el minero, 2024 en adelante</span>
                <b className="num">{num(cc.pct_entradas, 1)} % <small>de entradas iguales</small></b>
                <span className="muted">{num(cc.pct_salidas, 1)} % salen en la misma vela · {num(cc.ops_minero)} operaciones{cc.control_total ? ` · lista de control ${cc.control_iguales} de ${cc.control_total}` : ""}</span>
              </div>
            )}
            <div className="pine-dato">
              <span className="muted">Revisión de sintaxis</span>
              <b>{pine.sintaxis === "ok" && (!pine.codigo_indicador || pine.sintaxis_indicador === "ok") ? "Sin errores" : (pine.sintaxis !== "ok" ? pine.sintaxis : pine.sintaxis_indicador)}</b>
              <span className="muted">{pine.codigo_indicador ? "en los dos scripts, " : ""}con un analizador público de Pine; TradingView no permite compilar desde fuera</span>
            </div>
            <div className="pine-dato">
              <span className="muted">Distancias en puntos</span>
              <b className="num">{num(pine.ref, 2)}</b>
              <span className="muted">precio de referencia con el que se escalan</span>
            </div>
          </div>

          {(pine.avisos || []).length > 0 && (
            <ul className="pine-avisos">{pine.avisos.map((a) => <li key={a}>{a}</li>)}</ul>
          )}

          {ctl.length > 0 && (
            <>
              <div className="pine-sub">Lista de control · operaciones que el minero espera (hora de Nueva York)</div>
              <div className="tabla-scroll">
                <table className="tabla pine-tabla">
                  <thead>
                    <tr><th>Fecha</th><th>Entrada</th><th>Lado</th><th className="der">Precio</th><th>Salida</th><th className="der">Precio</th><th>Motivo</th><th className="der">Resultado</th></tr>
                  </thead>
                  <tbody>
                    {[...ctl].reverse().map((o, i) => (
                      <tr key={i}>
                        <td className="num">{o.fecha}</td>
                        <td className="num">{o.entrada}</td>
                        <td className={o.dir === "compra" ? "up" : "down"}>{o.dir === "compra" ? "Compra" : "Venta"}</td>
                        <td className="num der">{num(o.px_ent, 2)}</td>
                        <td className="num">{o.fecha_salida !== o.fecha ? `${o.fecha_salida} ` : ""}{o.salida}{o.velas_5m && <span className="pine-5m" title="Ese día solo hay velas de 5 minutos en los datos del minero: la hora de salida puede variar hasta 5 min."> ±5</span>}</td>
                        <td className="num der">{num(o.px_sal, 2)}</td>
                        <td className="muted">{o.razon}</td>
                        <td className={`num der ${signoClase(o.pnl)}`}>{usd(o.pnl, { signo: true })}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="nota-pie muted">Los precios pueden diferir unos ticks: TradingView no usa exactamente nuestras velas. Lo que debe coincidir es el día, la hora y la dirección. El resultado está en dinero de 1 micro al precio de hoy.</div>
            </>
          )}

          <button className="pine-ver" onClick={() => setVer(!ver)}>
            <ChevronDown size={15} style={{ transform: ver ? "rotate(180deg)" : "none", transition: "transform .25s" }} />
            {ver ? "Ocultar el código" : "Ver el código"}
          </button>
          <AnimatePresence initial={false}>
            {ver && (
              <motion.pre className="pine-codigo" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: EASE }}>
                {pine.codigo_indicador && (
                  <div className="pine-pestanas">
                    <button className={cual === "indicador" ? "activa" : ""} onClick={() => setCual("indicador")}>Indicador</button>
                    <button className={cual === "estrategia" ? "activa" : ""} onClick={() => setCual("estrategia")}>Estrategia (probador)</button>
                  </div>
                )}
                <code>{cual === "indicador" && pine.codigo_indicador ? pine.codigo_indicador : pine.codigo}</code>
              </motion.pre>
            )}
          </AnimatePresence>
        </>
      )}
    </Panel>
  );
}
