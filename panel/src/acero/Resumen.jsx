import { useEffect, useMemo, useRef } from "react";
import { useDatos } from "../lib/datos";
import { MESES_CORTOS, duracion, fecha, num, usd } from "../lib/fmt";
import { QUE, donde, useSeguidas } from "../lib/seguidas";
import { Diagrama, hayDiagrama } from "../ui/Diagrama";
import { Evaluacion } from "../ui/Evaluacion";
import { Copiar, PasosTV } from "../ui/Pine";
import { Bloque } from "../ui/piezas";
import Cuentas from "../ficha/Cuentas";
import Pruebas from "../ficha/Pruebas";
import Resultados from "../ficha/Resultados";
import { DeReglas, Operaciones } from "./Dentro";
import { Periodo } from "./Estrategias";
import { Barras, Linea, movil } from "./Lineas";
import { Icono, signo } from "./Sellos";
import { periodo } from "./periodo";

const mas = (v) => usd(v, { signo: true });
const TABS = [["resumen", "Resumen"], ["cuentas", "Evaluaciones y cuentas"], ["resultados", "Resultados"], ["pruebas", "Pruebas"], ["operaciones", "Operaciones"], ["reglas", "Reglas"], ["tv", "TradingView"]];
const VEREDICTO = {
  escalar: "Se comporta como prometía: puedes subir el tamaño poco a poco.", micro: "Puedes operarla con 1 micro. Todavía no subas el tamaño.", demo: "Pruébala en tu cuenta demo con 1 micro. Aún no con dinero real.",
  cerca: "Va cerca: si sigue igual, en unos dos meses o menos podría ir con 1 micro. Todavía no la operes.",
  alerta: "No la operes: va peor de lo que marca su historial.", papel: "Todavía no la operes: el minero la está comprobando en papel.", retirada: "No la operes: dejó de comportarse como en su historial.",
};

/* La ficha de una estrategia que sigue el minero */
export default function Resumen({ base, x: { n }, parte, f, pon }) {
  const [L, M, mal] = useSeguidas(base), [d, mal2] = useDatos(`e/${n}.json`), x = L?.find((e) => e.n === n), tab = TABS.some(([k]) => k === parte) ? parte : "resumen", s = d?.activa, b = d?.guardada, tira = useRef(null);
  useEffect(() => { const c = tira.current, q = c?.querySelector("[aria-current]"); if (q) c.scrollLeft = q.offsetLeft - c.offsetLeft - (c.clientWidth - q.offsetWidth) / 2; }, [tab, !x]);
  if (mal || mal2) return <p className="nada">No se pudo cargar esta estrategia. Recarga la página en un momento.</p>;
  if (!x) return <div className="espera" />;
  const meses = x.curva.map((q, i) => q[0] - (i ? x.curva[i - 1][0] : 0)), gan = x.y.filter((v) => v > 0).length, chico = movil();
  return (
    <>
      <a className="vo" href="#estrategias">← Estrategias</a>
      <div className="cab"><div><h1>{x.t}</h1><p>{donde(x)}</p><p className="vere"><Icono k={QUE[x.g][0]} /><span>{VEREDICTO[x.g]}</span></p></div>{!["alerta", "retirada"].includes(x.g) && <Copiar x={x} pronto clase="bt" />}</div>
      <div className="cs">
        <div className="uno"><span>Gana al año</span><b className={signo(x.an)}>{mas(x.an)}</b><small>desde 2024, con 1 micro</small></div><div><span>Peor caída</span><b>{usd(-x.dd)}</b><small>desde 2017</small></div>
        <div><span>Años que ganó</span><b>{gan} de {x.y.length}</b><small>{meses.filter((v) => v > 0).length} de {meses.length} meses</small></div><div><span>Capital que pide</span><b>{usd(x.cap)}</b><small>por cada micro</small></div>
      </div>
      <nav className="tb" ref={tira} aria-label="Partes de la ficha">{TABS.map(([k, t]) => <a key={k} href={`#estrategias/${n}${k === "resumen" ? "" : `/${k}`}`} aria-current={k === tab ? "page" : undefined}>{t}</a>)}</nav>
      {tab === "resumen" ? <General x={x} M={M} s={s} base={base} f={f} pon={pon} /> : <>
        {tab === "resultados" && <MesAMes x={x} M={M} meses={meses} base={base} />}
        <div className="mod">{!d ? <div className="espera" />
          : tab === "resultados" ? <Resultados s={s} b={b} />
          : tab === "cuentas" ? <>{s?.prop && d.reglas && <Bloque t="¿Habría pasado una evaluación?" d="Un intento por cada mes desde 2024, con las reglas de la firma." className="examen"><Evaluacion s={s} fechas={d.fechas} reglas={d.reglas} alto={chico ? 230 : 380} /></Bloque>}<Cuentas s={s} b={b} /></>
          : tab === "pruebas" ? <Pruebas x={x} s={s} b={b} />
          : tab === "operaciones" ? <Operaciones s={s} />
          : tab === "reglas" ? <DeReglas x={x} s={s} b={b} base={base} />
          : <Bloque t="¿Cómo la pones en TradingView?"><PasosTV x={x} pine={(s || b)?.pine} irOps={() => { location.hash = `estrategias/${n}/operaciones`; }} /></Bloque>}</div>
      </>}
    </>
  );
}

