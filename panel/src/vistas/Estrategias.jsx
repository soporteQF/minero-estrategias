import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { useDatos } from "../lib/datos";
import { duracion, manejo, mercado, num, partesNombre, programa, usd } from "../lib/fmt";
import { GRUPOS, MERCADO } from "../lib/etapas";
import { Testigo, topeDe } from "../ui/Testigo";
import { Sellos } from "../ui/Sellos";
import { Elegir, Mas } from "../ui/piezas";

// buscar "maximo" encuentra "Máximo"
const sinTildes = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");

const MODOS = [["etapa", "Por etapa"], ["real", "Capital propio"], ["evaluacion", "Evaluación"], ["fondeada", "Cuenta fondeada"]];
const EXPLICA = {
  real: "Lo que rinde al año sobre el capital que pide cada micro, para que la caída de un año malo no pase del 20 % de la cuenta. Con datos de 2024 en adelante, que nunca se usaron para elegir.",
  evaluacion: "Cuántas evaluaciones de 50K pasaría de cada 100, de 2024 en adelante. Si suele tardar más de 20 sesiones, baja en el orden.",
  fondeada: "Lo que cobraría en promedio por cada cuenta fondeada, de 2024 en adelante, sin quemar más de la mitad de las cuentas en los años anteriores.",
};
// se conserva al ir a una ficha y volver
let memoria = { modo: "etapa", mk: "todos", regla: "mejor", rep: true, q: "", ver: {} };

export default function Estrategias({ base, ir }) {
  const [e, setE] = useState(memoria);
  const pon = (x) => setE((a) => ({ ...a, ...x }));
  useEffect(() => { memoria = e; }, [e]);
  const [U, mal] = useDatos(e.modo === "etapa" ? null : "usos.json");
  const q = useDeferredValue(sinTildes(e.q.trim()));
  const max = useMemo(() => topeDe(base.lista), [base]);
  const mercados = useMemo(() => [...new Set(base.lista.map((x) => x.s))], [base]);
  const xs = useMemo(() => base.lista.filter((x) => (e.mk === "todos" || x.s === e.mk) && (!q || sinTildes(`${x.t} ${x.n} ${x.s} ${x.f || ""}`).includes(q))), [base, e.mk, q]);
  const abrir = (n) => ir(`estrategias/${n}`);
  return (
    <>
      <h1>Estrategias</h1>
      <div className="mandos">
        <Elegir etiqueta="Ordenar para" ancho valor={e.modo} onChange={(modo) => pon({ modo })} opciones={MODOS} />
        <div className="filtros">
          <input type="search" placeholder="Buscar por nombre" aria-label="Buscar por nombre" value={e.q} onChange={(ev) => pon({ q: ev.target.value })} />
          <select aria-label="Mercado" value={e.mk} onChange={(ev) => pon({ mk: ev.target.value })}>
            <option value="todos">Todos los mercados</option>
            {mercados.map((m) => <option key={m} value={m}>{MERCADO[m] || m} ({base.lista.filter((x) => x.s === m).length})</option>)}
          </select>
          {U && (e.modo === "evaluacion" || e.modo === "fondeada") && (
            <select aria-label="Firma" value={e.regla} onChange={(ev) => pon({ regla: ev.target.value })}>
              <option value="mejor">La mejor firma para cada una</option>
              {U.firmas.map((f) => <option key={f.regla} value={f.regla}>{f.firma} {programa(f)}{f.mercado === "cfd" ? " (CFD)" : ""}</option>)}
            </select>
          )}
        </div>
      </div>
      {e.modo === "etapa" ? <PorEtapa xs={xs} max={max} e={e} pon={pon} abrir={abrir} />
        : mal ? <p className="fallo">No se pudieron cargar los puntajes. Recarga la página.</p>
        : U ? <PorUso xs={xs} U={U} e={e} pon={pon} abrir={abrir} max={max} /> : <div className="espera" />}
    </>
  );
}

const Nombre = ({ x, i }) => {
  const p = partesNombre(x.n);
  return <span className="nom"><b>{i !== undefined && <i className="puesto">{i + 1}</i>}{p.titulo}</b><small>{p.detalle ? `${p.detalle} · ` : ""}{mercado(x)}</small></span>;
};

