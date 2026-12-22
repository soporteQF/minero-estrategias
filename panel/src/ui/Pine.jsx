import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Copy, Check, Code2, AlertTriangle } from "lucide-react";
import { Panel } from "./base";
import { num } from "../lib/fmt";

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

export function BotonPine({ pine, compacto = false, tipo = "auto", secundario = false }) {
  const [ok, setOk] = useState(false);
  const usarInd = tipo === "indicador" || (tipo === "auto" && pine?.codigo_indicador);
  const codigo = usarInd ? pine?.codigo_indicador : pine?.codigo;
  if (!codigo) return null;
  const etiqueta = usarInd ? "Copiar indicador" : (secundario ? "Copiar estrategia" : "Copiar Pine");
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

export function PanelPine({ pine }) {
  if (!pine) return null;
  const cc = pine.concordancia;
  const hayInd = !!pine.codigo_indicador;
  const sintaxisOk = pine.sintaxis === "ok" && (!hayInd || pine.sintaxis_indicador === "ok");
  const irAOps = (ev) => { ev.preventDefault(); document.getElementById("ultimas-ops")?.scrollIntoView({ behavior: "smooth", block: "start" }); };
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
            {hayInd && <BotonPine pine={pine} tipo="estrategia" secundario />}
            <BotonPine pine={pine} tipo={hayInd ? "indicador" : "estrategia"} />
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
            {hayInd ? (
              <>
                <li><b>Para operar:</b> copia el <b>indicador</b>, pégalo en el Editor de Pine y pulsa <b>Añadir al gráfico</b>. Para avisos, crea una alerta con <b>Cualquier llamada a alert()</b>.</li>
                <li><b>Para comprobar:</b> copia también la <b>estrategia</b> y en el Probador de estrategias revisa que coincida con las <a href="#ultimas-ops" onClick={irAOps}>últimas operaciones</a> de esta página.</li>
              </>
            ) : (
              <li>Copia el script, pégalo en el Editor de Pine y en el Probador de estrategias revisa que coincida con las <a href="#ultimas-ops" onClick={irAOps}>últimas operaciones</a> de esta página.</li>
            )}
          </ol>

          <div className="pine-datos">
            {cc && (
              <div className="pine-dato">
                <span className="muted">Vela a vela contra el minero, 2024 en adelante</span>
                <b className="num">{num(cc.pct_entradas, 1)} % <small>de entradas iguales</small></b>
                <span className="muted">{num(cc.pct_salidas, 1)} % salen en la misma vela · {num(cc.ops_minero)} operaciones</span>
              </div>
            )}
            <div className="pine-dato">
              <span className="muted">Revisión de sintaxis</span>
              <b>{sintaxisOk ? "Sin errores" : (pine.sintaxis !== "ok" ? pine.sintaxis : pine.sintaxis_indicador)}</b>
              <span className="muted">{hayInd ? "en los dos scripts, " : ""}con un analizador público de Pine; TradingView no permite compilar desde fuera</span>
            </div>
          </div>

          {(pine.avisos || []).length > 0 && (
            <ul className="pine-avisos">{pine.avisos.map((a) => <li key={a}>{a}</li>)}</ul>
          )}
        </>
      )}
    </Panel>
  );
}
