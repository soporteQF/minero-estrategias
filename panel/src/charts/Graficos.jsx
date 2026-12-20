import { useEnVista } from "../lib/vista";
import { useMemo, useState, useId } from "react";
import { motion, AnimatePresence } from "motion/react";
import { scaleLinear, scaleBand } from "d3-scale";
import { line, area, curveMonotoneX, curveBasis } from "d3-shape";
import { useTamano } from "../lib/hooks";
import { usd, num, pct, MESES_CORTOS } from "../lib/fmt";
import { EASE } from "../ui/base";

/* ---------------- línea mínima ---------------- */
export function Sparkline({ valores, color = "#2ee6a6", alto = 46, relleno = true, retraso = 0 }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const uid = useId().replace(/:/g, "");
  const v = valores && valores.length > 1 ? valores : [0, 0];
  const x = scaleLinear().domain([0, v.length - 1]).range([0, w]);
  const lo = Math.min(...v), hi = Math.max(...v);
  const y = scaleLinear().domain([lo, hi === lo ? lo + 1 : hi]).range([alto - 4, 4]);
  const l = line().x((_, i) => x(i)).y((d) => y(d)).curve(curveMonotoneX);
  const a = area().x((_, i) => x(i)).y0(alto).y1((d) => y(d)).curve(curveMonotoneX);
  return (
    <div ref={ref} style={{ height: alto, width: "100%" }}>
      {w > 0 && enVista && (
        <svg width={w} height={alto} style={{ display: "block", overflow: "visible" }}>
          <defs>
            <linearGradient id={`s${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.28" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          {relleno && (
            <motion.path d={a(v)} fill={`url(#s${uid})`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: retraso + 0.6, duration: 1 }} />
          )}
          <motion.path d={l(v)} fill="none" stroke={color} strokeWidth="1.6" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.6, ease: EASE, delay: retraso }} />
          <motion.circle cx={x(v.length - 1)} cy={y(v[v.length - 1])} r="2.6" fill={color} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: retraso + 1.5 }} />
        </svg>
      )}
    </div>
  );
}

