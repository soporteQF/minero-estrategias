const COL = { NQ: "var(--ocre)", ES: "var(--pizarra)", ETH: "var(--oliva)" }, H = 26;
let D, sel, MAX;
const ancho = (v) => Math.max(1.5, Math.sqrt(Math.abs(v) / MAX) * 44);
const nucleo = (e, i) => `<button class="nucleo nuevo ${sel === e ? "on" : ""}" data-n="${e.n}" aria-label="${e.t}"><svg width="46" height="${H * 10}">${e.y.map((v, k) => v >= 0
  ? `<rect y="${k * H}" width="${ancho(v)}" height="${H - 1}" fill="${COL[e.sym]}" style="animation-delay:${k * 28 + Math.min(i, 12) * 12}ms"/>`
  : `<rect x=".75" y="${k * H + .75}" width="${ancho(v)}" height="${H - 2.5}" fill="url(#r)" stroke="var(--siena)" stroke-width="1.5"/>`).join("")}</svg><div class="base"></div></button>`;
const G = [["micro", "1 micro"], ["demo", "Tu demo"], ["alerta", "Alerta"], ["papel", "En papel"]];
const EST = { micro: "Lista para 1 micro", demo: "Lista para tu demo", alerta: "En alerta", papel: "Sigue en papel" };
const falta = (e) => e.g === "micro" ? [["Para subir el tamaño", `${90 - e.ops} operaciones más`], ["A su ritmo", sem(e.ses)]]
  : e.g === "demo" ? [["En tu cuenta demo", "10 sesiones"], ["Que coincidan con el minero", "5 operaciones"], ["A su ritmo", sem(e.ses)]]
  : e.g === "alerta" ? [["Se esperaba", usd(e.dn.esperado, 1)], ["Peor caída en papel", usd(e.dn.caida)], ["El minero la retira en", usd(e.dn.caida_retiro)]]
  : [["Operaciones en papel", `${e.ops} de 30`], ["A su ritmo", sem(e.ses)]];
const ficha = (e) => `<div><span class="estado ${e.g}">${EST[e.g]}</span><h2 style="margin-top:12px">${nombre(e)}<small>${mk(e)}</small></h2></div>
<div class="cifras"><div class="cifra"><b>${usd(e.y[9], 1)}</b><span>en 2026, simulado con 1 micro</span></div>${e.ops ? `<div class="cifra"><b>${usd(e.pap, 1)}</b><span>en papel, ${e.ops} operaciones</span></div>` : ""}</div>
<div><div class="falta">${falta(e).map(([a, b]) => `<div><span>${a}</span><b>${b}</b></div>`).join("")}</div><button class="accion" style="margin-top:18px" data-copiar="${e.n}">Copiar indicador</button></div>`;
cargar((d) => {
  D = d; sel = D.micro[0]; MAX = Math.max(...D.est.flatMap((e) => e.y.map(Math.abs)));
  $("#app").innerHTML = `<header><div class="ancho"><div class="marca">Minero</div><span>Datos al 23 dic</span></div></header>
  <nav>${NAV.map((n, i) => `<button class="${i ? "" : "on"}">${n}</button>`).join("")}</nav>
  <div class="ancho"><h1>Una puede ir con 1 micro. ${D.demo.length} esperan tu demo.</h1></div>
  <div class="caja"><svg width="0" height="0" style="position:absolute"><pattern id="r" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V5" stroke="var(--siena)" stroke-width="2"/></pattern></svg>
  <div class="zona"><div class="anios">${Array.from({ length: 10 }, (_, i) => `<i>${2017 + i}</i>`).join("")}</div>
  <div class="bandeja">${G.map(([k, t]) => `<div class="grupo"><h3>${t} · ${D[k].length}</h3><div class="nucleos">${D[k].map(nucleo).join("")}</div></div>`).join("")}</div></div></div>
  <div class="ancho"><div class="clave"><span><svg width="16" height="12"><rect width="16" height="12" fill="var(--ocre)"/></svg>Nasdaq</span><span><svg width="16" height="12"><rect width="16" height="12" fill="var(--pizarra)"/></svg>S&amp;P</span><span><svg width="16" height="12"><rect x="1" y="1" width="14" height="10" fill="url(#r)" stroke="var(--siena)" stroke-width="1.5"/></svg>Año que perdió</span><span>Más ancho, más dinero ese año</span></div>
  <section class="ficha">${ficha(sel)}</section>
  <section class="lista"><h2>Las ${D.demo.length} de tu demo</h2><p>10 sesiones y 5 operaciones que cuadren con el minero. Primero las más rápidas.</p><div class="filas">${D.demo.map((e) => `<div class="fila"><svg class="mini" viewBox="0 0 34 40">${e.y.map((v, k) => `<rect y="${k * 4}" width="${ancho(v) * .77}" height="3.4" fill="${v < 0 ? "var(--siena)" : COL[e.sym]}"/>`).join("")}</svg><b>${nombre(e)}<small>${mk(e)} · ${sem(e.ses)}</small></b><button class="cop" data-copiar="${e.n}">Copiar indicador</button></div>`).join("")}</div></section></div>`;
  $(".bandeja").addEventListener("click", (ev) => { const b = ev.target.closest(".nucleo"); if (!b) return; sel = D.est.find((e) => e.n === b.dataset.n); $$(".nucleo").forEach((x) => x.classList.toggle("on", x === b)); $(".ficha").innerHTML = ficha(sel); });
});
