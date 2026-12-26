import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Copy, Check, Code2, AlertTriangle, LineChart, ShieldAlert } from "lucide-react";
import { Panel } from "./base";
import { num, fecha } from "../lib/fmt";

function copiar(texto, listo, mal) {
  const respaldo = () => {
    const t = document.createElement("textarea");
    t.value = texto; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch { /* sin permiso */ }
    document.body.removeChild(t);
    if (ok) listo(); else mal();
  };
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(texto).then(listo, respaldo);
  else respaldo();
}

// El código se baja aparte, una vez por script, para no cargar todos con el panel
const bajados = new Map();
function bajar(nombre, ind) {
  const url = `/pine/${encodeURIComponent(nombre)}${ind ? "_indicador" : ""}.pine.txt`;
  if (!bajados.has(url)) {
    const p = fetch(url, { cache: "no-cache" }).then(async (r) => {
      const t = await r.text();
      if (!r.ok || !t.startsWith("//@version")) throw new Error("sin script");
      return t;
    });
    p.catch(() => bajados.delete(url));
    bajados.set(url, p);
  }
  return bajados.get(url);
}

export function BotonPine({ pine, compacto = false, tipo = "auto", secundario = false }) {
  const [est, setEst] = useState("");
  const usarInd = tipo === "indicador" || (tipo === "auto" && pine?.codigo_indicador);
  const hay = usarInd ? pine?.codigo_indicador : pine?.codigo;
  const nombre = pine?.nombre;
  // se baja antes del clic: el navegador solo deja copiar justo después de pulsar
  useEffect(() => { if (hay && !compacto) bajar(nombre, usarInd).catch(() => {}); }, [hay, nombre, usarInd, compacto]);
  if (!hay) return null;
  const pon = (e) => { setEst(e); setTimeout(() => setEst(""), e === "mal" ? 4000 : 2200); };
  const etiqueta = usarInd ? "Copiar indicador" : "Copiar estrategia";
  return (
    <button
      className={`${secundario ? "boton-sec" : "boton-pine"} ${est === "ok" ? "hecho" : ""} ${compacto ? "compacto" : ""}`}
      onPointerEnter={() => bajar(nombre, usarInd).catch(() => {})}
      onClick={(ev) => { ev.stopPropagation(); bajar(nombre, usarInd).then((t) => copiar(t, () => pon("ok"), () => pon("mal")), () => pon("mal")); }}
      title={usarInd ? "Indicador para operar en TradingView: señales, entrada, stop, objetivo, salida y alertas" : "Script de estrategia para el Probador de estrategias de TradingView"}
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={est || "n"} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.18 }} style={{ display: "inline-flex", alignItems: "center", gap: 7 }}>
          {est === "ok" ? <Check size={15} /> : usarInd ? <LineChart size={15} /> : <Copy size={15} />}
          {est === "ok" ? "Copiado" : est === "mal" ? "No se pudo, prueba otra vez" : etiqueta}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

// Tener script no es permiso para operar: junto al botón va siempre en qué etapa está
const ETAPA_PINE = {
  0: ["Retirada", "Dejó de comportarse como en su historial. No la operes."],
  biblioteca: ["Solo aprobó el examen", "Está guardada en la biblioteca, sin papel ni demo. Úsala para mirarla en el gráfico, no con dinero real."],
  2: ["En papel", "Todavía no ha confirmado. Úsala para mirarla o en demo, no con dinero real."],
  demo: ["Lista para tu demo", "Opérala en tu cuenta demo con 1 micro. Todavía no con dinero real."],
  3: ["Lista para 1 micro", "Puede ir con 1 micro o en una evaluación barata, sin subir el tamaño."],
  4: ["Confirmada", "Ya mostró en papel lo mismo que en su historial. Se puede subir el tamaño poco a poco."],
};

export function EtapaPine({ etapa }) {
  const [t, d] = ETAPA_PINE[etapa] || ETAPA_PINE[2];
  return <div className={`pine-etapa e-${etapa}`}><ShieldAlert size={15} /><span><b>{t}.</b> {d}</span></div>;
}