/* ---------------- banda de papel (abanico) ---------------- */
export function Abanico({ banda, papel, alto = 300 }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const [hover, setHover] = useState(null);
  const uid = useId().replace(/:/g, "");
  const m = { t: 16, r: 70, b: 26, l: 8 };
  const acum = useMemo(() => {
    let s = 0;
    return [0, ...papel.map((p) => (s += p.pnl))];
  }, [papel]);
  if (!banda) return null;
  const N = banda.p50.length;
  const sb = (k) => [0, ...banda[k]];
  const p1 = sb("p1"), p5 = sb("p5"), p25 = sb("p25"), p50 = sb("p50");
  const p75 = p50.map((v, i) => v + (v - p25[i]));
  const p95 = p50.map((v, i) => v + (v - p5[i]));
  const iw = Math.max(10, w - m.l - m.r);
  const x = scaleLinear().domain([0, N]).range([m.l, m.l + iw]);
  const lo = Math.min(...p1, ...acum), hi = Math.max(...p95, ...acum);
  const y = scaleLinear().domain([lo, hi]).range([alto - m.b, m.t]).nice();
  const ar = (a, b) => area().x((_, i) => x(i)).y0((_, i) => y(a[i])).y1((_, i) => y(b[i])).curve(curveBasis)(a);
  const ln = (v) => line().x((_, i) => x(i)).y((d) => y(d)).curve(curveMonotoneX)(v);
  const k = acum.length - 1;
  const malo = acum[k] < p5[k];
  const col = acum[k] < p1[k] ? "#ff5d73" : malo ? "#f5b544" : "#2ee6a6";
  const mover = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.max(0, Math.min(N, Math.round(x.invert(e.clientX - r.left))));
    setHover(i);
  };
  return (
    <div ref={ref} style={{ position: "relative", height: alto }}>
      {w > 0 && enVista && (
        <svg width={w} height={alto} style={{ display: "block", overflow: "visible" }} onMouseMove={mover} onMouseLeave={() => setHover(null)}>
          <defs>
            <filter id={`g${uid}`}><feGaussianBlur stdDeviation="4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
          </defs>
          <g className="eje">
            {y.ticks(5).map((t) => (
              <g key={t}>
                <line x1={m.l} x2={m.l + iw} y1={y(t)} y2={y(t)} strokeDasharray={t === 0 ? "" : "2 4"} stroke={t === 0 ? "rgba(255,255,255,0.16)" : undefined} />
                <text x={m.l + iw + 10} y={y(t) + 3.5}>{usd(t)}</text>
              </g>
            ))}
            {x.ticks(6).map((t) => (
              <text key={t} x={x(t)} y={alto - 6} textAnchor="middle">{t}</text>
            ))}
          </g>
          {[
            [p1, p5, "rgba(255,93,115,0.13)"],
            [p5, p25, "rgba(139,155,255,0.10)"],
            [p25, p75, "rgba(139,155,255,0.18)"],
            [p75, p95, "rgba(139,155,255,0.10)"],
          ].map(([a, b, c], i) => (
            <motion.path key={i} d={ar(a, b)} fill={c} initial={{ opacity: 0, scaleX: 0 }} animate={{ opacity: 1, scaleX: 1 }} style={{ originX: `${m.l}px` }} transition={{ duration: 1.2, ease: EASE, delay: i * 0.08 }} />
          ))}
          <path d={ln(p50)} fill="none" stroke="rgba(200,208,255,0.7)" strokeDasharray="4 4" strokeWidth="1.2" />
          <path d={ln(p1)} fill="none" stroke="rgba(255,93,115,0.6)" strokeDasharray="2 3" strokeWidth="1" />
          <text x={m.l + iw - 4} y={y(p50[N]) - 7} textAnchor="end" style={{ fill: "rgba(200,208,255,0.85)" }}>esperado</text>
          <text x={m.l + iw - 4} y={y(p1[N]) + 14} textAnchor="end" style={{ fill: "rgba(255,93,115,0.85)" }}>retiro</text>
          <motion.path d={ln(acum)} fill="none" stroke={col} strokeWidth="2.2" filter={`url(#g${uid})`} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.6, delay: 0.6, ease: EASE }} />
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.1 }}>
            <circle cx={x(k)} cy={y(acum[k])} r="10" fill={col}>
              <animate attributeName="r" values="4;14;4" dur="2.2s" repeatCount="indefinite" />
              <animate attributeName="opacity" values="0.4;0;0.4" dur="2.2s" repeatCount="indefinite" />
            </circle>
            <circle cx={x(k)} cy={y(acum[k])} r="4" fill={col} stroke="#05060a" strokeWidth="2" />
          </motion.g>
          {hover !== null && (
            <line x1={x(hover)} x2={x(hover)} y1={m.t} y2={alto - m.b} stroke="rgba(255,255,255,0.25)" strokeDasharray="2 3" />
          )}
        </svg>
      )}
      <AnimatePresence>
        {hover !== null && (
          <motion.div className="tooltip" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} style={{ left: Math.min(x(hover) + 14, w - 200), top: 10 }}>
            <div className="t-f">Sesión {hover} en papel</div>
            {hover <= k && (
              <div className="t-r"><span className="muted">Real</span><b className={`num ${acum[hover] >= 0 ? "up" : "down"}`}>{usd(acum[hover], { signo: true })}</b></div>
            )}
            <div className="t-r"><span className="muted">Esperado</span><b className="num">{usd(p50[hover], { signo: true })}</b></div>
            <div className="t-r"><span className="muted">Malo (5 %)</span><b className="num warn">{usd(p5[hover], { signo: true })}</b></div>
            <div className="t-r"><span className="muted">Retiro (1 %)</span><b className="num down">{usd(p1[hover], { signo: true })}</b></div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/* ---------------- barras verticales ---------------- */
export function Barras({ datos, alto = 200, etiqueta = (d) => d.k, formato = (v) => usd(v), extra }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const [h, setH] = useState(null);
  const m = { t: 14, r: 8, b: 24, l: 8 };
  const x = scaleBand().domain(datos.map((d) => d.k)).range([m.l, w - m.r]).padding(0.28);
  const lo = Math.min(0, ...datos.map((d) => d.v)), hi = Math.max(0, ...datos.map((d) => d.v));
  const y = scaleLinear().domain([lo, hi || 1]).range([alto - m.b, m.t]).nice();
  return (
    <div ref={ref} style={{ position: "relative", height: alto }}>
      {w > 0 && (
        <svg width={w} height={alto} style={{ display: "block" }}>
          <line x1={m.l} x2={w - m.r} y1={y(0)} y2={y(0)} stroke="rgba(255,255,255,0.14)" />
          {datos.map((d, i) => {
            const pos = d.v >= 0;
            const y0 = y(0), y1 = y(d.v);
            return (
              <g key={d.k} onMouseEnter={() => setH(i)} onMouseLeave={() => setH(null)}>
                <rect x={x(d.k) - 4} y={m.t} width={x.bandwidth() + 8} height={alto - m.t - m.b} fill={h === i ? "rgba(255,255,255,0.03)" : "transparent"} rx="6" />
                <motion.rect
                  x={x(d.k)}
                  width={x.bandwidth()}
                  rx="4"
                  fill={pos ? "url(#barUp)" : "url(#barDn)"}
                  initial={{ y: y0, height: 0 }}
                  animate={enVista ? { y: Math.min(y0, y1), height: Math.abs(y1 - y0) } : undefined}
                  transition={{ duration: 0.9, ease: EASE, delay: i * 0.04 }}
                />
                <text x={x(d.k) + x.bandwidth() / 2} y={alto - 6} textAnchor="middle">{etiqueta(d)}</text>
              </g>
            );
          })}
          <defs>
            <linearGradient id="barUp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2ee6a6" /><stop offset="1" stopColor="#2ee6a6" stopOpacity="0.25" /></linearGradient>
            <linearGradient id="barDn" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#ff5d73" /><stop offset="1" stopColor="#ff5d73" stopOpacity="0.25" /></linearGradient>
          </defs>
        </svg>
      )}
      {h !== null && (
        <div className="tooltip" style={{ left: Math.min((x(datos[h].k) || 0) + 20, w - 190), top: 0 }}>
          <div className="t-f">{etiqueta(datos[h])}</div>
          <div className="t-r"><span className="muted">Resultado</span><b className={`num ${datos[h].v >= 0 ? "up" : "down"}`}>{formato(datos[h].v)}</b></div>
          {extra && extra(datos[h])}
        </div>
      )}
    </div>
  );
}

/* ---------------- histograma Monte Carlo ---------------- */
export function Histograma({ mc, alto = 210 }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const m = { t: 30, r: 10, b: 24, l: 10 };
  const n = mc.hist.length;
  const paso = (mc.hasta - mc.desde) / n;
  const x = scaleLinear().domain([mc.desde, mc.hasta]).range([m.l, w - m.r]);
  const y = scaleLinear().domain([0, Math.max(...mc.hist)]).range([alto - m.b, m.t]);
  const marcas = [
    { v: mc.p5, t: "p5", c: "#f5b544" },
    { v: mc.p50, t: "mediana", c: "#c9d0ff" },
    { v: mc.p95, t: "p95", c: "#2ee6a6" },
  ];
  return (
    <div ref={ref} style={{ height: alto }}>
      {w > 0 && (
        <svg width={w} height={alto} style={{ display: "block", overflow: "visible" }}>
          {mc.hist.map((c, i) => {
            const a = mc.desde + i * paso;
            const col = a + paso <= 0 ? "#ff5d73" : "#8b9bff";
            return (
              <motion.rect
                key={i}
                x={x(a) + 1}
                width={Math.max(1, x(a + paso) - x(a) - 2)}
                rx="2"
                fill={col}
                fillOpacity={a + paso <= 0 ? 0.75 : 0.35 + 0.55 * (c / Math.max(...mc.hist))}
                initial={{ y: alto - m.b, height: 0 }}
                animate={enVista ? { y: y(c), height: alto - m.b - y(c) } : undefined}
                transition={{ duration: 0.8, ease: EASE, delay: 0.015 * i }}
              />
            );
          })}
          {x.domain()[0] < 0 && <line x1={x(0)} x2={x(0)} y1={m.t - 6} y2={alto - m.b} stroke="rgba(255,255,255,0.35)" />}
          {marcas.map((mk, i) => (
            <motion.g key={mk.t} initial={{ opacity: 0, y: -6 }} animate={enVista ? { opacity: 1, y: 0 } : undefined} transition={{ delay: 0.8 + i * 0.12 }}>
              <line x1={x(mk.v)} x2={x(mk.v)} y1={m.t - 4} y2={alto - m.b} stroke={mk.c} strokeDasharray="3 3" />
              <text x={x(mk.v)} y={m.t - 16} textAnchor="middle" style={{ fill: mk.c }}>{mk.t}</text>
              <text x={x(mk.v)} y={m.t - 5} textAnchor="middle" style={{ fill: mk.c, fontSize: 10 }}>{usd(mk.v)}</text>
            </motion.g>
          ))}
          {x.ticks(6).map((t) => (
            <text key={t} x={x(t)} y={alto - 6} textAnchor="middle">{usd(t)}</text>
          ))}
        </svg>
      )}
    </div>
  );
}

/* ---------------- mapa de calor mensual ---------------- */
export function MapaMeses({ meses }) {
  const enVista = useEnVista();
  const [h, setH] = useState(null);
  const porAnio = {};
  meses.forEach(([ym, v]) => {
    const a = Math.floor(ym / 100), mm = ym % 100;
    (porAnio[a] = porAnio[a] || {})[mm] = v;
  });
  const anios = Object.keys(porAnio).map(Number).filter((a) => a >= 2017).sort();
  const max = Math.max(...meses.map(([, v]) => Math.abs(v)), 1);
  const color = (v) => {
    if (v === undefined) return "rgba(255,255,255,0.02)";
    const t = Math.min(1, Math.abs(v) / max) ** 0.7;
    return v >= 0 ? `rgba(46,230,166,${0.08 + 0.72 * t})` : `rgba(255,93,115,${0.1 + 0.7 * t})`;
  };
  return (
    <div style={{ display: "grid", gridTemplateColumns: `44px repeat(12, minmax(0,1fr)) 78px`, gap: 4, fontSize: 11 }}>
      <div />
      {MESES_CORTOS.map((mm) => <div key={mm} className="dim" style={{ textAlign: "center" }}>{mm}</div>)}
      <div className="dim" style={{ textAlign: "right" }}>año</div>
      {anios.map((a, fi) => {
        const tot = Object.values(porAnio[a]).reduce((s, v) => s + v, 0);
        return [
          <div key={a + "l"} className="num dim" style={{ alignSelf: "center" }}>{a}</div>,
          ...Array.from({ length: 12 }, (_, i) => {
            const v = porAnio[a][i + 1];
            const k = `${a}-${i}`;
            return (
              <motion.div
                key={k}
                onMouseEnter={() => setH({ k, a, i, v })}
                onMouseLeave={() => setH(null)}
                initial={{ opacity: 0, scale: 0.6 }}
                animate={enVista ? { opacity: 1, scale: 1 } : undefined}
                transition={{ duration: 0.5, ease: EASE, delay: fi * 0.05 + i * 0.015 }}
                style={{
                  height: 26, borderRadius: 6, background: color(v), position: "relative",
                  outline: h?.k === k ? "1px solid rgba(255,255,255,0.6)" : "none",
                  display: "grid", placeItems: "center",
                }}
              >
                {h?.k === k && v !== undefined && (
                  <span className="num" style={{ fontSize: 10, color: "#fff", fontWeight: 600 }}>{usd(v)}</span>
                )}
              </motion.div>
            );
          }),
          <div key={a + "t"} className={`num ${tot >= 0 ? "up" : "down"}`} style={{ textAlign: "right", alignSelf: "center" }}>{usd(tot, { signo: true })}</div>,
        ];
      })}
    </div>
  );
}

/* ---------------- dispersión MAE / MFE ---------------- */
export function Dispersion({ puntos, alto = 260 }) {
  const enVista = useEnVista();
  const [ref, { w }] = useTamano();
  const m = { t: 10, r: 10, b: 28, l: 52 };
  const xs = puntos.map((p) => p[0]), ys = puntos.map((p) => p[1]);
  const x = scaleLinear().domain([Math.min(...xs, 0), 0]).range([m.l, w - m.r]).nice();
  const y = scaleLinear().domain([0, Math.max(...ys, 1)]).range([alto - m.b, m.t]).nice();
  return (
    <div ref={ref} style={{ height: alto }}>
      {w > 0 && (
        <svg width={w} height={alto} style={{ display: "block" }}>
          <g className="eje">
            {y.ticks(4).map((t) => (
              <g key={t}><line x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} strokeDasharray="2 4" /><text x={m.l - 8} y={y(t) + 3} textAnchor="end">{usd(t)}</text></g>
            ))}
            {x.ticks(5).map((t) => <text key={t} x={x(t)} y={alto - 8} textAnchor="middle">{usd(t)}</text>)}
          </g>
          {puntos.map((p, i) => (
            <motion.circle
              key={i}
              cx={x(p[0])}
              cy={y(p[1])}
              r={2.6}
              fill={p[2] >= 0 ? "#2ee6a6" : "#ff5d73"}
              fillOpacity={0.55}
              initial={{ opacity: 0, r: 0 }}
              animate={enVista ? { opacity: 1, r: 2.6 } : undefined}
              transition={{ duration: 0.4, delay: (i % 120) * 0.006 }}
            />
          ))}
        </svg>
      )}
    </div>
  );
}

