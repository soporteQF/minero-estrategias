import { useLayoutEffect, useMemo } from "react";
import { useDatos } from "../lib/datos";
import { acento } from "../lib/motor";
import { duracion, fecha, fechaHora, horaLima, mercado, num, partesNombre, usd, textoDiag, velas } from "../lib/fmt";
import { MERCADO } from "../lib/etapas";
import { PorAnio } from "../ui/Anios";
import { SellosExplicados } from "../ui/Sellos";
import { Copiar, Estado, PasosTV, Permiso } from "../ui/Pine";
import { Abanico } from "../ui/Graficos";
import { CurvaViva } from "../ui/Linea";
import { Diagrama, hayDiagrama } from "../ui/Diagrama";
import { Evaluacion } from "../ui/Evaluacion";
import { Bloque, Cifra, Palabra, Pares, Partes, PorTandas, Tabla } from "../ui/piezas";
import Resultados from "../ficha/Resultados";
import Cuentas from "../ficha/Cuentas";
import Pruebas from "../ficha/Pruebas";

const PARTES = [["decidir", "Decidir"], ["reglas", "Reglas"], ["resultados", "Resultados"], ["cuentas", "Cuentas"], ["pruebas", "Pruebas"], ["operaciones", "Operaciones"]];

export default function Ficha({ base, nombre, parte = "decidir", ir }) {
  const x = base.lista.find((e) => e.n === nombre);
  const [d, mal] = useDatos(x ? `e/${nombre}.json` : null);
  useLayoutEffect(() => { acento(x?.g || "estrategias"); }, [x]);
  if (!x || mal) return <><p className="fallo">{x ? "No se pudo cargar esta estrategia." : "Esa estrategia ya no está en el minero."}</p><button className="boton sec" onClick={() => ir("estrategias")}>Ver todas</button></>;
  const p = partesNombre(nombre), s = d?.activa, b = d?.guardada;
  const partes = PARTES.filter(([k]) => x.g !== "guardada" || k !== "operaciones");
  const k = partes.some(([q]) => q === parte) ? parte : "decidir";
  const aParte = (q) => ir(`estrategias/${nombre}${q === "decidir" ? "" : `/${q}`}`);
  return (
    <>
      <button className="volver" onClick={() => ir("estrategias")}>← Todas</button>
      <div className="titular">
        <div><h1>{p.titulo}</h1><p>{p.detalle ? `${p.detalle} · ` : ""}{mercado(x)}</p></div>
        <Estado g={x.g} />
      </div>
      <Partes lista={partes} k={k} ir={aParte} etiqueta="Partes de la ficha" />
      <div key={k} className="parte">
        {k === "decidir" && <Decidir x={x} d={d} base={base} aParte={aParte} />}
        {k !== "decidir" && !d && <div className="espera" />}
        {d && k === "reglas" && <Reglas x={x} s={s} b={b} base={base} ir={ir} />}
        {d && k === "resultados" && <Resultados x={x} s={s} b={b} fechas={d.fechas} periodos={d.periodos} />}
        {d && k === "cuentas" && <Cuentas s={s} b={b} />}
        {d && k === "pruebas" && <Pruebas x={x} s={s} b={b} />}
        {d && k === "operaciones" && s && <Operaciones s={s} />}
      </div>
    </>
  );
}

function pendientes(s) {
  const ev = s.evidencia, etapa = ev?.etapa || 2;
  if (!ev || s.estado === "retirada" || etapa >= 4) return null;
  if (etapa <= 2 && ev.ruta === "corta") {
    const d = ev.demo || {}, hay = d.estado !== "por_empezar" && d.ops > 0;
    return { t: "Para llegar a 1 micro", ses: ev.sesiones_para_etapa3, L: [
      [true, "Pasó los años guardados, con confianza alta"],
      [d.sesiones >= d.min_sesiones, `${d.sesiones || 0} de ${d.min_sesiones} sesiones en tu cuenta demo`],
      [d.ops >= d.min_ops, `${d.ops || 0} de ${d.min_ops} operaciones tuyas que coinciden con las del minero`],
      [hay && d.tomadas_pct >= 80, hay ? `Tomaste el ${num(d.tomadas_pct, 0)} % de sus operaciones, y pide 80 %` : "Tomar al menos el 80 % de sus operaciones"],
      [hay && d.sobrecosto <= d.sobrecosto_max, hay ? `Entrar y salir te costó ${usd(d.sobrecosto)} más por operación, y el máximo es ${usd(d.sobrecosto_max)}` : "Que entrar y salir a precios reales no se coma más de la mitad de la ganancia esperada"],
    ] };
  }
  const meta = etapa <= 2 ? ev.min_ops || 30 : 90, l = ev.liston_etapa3 || 0.95;
  const L = [[(ev.ops || 0) >= meta, `${ev.ops || 0} de ${meta} operaciones en papel`]];
  if (etapa <= 2) {
    L.push([ev.p_positiva >= l, `Seguridad de que tiene ventaja: ${num(100 * (ev.p_positiva || 0), 0)} %, y pide ${num(100 * l, 0)} %`]);
    L.push([ev.sesiones > 0 && ev.p_papel >= 0.9, ev.sesiones > 0 ? `Que el papel solo vaya ganando: ${num(100 * (ev.p_papel || 0), 0)} %, y pide 90 %` : "Que el papel solo vaya ganando: todavía sin operaciones"]);
  } else L.push([ev.rinde_pct >= 50, `Rendir al menos la mitad de lo esperado${ev.rinde_pct != null ? `: ahora rinde ${num(ev.rinde_pct, 0)} %` : ""}`]);
  return { t: etapa <= 2 ? "Para llegar a 1 micro" : "Para subir el tamaño", ses: etapa <= 2 ? ev.sesiones_para_etapa3 : ev.sesiones_para_etapa4, L };
}