export function AvisosPine({ pine }) {
  const r = pine?.regimen;
  return (
    <>
      {(pine.faltantes || []).concat(pine.error ? ["El script dio un error al generarse; se vuelve a intentar en la próxima corrida completa."] : []).map((f) => (
        <div key={f} className="nota warn" style={{ marginTop: 10 }}><AlertTriangle size={16} className="warn" style={{ flex: "none" }} /><span>{f}</span></div>
      ))}
      {r && <div className="nota" style={{ marginTop: 10 }}><span>Sesión del {fecha(r.hasta)}: {r.a_favor ? <b className="up">DIX a favor, puede haber señal</b> : <b>DIX en contra, no opera</b>}. Si ya tienes el script en el gráfico, {r.a_favor ? <>añade <b className="num">{r.hasta}</b> en sus ajustes o cópialo de nuevo.</> : "no hace falta tocarlo."}</span></div>}
      {(pine.avisos || []).length > 0 && <ul className="pine-avisos">{pine.avisos.map((a) => <li key={a}>{a}</li>)}</ul>}
    </>
  );
}

export function PanelPine({ pine, etapa }) {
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
              ? `Indicador y estrategia generados por el minero el ${pine.generado}. Se rehacen solos si la estrategia cambia.`
              : "Todavía no hay un script que dé las mismas señales que el minero, así que no se entrega ninguno."}
          </div>
        </div>
        {pine.codigo && (
          <div className="pine-acciones">
            {hayInd && <BotonPine pine={pine} tipo="estrategia" secundario />}
            <BotonPine pine={pine} tipo={hayInd ? "indicador" : "estrategia"} />
          </div>
        )}
      </div>

      {pine.codigo && <EtapaPine etapa={etapa} />}
      {!pine.codigo && <AvisosPine pine={pine} />}

      {pine.codigo && (
        <>
          <ol className="pine-pasos">
            <li>Abre <b>{pine.simbolo_tv}</b> o <b>{pine.micro_tv}</b> en velas de <b>{pine.tf?.replace("M", "")} min</b> con el horario extendido activado.</li>
            {hayInd ? (
              <>
                <li><b>Para operar:</b> copia el <b>indicador</b>, pégalo en el Editor de Pine y pulsa <b>Añadir al gráfico</b>. Marca la señal, la entrada, el stop, el objetivo y la salida. Para avisos, crea una alerta con <b>Cualquier llamada a alert()</b>.</li>
                <li><b>Para comprobar:</b> copia también la <b>estrategia</b> y en el Probador de estrategias revisa que coincida con las <a href="#ultimas-ops" onClick={irAOps}>últimas operaciones</a> de esta página.</li>
              </>
            ) : (
              <li>Copia el script, pégalo en el Editor de Pine y en el Probador de estrategias revisa que coincida con las <a href="#ultimas-ops" onClick={irAOps}>últimas operaciones</a> de esta página.</li>
            )}
          </ol>

          <div className="pine-datos">
            {cc && (
              <div className="pine-dato">
                <span className="muted">Este mismo código, corrido vela a vela contra el minero</span>
                <b className="num">{num(cc.pct_entradas_ind ?? cc.pct_entradas, 1)} % <small>de entradas iguales</small></b>
                <span className="muted">{cc.distintas === 0 ? "Las señales son idénticas · " : ""}{num(cc.pct_salidas_ind ?? cc.pct_salidas, 1)} % salen en la misma vela · {num(cc.ops_minero)} operaciones desde el {fecha(Number(cc.desde.replaceAll("-", "")))}</span>
              </div>
            )}
            <div className="pine-dato">
              <span className="muted">Revisión de sintaxis</span>
              <b>{sintaxisOk ? "Sin errores" : (pine.sintaxis !== "ok" ? pine.sintaxis : pine.sintaxis_indicador)}</b>
              <span className="muted">{hayInd ? "en los dos scripts, " : ""}con un analizador público de Pine; TradingView no permite compilar desde fuera</span>
            </div>
          </div>

          <AvisosPine pine={pine} />
        </>
      )}
    </Panel>
  );
}