function MesAMes({ x, M, meses, base }) {
  return (
    <section className="pn"><div className="t"><h2>Mes a mes, en dólares</h2></div><div className="tw"><table className="ms"><thead><tr><th>Año</th>{MESES_CORTOS.map((m) => <th key={m}>{m}</th>)}<th>Total</th></tr></thead>
      <tbody>{base.anios.map((a, j) => <tr key={a}><th>{a}</th>{[...MESES_CORTOS.map((_, k) => { const i = M.m.indexOf(a * 100 + k + 1); return i < 0 ? null : meses[i]; }), x.y[j]].map((v, k) => <td key={k} className={v ? signo(v) : "s"}>{v == null ? "—" : v ? `${v > 0 ? "+" : "−"}${num(Math.abs(v))}` : "0"}</td>)}</tr>)}</tbody></table></div></section>
  );
}

/* Dónde estuvo la peor caída: del máximo al mínimo, en meses. Si con cortes de mes no se encuentra, no se marca */
function dondeCayo(c, dd) {
  let cerca = 1e9, r = null, pico = 0;
  c.forEach((z, i) => { if (z[1] > c[pico][1]) pico = i; const d = Math.abs(c[pico][1] - z[2] - dd); if (d < cerca) { cerca = d; r = [pico, i]; } });
  return cerca > dd * 0.12 ? null : r;
}

function General({ x, M, s, base, f, pon }) {
  const P = useMemo(() => periodo(M, f.per), [M, f.per]), chico = movil();
  const g = useMemo(() => {
    let mx = 0; const v = P.corta(x.curva), bajo = x.curva.map((z) => { const antes = mx; mx = Math.max(mx, z[1]); return Math.min(0, z[2] - antes, z[0] - mx); }).slice(P.de), c = P.de ? null : dondeCayo(x.curva, x.dd);
    return { v, bajo, S: [{ v, c: "var(--l0)", w: 3.6, area: 1 }], B: [{ v: bajo, c: "var(--pe)", w: 2, area: 1, inv: 1 }], caida: c && [...c, `Peor caída ${usd(-x.dd)}`] };
  }, [x, P]);
  return (
    <>
      <section className="pn"><div className="t"><div><h2>Cuánto dinero acumuló</h2><p>Simulado con 1 micro, con costos incluidos.</p></div><Periodo per={f.per} pon={(per) => pon({ per })} /></div>
        <Linea etiqueta="Dinero acumulado" n={P.n} h={chico ? 220 : 400} s={g.S} ejeX={P.ejeX} franja={P.franja} caida={g.caida} dice={(i) => `${P.mes(i)}: ${mas(g.v[i])}`} />
        <h3 className="sub-g">Cuánto estaba por debajo de su mejor momento</h3>
        <Linea etiqueta="Caída desde su mejor momento" n={P.n} h={chico ? 96 : 130} arriba={6} justa tope={0} s={g.B} ejeX={P.ejeX} dice={(i) => `${P.mes(i)}: ${usd(g.bajo[i])}`} /></section>
      {(!s || hayDiagrama(s)) && <section className="pn"><div className="t"><h2>Cómo opera</h2></div>{s ? <Diagrama s={s} alto={chico ? 250 : 400} /> : <div className="espera" />}</section>}
      <div className="dos"><section className="pn"><div className="t"><h2>Cuánto ganó cada año</h2></div><Barras v={x.y} t={base.anios} /></section><Pasadas x={x} /></div>
      <Papel x={x} s={s} />
    </>
  );
}