// el título de cada gráfico dice la conclusión, no el nombre del gráfico
function diceCurva(x, s) {
  const y = x.y || [], g = y.filter((v) => v > 0).length;
  return `${g === y.length ? `Ganó los ${y.length} años` : `Ganó ${g} de ${y.length} años`}. Su peor caída fue de ${usd(Math.abs(s.stats.dd))}.`;
}
function dicePapel(x, s) {
  const k = s.papel.length, b = s.banda, ac = s.papel.reduce((t, p) => t + p.pnl, 0);
  if (!s.evidencia?.ops) return "Todavía no opera en papel.";
  if (x.g === "alerta" || !b) return x.g === "alerta" ? "En papel va peor de lo normal." : "Cómo le va en papel";
  const i = Math.min(k, b.p50.length) - 1, techo = 2 * b.p50[i] - b.p5[i];
  return ac > techo ? "En papel va mejor de lo normal." : ac < b.p5[i] ? "En papel va por debajo de lo normal." : `En papel va dentro de lo normal${ac > b.p50[i] ? ", por encima de lo esperado" : ""}.`;
}

function Decidir({ x, d, base, aParte }) {
  const s = d?.activa, b = d?.guardada, v = s || b, f = s && pendientes(s), C = b?.resumen?.CIEGO, ev = s?.evidencia, pine = v?.pine;
  const st = s ? s.stats : C;
  return (
    <>
      <div className="arriba">
        <Permiso g={x.g} />
        <div className="hacer"><Copiar x={x} pronto /><button className="boton sec" onClick={() => document.getElementById("tv")?.scrollIntoView({ behavior: "smooth" })}>Cómo ponerlo</button></div>
      </div>
      {!d && <div className="espera" />}
      {s && (
        <section className="panel ancho-t">
          <CurvaViva fechas={d.fechas} equity={s.equity} periodos={d.periodos} papel={s.papel} alta={s.alta} alto={ALTO} cabeza={<h2>{diceCurva(x, s)}</h2>} />
        </section>
      )}
      {st && (
        <div className="cifras tira">
          <Cifra v={num(st.pf, 2)} t={<Palabra k="gana1">ganó por cada $1 que perdió</Palabra>} />
          <Cifra v={num(st.sharpe, 2)} t={<Palabra k="riesgo">ganancia por riesgo</Palabra>} />
          <Cifra v={num(s ? s.ops_total : C.ops)} t={s ? "operaciones simuladas desde 2016" : "operaciones simuladas desde 2024"} />
          {ev ? <Cifra v={ev.sesiones && ev.ops ? `${num(100 * ev.p_consistencia, 0)} %` : "—"} t={<Palabra k="parecida">se parece a su historial</Palabra>} /> : <Cifra v={usd(C.dd)} t={<Palabra k="caida">su peor caída</Palabra>} />}
        </div>
      )}
      <PorTandas>
      <div className="duo">
        {s && hayDiagrama(s) && <section className="panel"><h2>Así opera</h2><Diagrama s={s} irReglas={() => aParte("reglas")} /></section>}
        {s?.banda && (
          <section className="panel">
            <h2>{dicePapel(x, s)}</h2>
            <p className="sub">{s.diagnostico_num ? textoDiag(s) : "Todavía no tiene sesiones en papel."}</p>
            <Abanico banda={s.banda} papel={s.papel} alto={300} />
            {f && <Faltan f={f} />}
          </section>
        )}
      </div>
      {s?.prop && d.reglas && <section className="panel ancho-t"><h2>Si empezabas una evaluación cada mes desde 2024</h2><Evaluacion s={s} fechas={d.fechas} reglas={d.reglas} /></section>}
      <div className="duo">
        <section className="panel"><h2>Sus sellos</h2><SellosExplicados se={x.se} /><p className="sub">Para 1 micro hacen falta el examen y uno de estos dos caminos: 30 operaciones en papel, o los años guardados y tu demo.</p></section>
        <section className="panel"><PorAnio x={x} anios={base.anios} /><button className="enlace" onClick={() => aParte("resultados")}>Ver los resultados por dentro</button></section>
      </div>
      <Bloque t="Ponerla en TradingView"><span id="tv" className="ancla" />{pine ? <PasosTV x={x} pine={pine} irOps={s && (() => aParte("operaciones"))} /> : <div className="espera corta" />}</Bloque>
      </PorTandas>
    </>
  );
}
const ALTO = typeof innerWidth === "number" && innerWidth < 900 ? 290 : 420;
const Faltan = ({ f }) => (
  <div className="faltan"><h3>{f.t}{f.ses ? <small>{duracion(f.ses)} a su ritmo</small> : null}</h3>
    <ul>{f.L.map(([ok, t]) => <li key={t} className={ok ? "ok" : ""}>{t}</li>)}</ul></div>
);