function PorEtapa({ xs, max, e, pon, abrir }) {
  const grupos = GRUPOS.map((g) => ({ ...g, xs: xs.filter((x) => x.g === g.k).sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9) || (b.pap || 0) - (a.pap || 0)) })).filter((g) => g.xs.length);
  if (!grupos.length) return <p className="nada">No hay ninguna con esos filtros. Cuando el minero apruebe una de ese mercado, aparece aquí.</p>;
  return grupos.map((g) => {
    const guardada = g.k === "guardada", ver = e.ver[g.k] || (guardada ? 8 : 50);
    return (
      <section key={g.k} className={`bloque grupo-l ${g.k}`}>
        <h2>{g.t} <i>{g.xs.length}</i></h2>
        <p className="sub">{g.d}</p>
        <div className={`filas ${guardada ? "corta" : "larga"} ${g.k === "demo" ? "ritmo" : ""}`}>
          <div className="titulos" aria-hidden="true"><span>Estrategia</span><span>Sellos</span>{guardada ? <span>Al año desde 2024</span> : <><span>En papel</span><span>Se parece a su historial</span><span>Paso siguiente</span></>}</div>
          {g.xs.slice(0, ver).map((x) => (
            <button key={x.n} className="fila abre" onClick={() => abrir(x.n)}>
              <Testigo x={x} max={max} w={32} h={4} hueco={0.6} />
              <Nombre x={x} />
              <Sellos se={x.se} tam={24} />
              {guardada ? <span className="dato"><b>{usd(x.y3?.[2], { signo: true })}</b><small>al año desde 2024</small></span> : (
                <>
                  <span className="dato"><b>{x.ses ? usd(x.pap, { signo: true }) : "Sin operar"}</b><small>{num(x.ops)} {x.ops === 1 ? "operación" : "operaciones"}</small></span>
                  <span className="dato solo-ancho"><b>{x.pc === null ? "Aún no se sabe" : `${num(100 * x.pc, 0)} %`}</b><small>{x.mu !== null ? `${usd(x.mu, { signo: true, decimales: 1 })} por sesión, esperado ${usd(x.me, { signo: true, decimales: 1 })}` : `espera ${usd(x.me, { signo: true, decimales: 1 })} por sesión`}</small></span>
                  <span className="dato solo-ancho"><b>{x.g === "retirada" || x.g === "escalar" ? "Ninguno" : x.px ? duracion(x.px) : "al cumplirse"}</b><small>{x.d ? `${x.d[0]} de ${x.d[1]} sesiones, ${x.d[2]} de ${x.d[3]} op. en demo` : x.g === "retirada" || x.g === "escalar" ? "" : `${x.evo} de ${x.e >= 3 ? 90 : 30} operaciones`}</small></span>
                </>
              )}
            </button>
          ))}
        </div>
        <Mas total={g.xs.length} visibles={ver} paso={20} ver={(n) => pon({ ver: { ...e.ver, [g.k]: n } })} />
      </section>
    );
  });
}

// +10 % por cada mercado hermano donde también aguanta y hasta +10 % a las que operan más seguido
const orden = (x, u, p) => p * (1 + 0.1 * x.h.filter((h) => h[1]).length) * (1 + (0.1 * Math.min(u.o || 0, 5)) / 5);

function PorUso({ xs, U, e, pon, abrir, max }) {
  const filas = useMemo(() => {
    const k = e.modo === "evaluacion" ? 1 : 2, ir = U.firmas.findIndex((f) => f.regla === e.regla);
    const o = [];
    xs.forEach((x) => {
      const u = U.usos[x.n];
      if (!u) return;
      if (e.modo === "real") { if (u.r?.puntaje != null) o.push({ x, u, p: u.r.puntaje }); return; }
      let f = null;
      u.f.forEach((y) => { if (y[k] && (e.regla === "mejor" ? (y[k][0] ?? -1) > (f?.[k][0] ?? -1) : y[0] === ir)) f = y; });
      if (f && f[k][0] != null) o.push({ x, u, p: f[k][0], f: U.firmas[f[0]], d: f[k] });
    });
    o.forEach((r) => { r.o = orden(r.x, r.u, r.p); });
    o.sort((a, b) => b.o - a.o);
    const ya = new Set();
    return e.rep ? o.filter((r) => !ya.has(r.x.f) && ya.add(r.x.f)) : o;
  }, [xs, U, e.modo, e.regla, e.rep]);
  const ver = e.ver[e.modo] || 12, real = e.modo === "real", ev = e.modo === "evaluacion";
  return (
    <section className="bloque">
      <p className="sub">{EXPLICA[e.modo]}</p>
      <label className="casilla"><input type="checkbox" checked={e.rep} onChange={(z) => pon({ rep: z.target.checked })} />Solo la mejor de cada familia <small>Una familia son las que se mueven casi igual</small></label>
      <div className="filas uso">
        <div className="titulos" aria-hidden="true"><span>{filas.length} estrategias</span><span>Sellos</span>{real ? <><span>Al año</span><span>Por micro</span></> : <><span>{ev ? "Pasa" : "Cobra"}</span><span>Dónde y cómo</span></>}</div>
        {filas.slice(0, ver).map((r, i) => (
          <button key={r.x.n} className="fila abre" onClick={() => abrir(`${r.x.n}/cuentas`)}>
            <Testigo x={r.x} max={max} w={32} h={4} hueco={0.6} />
            <Nombre x={r.x} i={i} />
            <Sellos se={r.x.se} tam={24} />
            <span className="dato">{real ? <><b>{num(r.p, 1)} %</b><small>al año</small></> : ev ? <><b>{num(r.d[1], 0)} de 100</b><small>en {num(r.d[2], 0)} sesiones</small></> : <><b>{usd(r.d[1])}</b><small>por cuenta</small></>}</span>
            <span className="detalle">{real ? <>Pide {usd(r.u.r.capital_por_micro)}, gana {usd(r.u.r.anual_por_micro_ciego)} al año, peor caída {usd(r.u.r.dd_ciego_por_micro)}</>
              : <><b>{r.f.firma} {programa(r.f)}{r.f.mercado === "cfd" ? " (CFD)" : ""}</b> con {manejo(r.d[4])}. {ev ? `Se queman ${num(r.d[3], 0)} de 100.` : `Retiran ${num(r.d[2], 0)} de 100 y se queman ${num(r.d[3], 0)}.`}</>}{r.x.h.some((h) => h[1]) && <> También aguanta en {r.x.h.filter((h) => h[1]).map((h) => MERCADO[h[0]] || h[0]).join(" y ")}.</>}</span>
          </button>
        ))}
      </div>
      {!filas.length && <p className="nada">Ninguna tiene puntaje con esos filtros.</p>}
      <Mas total={filas.length} visibles={ver} paso={20} ver={(n) => pon({ ver: { ...e.ver, [e.modo]: n } })} />
      <p className="sub pie-l">El orden premia a las que también aguantan en mercados parecidos y a las que operan más seguido, porque se confirman antes.</p>
    </section>
  );
}
