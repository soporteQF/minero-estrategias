import { useMemo } from "react";
import { aLaVista } from "../lib/etapas";
import { duracion, fecha, partesNombre, textoDiag, usd } from "../lib/fmt";
import { ORDEN, QUE, donde, titulo, useSeguidas } from "../lib/seguidas";
import { Copiar } from "../ui/Pine";
import { Linea, Mini, movil } from "./Lineas";
import { Icono, signo } from "./Sellos";

const mas = (v) => usd(v, { signo: true });
const papel = (x) => (x.v ? `En papel lleva ${mas(x.pap)} y se esperaba ${mas(x.esp)}.` : "");
const CUANTAS = 5;

export default function Hoy({ base, verGrupo }) {
  const [T, M, mal] = useSeguidas(base), seguidas = base.lista.filter((x) => x.g !== "guardada"), L = T && T.filter(aLaVista), n = seguidas.filter(aLaVista).length, archivo = seguidas.length - n;
  const cabeza = <Cabeza n={n} archivo={archivo} ver={() => verGrupo("archivo")} />;
  if (!L) return <>{cabeza}{mal ? <p className="nada">No se pudieron cargar las estrategias. Recarga la página.</p> : <div className="espera" />}</>;
  const por = (g) => L.filter((x) => x.g === g), van = [...por("escalar"), ...por("micro")], demo = por("demo").sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)), cerca = por("cerca").sort((a, b) => (a.px ?? 1e9) - (b.px ?? 1e9)), mal_ = por("alerta");
  const juzga = L.filter((x) => x.v && x.g !== "retirada").sort((a, b) => ORDEN.indexOf(a.g) - ORDEN.indexOf(b.g) || b.pap - a.pap), P = juzga.slice(0, CUANTAS), nuevas = L.filter((x) => !x.v && x.g !== "retirada").length;
  const misma = P.length && P.every((x) => x.a === P[0].a), cajas = Math.max(1, van.length) + (demo.length ? 1 : 0) + (cerca.length ? 1 : 0) + mal_.length;
  return (
    <>
      {cabeza}
      <div className={cajas === 3 ? "sm" : "sm var"}>
        {!van.length && <section><h2><Icono k="papel" />Todavía no operes</h2><b>Ninguna está lista para dinero real</b><p>El minero las sigue comprobando.{demo.length > 0 && " Mientras, puedes avanzar con tu demo."}</p></section>}
        {van.map((x) => (
          <section key={x.n} className="ok"><h2><Icono k="ok" />{QUE[x.g][1]}</h2><b>{x.t}</b><span>{donde(x)}</span>
            <p>{x.g === "escalar" ? "Ya puedes subir el tamaño poco a poco." : "Con 1 micro, sin subir el tamaño."} {papel(x)}</p>
            <div><Copiar x={x} pronto clase="bs" /><a className="bl" href={`#estrategias/${x.n}`}>Ver ficha</a></div></section>))}
        {demo[0] && <section className="de"><h2><Icono k="demo" />Prueba en demo</h2><b>{demo[0].t}</b><span>{donde(demo[0])}</span>
          <p>Es la que antes se confirma: le faltan {Math.max(0, demo[0].d[1] - demo[0].d[0])} sesiones y {Math.max(0, demo[0].d[3] - demo[0].d[2])} operaciones.</p>
          <div><a className="bs" href={`#estrategias/${demo[0].n}`}>Ver ficha</a>{demo.length > 1 && <button className="bl" onClick={() => verGrupo("demo")}>Ver las {demo.length}</button>}</div></section>}
        {cerca[0] && <section><h2><Icono k="papel" />Cerca de servir</h2><b>{cerca[0].t}</b><span>{donde(cerca[0])}</span>
          <p>Si sigue igual, en unas {duracion(cerca[0].px)} podría ir con 1 micro. Todavía no la operes.</p>
          <div><a className="bs" href={`#estrategias/${cerca[0].n}`}>Ver ficha</a>{cerca.length > 1 && <button className="bl" onClick={() => verGrupo("cerca")}>Ver las {cerca.length}</button>}</div></section>}
        {mal_.map((x) => (
          <section key={x.n} className="no"><h2><Icono k="no" />No operes</h2><b>{x.t}</b><span>{donde(x)}</span>
            <p>{x.v ? `En papel ${x.pap < 0 ? `pierde ${usd(-x.pap)}` : `lleva ${mas(x.pap)}`} y se esperaba ${mas(x.esp)}.` : textoDiag(x.dn || {})}</p>
            <div><a className="bs" href={`#estrategias/${x.n}`}>Ver qué pasó</a></div></section>))}
      </div>
      <div className={demo.length && P.length ? "dos hd" : "hd"}>
        {demo.length > 0 && <section className="pn"><div className="t"><div><h2>{demo.length === 1 ? "La que espera tu demo" : `Las ${demo.length} que esperan tu demo`}</h2><p>Primero las que antes se pueden confirmar. Cifras con 1 micro, desde 2024.</p></div></div>
          <table className="lt"><thead><tr><th>Estrategia</th><th>Desde 2017</th><th>Gana al año</th><th>Peor caída</th><th>Le falta</th></tr></thead>
            <tbody>{demo.map((x) => { const p = partesNombre(x.n), ir = `#estrategias/${x.n}`; return (
              <tr key={x.n} className="to" onClick={() => { location.hash = ir; }}><td className="k k1"><a href={ir}><b>{p.titulo}</b></a><small>{p.detalle && <>{p.detalle}<br /></>}{donde(x)}</small></td><td className="k k2"><Mini c={x.curva} /></td>
                <td className="k k3"><b className={signo(x.an)}>{mas(x.an)}</b></td><td>{usd(-x.dd)}</td><td className="k k4">{duracion(x.px)}</td></tr>); })}</tbody></table></section>}
        {P.length > 0 && <section className="pn"><div className="t"><div><h2>Cómo van en papel</h2><p>Dinero simulado en vivo {misma ? `desde el ${fecha(P[0].a)}` : "desde que entró cada una"}, con 1 micro.</p></div></div>
          <div className="pl">{P.map((x) => <EnPapel key={x.n} x={x} />)}</div>
          <p className="ley"><span><i style={{ height: 3, background: "var(--ga)" }} />Lo que lleva</span><span><i style={{ borderTop: "2px dashed var(--tx2)" }} />Lo que se esperaba</span></p>
          {juzga.length > P.length && <p className="s nota">Hay {juzga.length - P.length} más con papel suficiente. <button className="enlace" onClick={() => verGrupo("sirve", "pap")}>Verlas en Estrategias</button></p>}
          {nuevas > 0 && <p className="s nota">{nuevas === 1 ? "Otra acaba de empezar" : `Las otras ${nuevas} acaban de empezar`}: aún no hay sesiones suficientes para juzgar.</p>}</section>}
      </div>
    </>
  );
}

