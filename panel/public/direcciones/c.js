// punzones: cada prueba superada deja su marca; la que falta queda en contorno
const F = { ex: "M4 4h36v20c0 9-9 14-18 17C13 38 4 33 4 24z", an: "M12 6h20l9 16-9 16H12L3 22z", pa: "M22 3l19 19-19 19L3 22z", de: "M22 3a19 19 0 100 38 19 19 0 000-38z" };
const TX = { ex: "16", an: "14-16", pa: "30", de: "D" };
const punz = (k, si, i = 0) => `<svg viewBox="0 0 44 44" class="${si ? "si" : "no"}" style="animation-delay:${i * 60}ms"><path d="${F[k]}" fill="${si ? "currentColor" : "none"}" stroke="currentColor" stroke-width="1.6" ${si ? "" : 'stroke-dasharray="3 3"'}/><text x="22" y="${k === "ex" ? 26 : 27}" text-anchor="middle" font-family="Bitter" font-weight="700" font-size="${k === "an" ? 11.5 : 15}" fill="${si ? "#1d0f06" : "currentColor"}">${TX[k]}</text></svg>`;
cargar((D) => {
  const marcas = (e, i) => `<div class="punz">${punz("ex", 1, i)}${punz("an", e.v === "pasa", i + 1)}${punz("pa", e.ops >= 30, i + 2)}${punz("de", 0, i + 3)}</div>`;
  const fila = (e, i, lleno) => `<div class="fila"><div class="nom">${nombre(e)}<small>${mk(e)}</small></div><div class="t">${e.g === "micro" ? `<b>${usd(e.pap, 1)}</b>en papel` : e.g === "alerta" ? `<b class="perd">${usd(e.pap, 1)}</b>se esperaba ${usd(e.esp, 1)}` : `<b>${sem(e.ses)}</b>a su ritmo`}</div>${marcas(e, i)}${e.g === "alerta" ? "" : `<button class="copiar ${lleno ? "lleno" : ""}" data-copiar="${e.n}">Copiar indicador</button>`}</div>`;
  const eq = D.cart.eq, W = 600, H = 200, mx = Math.max(...eq), x = (i) => i * W / (eq.length - 1), y = (v) => H - 6 - (v / mx) * (H - 16);
  const l = eq.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const ray = eq.filter((_, i) => i % 2 === 0).map((v, i) => `M${x(i * 2).toFixed(1)} ${H}V${(y(v) + 4).toFixed(1)}`).join("");
  $("#app").innerHTML = `<header><div class="ancho">Minero<span>Datos al 23 dic</span></div></header><nav>${NAV.map((n, i) => `<button class="${i ? "" : "on"}">${n}</button>`).join("")}</nav>
  <section class="lamina"><div class="ancho"><h1>Una ya tiene las marcas para ir con 1 micro. ${D.demo.length} esperan tu demo.</h1>
  <svg class="grabado" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><path d="${ray}" stroke="var(--cobre)" stroke-width="1" opacity=".5" vector-effect="non-scaling-stroke"/><path class="l" pathLength="1" d="${l}" fill="none" stroke="var(--cobre)" stroke-width="2.4" vector-effect="non-scaling-stroke"/></svg>
  <div class="pie"><span><b>${usd(D.cart.papel, 1)}</b>en papel desde el 9 de octubre</span><span style="text-align:right"><b>${usd(D.cart.neto)}</b>simulado desde 2017, 1 micro de cada una</span></div></div></section>
  <div class="ancho"><div class="clave"><span>${punz("ex", 1)}Examen de 16 pruebas</span><span>${punz("an", 1)}Años que nadie usó</span><span>${punz("pa", 1)}30 operaciones en papel</span><span>${punz("de", 1)}Tu demo</span></div>
  <h2>Con 1 micro</h2><p>También sirve para una evaluación barata, sin subir el tamaño.</p>${D.micro.map((e, i) => fila(e, i, 1)).join("")}
  <h2>Para tu demo</h2><p>10 sesiones y 5 operaciones que cuadren con el minero.</p>${D.demo.map((e, i) => fila(e, i)).join("")}
  <h2>En alerta</h2><p>Va peor de lo esperado. No la operes.</p>${D.alerta.map((e, i) => fila(e, i)).join("")}</div>`;
});
