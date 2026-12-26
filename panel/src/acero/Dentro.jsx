import { useMemo, useState } from "react";
import { MERCADO } from "../lib/etapas";
import { fecha, fechaHora, horaLima, num, partesNombre, usd } from "../lib/fmt";
import Cuentas from "../ficha/Cuentas";
import Pruebas from "../ficha/Pruebas";
import Resultados from "../ficha/Resultados";
import { Bloque, Mas, Pares, Partes, Tabla } from "../ui/piezas";
import { Lista, Reglas } from "./piezas";

export const PARTES = [["reglas", "Reglas", "¿Qué reglas sigue?"], ["resultados", "Resultados", "¿Cuándo gana y cuándo pierde?"], ["cuentas", "Cuentas", "¿En qué cuenta le va mejor?"], ["pruebas", "Pruebas", "¿Se puede confiar en ella?"], ["operaciones", "Operaciones", "¿Qué operaciones hizo?"]];

/* Las páginas de detalle de una estrategia */
export default function Dentro({ base, x, d, parte }) {
  const s = d?.activa, b = d?.guardada, lista = PARTES.filter(([k]) => x.g !== "guardada" || k !== "operaciones"), [k, , t] = lista.find(([q]) => q === parte) || lista[0];
  return (
    <main className="dentro">
      <header><a className="volver" href={`#estrategias/${x.n}`}>← {partesNombre(x.n).titulo}</a><h1>{t}</h1></header>
      <Partes lista={lista} k={k} a={(q) => `#estrategias/${x.n}/${q}`} etiqueta="Más de esta estrategia" />
      {!d ? <div className="espera" /> : k === "reglas" ? <DeReglas x={x} s={s} b={b} base={base} /> : k === "resultados" ? <Resultados s={s} b={b} /> : k === "cuentas" ? <Cuentas s={s} b={b} /> : k === "pruebas" ? <Pruebas x={x} s={s} b={b} /> : s && <Operaciones s={s} />}
    </main>
  );
}

function DeReglas({ x, s, b, base }) {
  const v = s || b, h = Object.entries(b?.usos?.hermanos || {}), origen = v.origen || "", familia = b?.familia ? base.lista.filter((e) => e.f === b.familia && e.n !== x.n) : [];
  return (
    <>
      <div className="todo-ancho">{s?.descripcion && <p className="resumen">{s.descripcion}</p>}<Reglas r={v.reglas} />
        {(v.estadisticos || []).length > 0 && <p className="sub">Usa medidas estadísticas: {v.estadisticos.join(", ")}.</p>}</div>
      {h.length > 0 && <Bloque t="¿Funciona en mercados parecidos?" d="Sin tocarle nada. Aguanta si gana de 2017 a 2023 y no pierde de 2024 en adelante.">
        <Tabla clave={(f) => f.k} filas={h.map(([k, z]) => ({ k, ...z }))} cols={[["k", "Mercado", (f) => MERCADO[f.k] || f.k], ["a", "¿Aguanta?", (f) => (f.aguanta ? "Sí" : <b className="pierde-t">No</b>)], ["pf", "Gana por cada $1, 2017 a 2023", (f) => num(f.pf, 2)], ["pf_ciego", "Desde 2024", (f) => num(f.pf_ciego, 2)], ["neto_ciego", "Ganado desde 2024", (f) => usd(f.neto_ciego, { signo: true })]]} />
      </Bloque>}
      <Bloque t="¿De dónde salió?">
        <Pares filas={[
          ["Origen", origen === "manual" ? "Alta manual" : /^búsqueda/.test(origen) ? "La encontró una búsqueda" : origen.replace(/^./, (c) => c.toUpperCase())],
          s && ["En papel desde", fecha(s.alta)], b && ["Guardada", horaLima(b.fecha)],
          b?.ops_semana != null && ["Operaciones por semana", num(b.ops_semana, 1)], x.n.startsWith("gen_") && ["Identificador", x.n.slice(4)],
        ]} />
      </Bloque>
      {familia.length > 0 && <section className="todas"><section><div><h2>Se mueven casi igual <span>{familia.length}</span></h2><p>Son de su misma familia: con una basta.</p></div><Lista xs={familia} /></section></section>}
    </>
  );
}

function Operaciones({ s }) {
  const ops = useMemo(() => [...s.operaciones].reverse(), [s]), [ver, setVer] = useState(12);
  return (
    <Bloque t={`Las últimas ${ops.length}`} d={`Hora de Nueva York. ${s.pine?.codigo ? "Para comprobar el script en TradingView tienen que coincidir el día, la hora y la dirección; el precio puede variar unos ticks." : ""}`}>
      <Tabla clave={(o, i) => o.e + i} filas={ops.slice(0, ver)} cols={[
        ["e", "Entrada", (o) => <>{fechaHora(o.e).replace(" · ", ", ")}{o.papel && <small>en papel</small>}</>], ["pnl", "Resultado", (o) => <b className={o.pnl < 0 ? "pierde-t" : "sube-t"}>{usd(o.pnl, { signo: true })}</b>],
        ["dir", "Lado", (o) => (o.dir > 0 ? "Compra" : "Venta")], ["pe", "Entra en", (o) => num(o.pe, 2)], ["ps", "Sale en", (o) => num(o.ps, 2)], ["s", "Sale a las", (o) => fechaHora(o.s).split(" · ")[1]], ["razon", "Motivo", (o) => o.razon],
      ]} />
      <Mas total={ops.length} visibles={ver} paso={20} ver={setVer} />
    </Bloque>
  );
}