const Cabeza = ({ n, archivo, ver }) => <div className="cab"><div><h1>Hoy</h1><p>{new Intl.DateTimeFormat("es", { weekday: "long", day: "numeric", month: "long" }).format(new Date()).replace(/^./, (c) => c.toUpperCase()).replace(",", "")}. {n === 1 ? "Una estrategia sirve o está por servir" : `${n} estrategias sirven o están por servir`}.{archivo > 0 && <> <button className="enlace" onClick={ver}>Ver las {archivo} del archivo</button></>}</p></div></div>;

function EnPapel({ x }) {
  const s = useMemo(() => [{ v: [0, ...(x.p50 || [])].slice(0, x.pp.length + 1), c: "var(--tx2)", w: 2, d: "4 5" }, { v: [0, ...x.pp], c: x.pap < 0 ? "var(--pe)" : "var(--ga)", w: 2.6, area: 1 }], [x]);
  return (
    <a href={`#estrategias/${x.n}`}><div className="c"><span>{x.t}</span><span className={signo(x.pap)}>{mas(x.pap)}</span></div><div className="c"><small>{x.ses} sesiones</small><small>se esperaba {mas(x.esp)}</small></div>
      <Linea sola etiqueta={`Papel de ${x.t} contra lo esperado`} n={x.pp.length + 1} h={movil() ? 58 : 84} arriba={8} s={s} /></a>
  );
}
