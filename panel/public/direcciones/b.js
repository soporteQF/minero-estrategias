const IC = {
  micro: `<svg class="icono" viewBox="0 0 54 54"><rect width="54" height="54" fill="#fff"/><path d="M12 28l11 11 20-24" fill="none" stroke="#00824a" stroke-width="7"/></svg>`,
  demo: `<svg class="icono" viewBox="0 0 54 54"><circle cx="27" cy="27" r="27" fill="#fff"/><path d="M14 27h24M28 16l11 11-11 11" fill="none" stroke="#0b57c4" stroke-width="7"/></svg>`,
  alerta: `<svg class="icono" viewBox="0 0 54 54"><path d="M27 3l26 47H1z" fill="#111"/><path d="M27 20v15M27 39v6" stroke="#ffc800" stroke-width="6"/></svg>`,
  papel: `<svg class="icono" viewBox="0 0 54 54"><rect width="54" height="54" fill="#111"/><path d="M14 14h26L27 27l13 13H14l13-13z" fill="#dcdcd7"/></svg>` };
cargar((D) => {
  const placa = (e, q, c = 1) => `<div class="placa"><b>${nombre(e)}<small>${mk(e)}</small></b><div class="q">${q}</div>${c ? `<button class="copiar" data-copiar="${e.n}">Copiar indicador</button>` : ""}</div>`;
  const niv = (k, n, t, p, cuerpo) => `<section class="nivel n-${k}"><div class="ancho"><div class="cab"><div class="num">${n}</div><div>${IC[k]}<h2 style="margin-top:10px">${t}</h2><p>${p}</p></div></div><div>${cuerpo}</div></div></section>`;
  const z = D.micro[0], a = D.alerta[0];
  $("#app").innerHTML = `<header><div class="ancho">Minero<span>Datos al 23 dic</span></div></header><nav>${NAV.map((n, i) => `<button class="${i ? "" : "on"}">${n}</button>`).join("")}</nav>` +
  niv("micro", D.micro.length, "Puede ir con 1&nbsp;micro", "O en una evaluación barata, sin subir el tamaño.", `<div class="grande"><div class="t">${z.t}<small style="font:400 17px Sofia">${mk(z)}</small></div><div class="tira"><div><b>${usd(z.pap, 1)}</b><span>en papel</span></div><div><b>${z.ops} de 90</b><span>operaciones para subir</span></div></div><div class="avance"><i style="width:${100 * z.ops / 90}%"></i></div><button class="copiar xl" data-copiar="${z.n}">Copiar indicador</button></div>`) +
  niv("alerta", D.alerta.length, "Va peor de lo esperado", "No la operes.", `<div class="grande"><div class="t">${a.t}</div><div class="tira"><div><b>${usd(a.pap, 1)}</b><span>en papel</span></div><div><b>${usd(a.esp, 1)}</b><span>se esperaba</span></div><div><b>${usd(a.dn.caida)}</b><span>peor caída</span></div><div><b>${usd(a.dn.caida_retiro)}</b><span>aquí se retira</span></div></div></div>`) +
  niv("demo", D.demo.length, "Esperan tu demo", "10 sesiones y 5 operaciones que cuadren con el minero.", `<div class="lista">${D.demo.map((e) => placa(e, sem(e.ses))).join("")}</div>`) +
  niv("papel", D.papel.length, "Siguen en papel", "Les faltan operaciones. No hay nada que hacer.", `<div class="lista">${D.papel.slice(0, 6).map((e) => placa(e, sem(e.ses), 0)).join("")}<button class="mas">Ver las ${D.papel.length}</button></div>`);
});
