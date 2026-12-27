import { useEffect, useState } from "react";
import { num, fecha, horaLima, velas } from "../lib/fmt";
import { grupoDe } from "../lib/etapas";

function copiar(texto) {
  const respaldo = () => new Promise((ok, mal) => {
    const t = document.createElement("textarea");
    t.value = texto; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    let bien = false;
    try { bien = document.execCommand("copy"); } catch { /* sin permiso */ }
    t.remove();
    if (bien) ok(); else mal(new Error("no se copió"));
  });
  return navigator.clipboard?.writeText ? navigator.clipboard.writeText(texto).catch(respaldo) : respaldo();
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

/* x es una fila de la lista: x.i tiene indicador, x.p tiene estrategia */
export function Copiar({ x, que = "indicador", corto = false, sec = false, pronto = false, clase = "boton" }) {
  const [est, setEst] = useState("");
  const ind = que === "indicador" && !!x.i;
  const hay = que === "indicador" ? x.i || x.p : x.p;
  // se baja antes del clic: el navegador solo deja copiar justo después de pulsar
  useEffect(() => { if (hay && pronto) bajar(x.n, ind).catch(() => {}); }, [hay, pronto, x.n, ind]);
  if (!hay) return null;
  const pon = (e) => { setEst(e); setTimeout(() => setEst(""), e === "mal" ? 4000 : 2000); };
  const nombre = ind ? "Copiar indicador" : "Copiar estrategia";
  return (
    <button type="button" className={`${clase} ${sec ? "sec" : ""} ${est}`} aria-label={`${nombre} de ${x.t}`}
      onPointerEnter={() => bajar(x.n, ind).catch(() => {})}
      onClick={(e) => { e.stopPropagation(); bajar(x.n, ind).then(copiar).then(() => pon("ok"), () => pon("mal")); }}>
      <span key={est}>{est === "ok" ? "Copiado" : est === "mal" ? (corto ? "Repite" : "No se pudo, prueba otra vez") : corto ? "Copiar" : nombre}</span>
    </button>
  );
}

export function PasosTV({ x, pine, irOps }) {
  if (!pine) return null;
  const cc = pine.concordancia, hayInd = !!pine.codigo_indicador, r = pine.regimen;
  const faltan = (pine.faltantes || []).concat(pine.error ? ["El script dio un error al generarse; se vuelve a intentar en la próxima corrida completa."] : []);
  const sintaxisOk = pine.sintaxis === "ok" && (!hayInd || pine.sintaxis_indicador === "ok");
  return (
    <div className="tv">
      {!pine.codigo && <p>Todavía no hay un script que dé las mismas señales que el minero, así que no se entrega ninguno.</p>}
      {faltan.map((f) => <p key={f} className="aviso">{f}</p>)}
      {r && <p className="aviso">Sesión del {fecha(r.hasta)}: {r.a_favor ? "DIX a favor, puede haber señal" : "DIX en contra, no opera"}. {r.a_favor ? `Si ya tienes el script en el gráfico, añade ${r.hasta} en sus ajustes o cópialo de nuevo.` : "Si ya tienes el script en el gráfico, no hace falta tocarlo."}</p>}
      {pine.codigo && (
        <>
          <ol>
            <li>Abre <b>{pine.simbolo_tv}</b> o <b>{pine.micro_tv}</b> en velas de <b>{velas(pine.tf)}</b> con el horario extendido activado.</li>
            {hayInd && <li>Copia el <b>indicador</b>, pégalo en el Editor de Pine y pulsa <b>Añadir al gráfico</b>. Marca la señal, la entrada, el stop, el objetivo y la salida.</li>}
            {hayInd && <li>Para que te avise, crea una alerta con <b>Cualquier llamada a alert()</b>.</li>}
            <li>Para comprobarla, copia la <b>estrategia</b> en el Probador de estrategias y mira que coincida con {irOps ? <button className="enlace" onClick={irOps}>las últimas operaciones</button> : "su historial"}.</li>
          </ol>
          {(x.i || x.p) && hayInd && <Copiar x={x} que="estrategia" sec />}
          {(pine.avisos || []).length > 0 && <ul className="avisos">{pine.avisos.map((a) => <li key={a}>{a}</li>)}</ul>}
          <p className="sub">
            {cc && <>Comparado vela a vela con el minero desde el {fecha(Number(cc.desde.replaceAll("-", "")))}: {num(cc.pct_entradas_ind ?? cc.pct_entradas, 1)} % de las entradas iguales y {num(cc.pct_salidas_ind ?? cc.pct_salidas, 1)} % salen en la misma vela, en {num(cc.ops_minero)} operaciones. </>}
            {pine.sintaxis && <>Revisión del código: {sintaxisOk ? "sin errores" : pine.sintaxis !== "ok" ? pine.sintaxis : pine.sintaxis_indicador}, con un analizador público, porque TradingView no deja comprobarlo desde fuera. </>}
            {pine.generado && <>Generado el {horaLima(pine.generado)}; se rehace solo si la estrategia cambia.</>}
          </p>
        </>
      )}
    </div>
  );
}

// Tener script no es permiso para operar: junto al botón va siempre en qué etapa está
const PERMISO = {
  escalar: "Se puede subir el tamaño poco a poco.",
  micro: "Puede ir con 1 micro o en una evaluación barata, sin subir el tamaño.",
  demo: "Opérala en tu cuenta demo con 1 micro. Todavía no con dinero real.",
  alerta: "Va peor de lo esperado. No la operes.",
  papel: "Todavía no ha confirmado. Para mirarla o en demo, no con dinero real.",
  retirada: "Dejó de comportarse como en su historial. No la operes.",
  guardada: "Solo aprobó el examen. Para mirarla en el gráfico, no con dinero real.",
};
export const Estado = ({ g }) => <span className={`estado g-${g}`}>{grupoDe(g).sello}</span>;
export const Permiso = ({ g }) => <p className="permiso">{PERMISO[g]}</p>;