/* ---------------- embudo ---------------- */
export function Embudo({ etapas }) {
  const enVista = useEnVista();
  const max = etapas[0]?.v || 1;
  return (
    <div style={{ display: "grid", gap: 10 }}>
      {etapas.map((e, i) => {
        const anchoPct = Math.max(3, Math.sqrt(e.v / max) * 100);
        return (
          <div key={e.t} style={{ display: "grid", gridTemplateColumns: "150px minmax(0,1fr) 70px", gap: 14, alignItems: "center" }}>
            <div style={{ fontSize: 12.5 }}>
              {e.t}
              {e.s && <div className="dim" style={{ fontSize: 11 }}>{e.s}</div>}
            </div>
            <div style={{ position: "relative", height: 26, borderRadius: 8, background: "rgba(255,255,255,0.025)", overflow: "hidden" }}>
              <motion.div
                initial={{ width: 0 }}
                animate={enVista ? { width: `${anchoPct}%` } : undefined}
                transition={{ duration: 1.1, ease: EASE, delay: 0.15 + i * 0.12 }}
                style={{
                  position: "absolute", top: 0, bottom: 0, left: 0, borderRadius: 8, overflow: "hidden",
                  background: `linear-gradient(90deg, ${e.c || "#8b9bff"}33, ${e.c || "#8b9bff"}cc)`,
                  boxShadow: `0 0 24px -6px ${e.c || "#8b9bff"}`,
                }}
              >
                <motion.div
                  initial={{ x: "-120%" }}
                  animate={{ x: "420%" }}
                  transition={{ duration: 2.4, repeat: Infinity, repeatDelay: 3.5 + i * 0.5, ease: "easeInOut", delay: 1.8 + i * 0.25 }}
                  style={{ position: "absolute", top: 0, bottom: 0, width: "28%", background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.22), transparent)" }}
                />
              </motion.div>
            </div>
            <div className="num" style={{ textAlign: "right", fontSize: 14, fontWeight: 550 }}>{num(e.v)}</div>
          </div>
        );
      })}
    </div>
  );
}

