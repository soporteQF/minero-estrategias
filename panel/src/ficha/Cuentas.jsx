import { useState } from "react";
import { Bloque, Cifra, Elegir, Pares, Tabla } from "../ui/piezas";
import { manejo, num, pct, programa, usd } from "../lib/fmt";

const precio = (p) => (!p || p.evaluacion == null ? "sin verificar" : `${usd(p.evaluacion)}${p.periodo === "mensual" ? " al mes" : ""}${p.activacion ? ` + ${usd(p.activacion)}` : ""}`);

export default function Cuentas({ s, b }) {
  const hayCalma = !!s?.prop?.cuentas?.length, hayPrisa = !!b?.usos?.firmas?.length;
  const [ritmo, setRitmo] = useState(hayCalma ? "calma" : "prisa");
  if (!hayCalma && !hayPrisa) return <p className="nada">Todavía no se cruzó con las reglas de las firmas. Se calcula en la próxima corrida completa.</p>;
  const r = s?.prop?.dinero_real, u = b?.usos?.real;
  return (
    <>
      <Bloque t="¿Cuánto capital pide?" d="Tamaño para que la caída de un año malo no pase del 20 % del capital.">
        {r ? (
          <><p className="grito">Con {usd(r.capital)} {r.micros_sugeridos > 0 ? `puedes llevar ${r.micros_sugeridos} ${r.micros_sugeridos === 1 ? "micro" : "micros"}` : "no alcanza para 1 micro"}</p>
            <Pares filas={[["Capital que pide cada micro", usd(r.capital_para_1_micro)], ["Ganancia esperada al año, por micro", usd(r.anual_por_micro)], ["Caída en un año malo, por micro", `−${usd(r.dd95_por_micro)}`]]} /></>
        ) : u && <Pares filas={[["Capital que pide cada micro", usd(u.capital_por_micro)], ["Ganó al año desde 2024, por micro", usd(u.anual_por_micro_ciego)], ["Peor caída desde 2024, por micro", usd(u.dd_ciego_por_micro)]]} />}
      </Bloque>
      <Bloque t="¿Qué firma le conviene?" d="Con las reglas de cada firma. Cifras de 2024 en adelante; el tamaño se eligió con los años anteriores.">
        {hayCalma && hayPrisa && <Elegir etiqueta="Ritmo" valor={ritmo} onChange={setRitmo} opciones={[["calma", "Con calma: pasa más"], ["prisa", "Rápido: tarda menos"]]} />}
        {ritmo === "calma" ? <Calma prop={s.prop} /> : <Prisa firmas={b.usos.firmas} />}
      </Bloque>
      {s?.ajuste?.evaluacion && <Mitad e={s.ajuste.evaluacion} />}
    </>
  );
}

const De100 = ({ v }) => <span className="con-r"><i className="ranura"><u style={{ transform: `scaleX(${(v || 0) / 100})` }} /></i>{num(v, 0)}</span>;

function Calma({ prop }) {
  const [ab, setAb] = useState(null);
  const cs = prop.cuentas, m = cs[0], mc = m.ciego || m.entreno || {};
  const c = (f) => f.ciego || f.entreno || {};
  return (
    <>
      <p className="grito">La que mejor le calza: {m.firma} {programa(m)}</p>
      <div className="cifras">
        <Cifra v={`${num(mc.pasa_pct, 0)} de 100`} t="evaluaciones pasa" /><Cifra v={num(mc.ses_pasar_med, 0)} t="sesiones para pasar" />
        <Cifra v={usd(mc.pagado_medio)} t="cobra por cuenta comprada" /><Cifra v={mc.valor_esperado == null ? "—" : usd(mc.valor_esperado, { signo: true })} t="le queda, quitando el precio" />
      </div>
      <p className="sub">Con {manejo(m.eval)}. Toca una firma para ver sus detalles.</p>
      <Tabla clave={(f) => f.regla} filas={cs} alTocar={(f) => () => setAb(ab === f.regla ? null : f.regla)} destacar={(f) => ab === f.regla} cols={[
        ["firma", "Firma", (f) => <>{f.firma} <span>{programa(f)}{f.mercado === "cfd" ? " (CFD)" : ""}</span>{f.no_verificado?.length > 0 && <small>{f.no_verificado.length} {f.no_verificado.length === 1 ? "dato sin verificar" : "datos sin verificar"}</small>}{ab === f.regla && <Detalle f={f} />}</>],
        ["pasa", "Pasa de cada 100", (f) => <De100 v={c(f).pasa_pct} />], ["ses", "Sesiones", (f) => num(c(f).ses_pasar_med, 0)],
        ["cob", "Cobra si pasa", (f) => (c(f).cobra_si_pasa_pct == null ? "—" : pct(c(f).cobra_si_pasa_pct, 0))],
        ["pag", "Cobrado por cuenta", (f) => usd(c(f).pagado_medio)], ["precio", "Precio", (f) => precio(f.precio)],
        ["ve", "Le queda", (f) => <b>{c(f).valor_esperado == null ? "—" : usd(c(f).valor_esperado, { signo: true })}</b>],
      ]} />
      <p className="sub">Calculado el {prop.fecha}. Primero van las de precio verificado.</p>
    </>
  );
}