function Reglas({ x, s, b, base, ir }) {
  const v = s || b, r = v.reglas, h = Object.entries(b?.usos?.hermanos || {}), origen = v.origen || "";
  const familia = b?.familia ? base.lista.filter((e) => e.f === b.familia && e.n !== x.n) : [];
  return (
    <>
      {s?.descripcion && <p className="entrada">{s.descripcion}</p>}
      <div className="reglas">
        <section><h2>Cuándo</h2><ul><li>{r.mercado}</li><li>{r.horario}</li></ul></section>
        <section><h2>Entra si se cumple todo</h2><ul>{r.entrada.map((t) => <li key={t}>{t}</li>)}</ul></section>
        <section><h2>Sale así</h2><ul>{r.salida.map((t) => <li key={t}>{t}</li>)}</ul></section>
      </div>
      {(v.estadisticos || []).length > 0 && <p className="sub">Usa medidas estadísticas: {v.estadisticos.join(", ")}.</p>}
      {h.length > 0 && (
        <Bloque t="La misma, en mercados parecidos" d="Sin tocarle nada. Aguanta si gana en 2017 a 2023 y no pierde de 2024 en adelante.">
          <Tabla clave={(f) => f.k} filas={h.map(([k, z]) => ({ k, ...z }))} cols={[["k", "Mercado", (f) => MERCADO[f.k] || f.k], ["pf", "Por cada $1, 2017 a 2023", (f) => num(f.pf, 2)], ["pf_ciego", "Por cada $1, desde 2024", (f) => num(f.pf_ciego, 2)], ["neto_ciego", "Ganado desde 2024", (f) => usd(f.neto_ciego, { signo: true })], ["a", "¿Aguanta?", (f) => (f.aguanta ? "Sí" : "No")]]} />
        </Bloque>
      )}
      <Bloque t="De dónde salió">
        <Pares filas={[
          ["Origen", origen === "manual" ? "Alta manual" : origen.replace(/^./, (c) => c.toUpperCase())],
          s && ["En papel desde", fecha(s.alta)],
          b && ["Guardada", horaLima(b.fecha)],
          b?.familia && ["Familia", familia.length ? `${b.familia}, con ${familia.length} que se mueven casi igual` : `${b.familia}, no hay otra igual`],
          b?.ops_semana != null && ["Operaciones por semana", num(b.ops_semana, 1)],
          x.n.startsWith("gen_") && ["Identificador", x.n.slice(4)],
        ]} />
        {familia.length > 0 && <details><summary>Ver su familia</summary><ul className="lista">{familia.map((e) => <li key={e.n}><button className="enlace" onClick={() => ir(`estrategias/${e.n}`)}>{e.t}</button> <small>{e.s}, {velas(e.tf)}</small></li>)}</ul></details>}
      </Bloque>
    </>
  );
}

function Operaciones({ s }) {
  const ops = useMemo(() => [...s.operaciones].reverse(), [s]);
  return (
    <Bloque t="Últimas operaciones" d={`Hora de Nueva York. ${s.pine?.codigo ? "Para comprobar el script en TradingView tienen que coincidir el día, la hora y la dirección; el precio puede variar unos ticks." : ""}`}>
      <Tabla clave={(o, i) => o.e + i} filas={ops} cols={[
        ["e", "Entrada", (o) => <>{fechaHora(o.e)}{o.papel && <small>en papel</small>}</>],
        ["pnl", "Resultado", (o) => <b className={o.pnl < 0 ? "pierde-t" : ""}>{usd(o.pnl, { signo: true })}</b>],
        ["dir", "Lado", (o) => (o.dir > 0 ? "Compra" : "Venta")],
        ["pe", "Precio de entrada", (o) => num(o.pe, 2)], ["ps", "Precio de salida", (o) => num(o.ps, 2)],
        ["s", "Sale a las", (o) => fechaHora(o.s).split(" · ")[1]], ["razon", "Motivo", (o) => o.razon],
      ]} />
    </Bloque>
  );
}