/* ---------------- matriz de correlación ---------------- */
export function Correlacion({ nombres, matriz, corto = (n) => n }) {
  const enVista = useEnVista();
  const [h, setH] = useState(null);
  const n = nombres.length;
  return (
    <div style={{ display: "grid", gridTemplateColumns: `140px repeat(${n}, minmax(0,1fr))`, gap: 5, fontSize: 11.5 }}>
      <div />
      {nombres.map((nm) => <div key={nm} className="dim" style={{ textAlign: "center", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{corto(nm)}</div>)}
      {nombres.map((fila, i) => [
        <div key={fila} className="muted" style={{ alignSelf: "center", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{corto(fila)}</div>,
        ...nombres.map((col, j) => {
          const v = matriz[i][j];
          const diag = i === j;
          const bg = diag ? "rgba(255,255,255,0.04)" : `rgba(${v > 0.6 ? "255,93,115" : "139,155,255"},${0.08 + Math.abs(v) * 0.75})`;
          return (
            <motion.div
              key={col}
              onMouseEnter={() => setH(`${i}-${j}`)}
              onMouseLeave={() => setH(null)}
              initial={{ opacity: 0, scale: 0.7 }}
              animate={enVista ? { opacity: 1, scale: 1 } : undefined}
              transition={{ delay: 0.1 + (i + j) * 0.06, duration: 0.5, ease: EASE }}
              className="num"
              style={{ height: 40, borderRadius: 8, background: bg, display: "grid", placeItems: "center", fontWeight: 550, color: diag ? "var(--dim)" : "#fff", outline: h === `${i}-${j}` ? "1px solid rgba(255,255,255,0.5)" : "none" }}
            >
              {diag ? "—" : num(v, 2)}
            </motion.div>
          );
        }),
      ])}
    </div>
  );
}

/* ---------------- anillo ---------------- */
export function Anillo({ valor, max = 1, color = "#8b9bff", tam = 92, grosor = 7, children }) {
  const enVista = useEnVista();
  const r = (tam - grosor) / 2;
  const c = 2 * Math.PI * r;
  const f = Math.max(0, Math.min(1, valor / max));
  return (
    <div style={{ position: "relative", width: tam, height: tam }}>
      <svg width={tam} height={tam} style={{ transform: "rotate(-90deg)" }}>
        <circle cx={tam / 2} cy={tam / 2} r={r} stroke="rgba(255,255,255,0.07)" strokeWidth={grosor} fill="none" />
        <motion.circle
          cx={tam / 2} cy={tam / 2} r={r} stroke={color} strokeWidth={grosor} fill="none" strokeLinecap="round"
          strokeDasharray={c}
          initial={{ strokeDashoffset: c }}
          animate={enVista ? { strokeDashoffset: c * (1 - f) } : undefined}
          transition={{ duration: 1.4, ease: EASE, delay: 0.2 }}
          style={{ filter: `drop-shadow(0 0 6px ${color})` }}
        />
      </svg>
      <div style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", textAlign: "center" }}>{children}</div>
    </div>
  );
}

export { pct };