const Detalle = ({ f }) => (
  <div className="detalle-f">
    <p>En la evaluación: {manejo(f.eval)}. {f.fondeada ? `En la fondeada: ${manejo(f.fondeada)}.` : "La fondeada no se simuló."}</p>
    <p>De 2017 a 2023 pasaba {num(f.entreno?.pasa_pct, 0)} de 100 y cobraba {usd(f.entreno?.pagado_medio)} por cuenta. Con 1 micro y sin límites diarios, pasaría {num(f.sin_adaptar?.pasa_pct, 0)}.</p>
    {f.no_verificado?.length ? <><p>No se pudo verificar en la web de la firma:</p><ul>{f.no_verificado.map((n) => <li key={n}>{n}</li>)}</ul></> : <p>Todo verificado en las fuentes de la firma.</p>}
  </div>
);

function Prisa({ firmas }) {
  const fs = [...firmas].sort((a, b) => (b.evaluacion?.puntaje ?? -1) - (a.evaluacion?.puntaje ?? -1));
  return (
    <>
      <Tabla clave={(f) => f.regla} filas={fs} cols={[
        ["firma", "Firma", (f) => <>{f.firma} <span>{programa(f)}{f.mercado === "cfd" ? " (CFD)" : ""}{f.no_verificado > 0 ? " *" : ""}</span><small>{manejo(f.evaluacion?.manejo)}</small></>],
        ["p", "Pasa de cada 100", (f) => <De100 v={f.evaluacion?.pasa_pct} />], ["s", "Sesiones", (f) => num(f.evaluacion?.ses, 0)],
        ["c", "Cobrado ya fondeada", (f) => (f.fondeada ? usd(f.fondeada.cobrado) : "—")], ["q", "Fondeadas que quema, de 100", (f) => (f.fondeada ? num(f.fondeada.quema_pct, 0) : "—")],
      ]} />
      <p className="sub">Tamaño buscado para pasar en unas 20 sesiones. * La regla tiene datos que no se pudieron verificar en la web de la firma.</p>
    </>
  );
}

function Mitad({ e }) {
  const [per, setPer] = useState("2024+");
  const [k, setK] = useState(0);
  const fs = e[per].mitad.filter((q) => q.original != null), q = fs[Math.min(k, fs.length - 1)];
  return (
    <Bloque t="¿Ayuda cerrar la mitad antes?" d="La misma estrategia, asegurando la mitad cuando ya ganó 1.5 veces lo arriesgado. Es una regla fija, igual para todas.">
      <div className="mandos-l"><Elegir etiqueta="Años" valor={per} onChange={setPer} opciones={[["2017-23", "2017 a 2023"], ["2024+", "Desde 2024"]]} />
        {fs.length > 1 && <Elegir etiqueta="Tamaño" valor={Math.min(k, fs.length - 1)} onChange={setK} opciones={fs.map((x, i) => [i, `${x.micros} micros`])} />}</div>
      {!q ? <p className="nada">En estos años no hay tamaños comparables a la misma velocidad.</p> : (
        <>
          <div className="cifras"><Cifra v={`${num(q.original, 0)} de 100`} t="pasa la original" /><Cifra v={`${num(q.pasa, 0)} de 100`} t="pasa cerrando la mitad" /><Cifra v={num(q.sesiones, 0)} t="sesiones, las dos igual" /></div>
          <p>{e.sirve ? "Ayuda en los dos periodos. Es solo para evaluaciones: con capital propio, en promedio, no gana más." : "No ayuda de forma clara en los dos periodos: mejor la original."}</p>
          <p className="sub">Promedio de {e.firmas} firmas de 50K con sus reglas.</p>
        </>
      )}
    </Bloque>
  );
}