function Pasadas({ x }) {
  const [ex, an, pa, de] = x.se, arriba = x.g === "micro" || x.g === "escalar", ops = `${x.evo} ${x.evo === 1 ? "operación simulada" : "operaciones simuladas"}`;
  const F = [
    ["Examen de resistencia", ex, ex === 1 ? "Pasado" : "No lo pasó"],
    ["Años que nadie usó", an, an === 1 ? "Funcionó de 2014 a 2016" : an === 0.5 ? "En duda: no alcanzan para confirmar" : an === -1 ? "No funcionó de 2014 a 2016" : an === null ? "No hay datos de esos años" : "Falta probarla"],
    ["Papel", pa === 1 ? 1 : x.evo ? 0.5 : 0, pa === 1 ? ops : `${ops}; pide 30 parecidas a su historial`],
    ["Tu demo", de === 1 ? 1 : x.d?.[0] ? 0.5 : 0, de === 1 ? "Cuadra con el minero" : arriba ? "No hizo falta" : x.d ? `Faltan ${Math.max(0, x.d[1] - x.d[0])} sesiones y ${Math.max(0, x.d[3] - x.d[2])} operaciones` : "Sin empezar"],
  ];
  return (
    <section className="pn"><div className="t"><h2>Qué pruebas pasó</h2></div><ul className="fa">{F.map(([t, v, dice], i) => <li key={t}><Icono k={v === 1 ? "ok" : v === -1 ? "no" : "papel"} /><b>{t}</b><span className="s">{v === 1 ? "Listo" : v === -1 ? "No pasó" : v > 0 ? (i === 1 ? "En duda" : "En curso") : i === 3 && arriba ? "Opcional" : "Pendiente"}</span><small>{dice}</small></li>)}</ul></section>
  );
}

function Papel({ x, s }) {
  const g = useMemo(() => {
    if (!x.v) return null;
    const pp = [0, ...x.pp], b = s?.banda, corta = (k) => [0, ...b[k]].slice(0, pp.length), S = [{ v: pp, c: x.pap < 0 ? "var(--pe)" : "var(--ga)", w: 3 }];
    if (b?.p50) S.push({ v: corta("p50"), c: "var(--tx)", w: 2, d: "6 5" });
    if (b?.p1) S.push({ v: corta("p1"), c: "var(--pe)", w: 2, d: "2 4" });
    return { pp, S, ejeX: [[0, fecha(x.a, false)], ...Array.from({ length: Math.floor(x.pp.length / 10) }, (_, i) => [(i + 1) * 10, i ? String((i + 1) * 10) : "Sesión 10"])] };
  }, [x, s]);
  if (!x.v) return <section className="pn"><h2>En papel recién empieza</h2><p className="s">Lleva {x.ses} {x.ses === 1 ? "sesión" : "sesiones"}.{x.px != null && ` A su ritmo se sabrá en ${duracion(x.px)}.`}</p></section>;
  return (
    <section className="pn"><div className="t"><div><h2>En papel lleva {mas(x.pap)} y se esperaba {mas(x.esp)}</h2><p>{x.ses} sesiones simuladas en vivo desde el {fecha(x.a)}.</p></div></div>
      <div className="lin"><span style={{ "--c": x.pap < 0 ? "var(--pe)" : "var(--ga)" }}><i />Lleva</span><span style={{ "--c": "var(--tx)" }}><i />Se esperaba</span><span style={{ "--c": "var(--pe)" }}><i style={{ opacity: 0.6 }} />Límite de alerta</span></div>
      <Linea etiqueta="Papel contra lo esperado" n={g.pp.length} h={movil() ? 180 : 260} arriba={14} s={g.S} ejeX={g.ejeX} dice={(i) => <>Sesión {i}: lleva {mas(g.pp[i])}{g.S[1] && <><br />Se esperaba {mas(g.S[1].v[i])}</>}</>} /></section>
  );
}
