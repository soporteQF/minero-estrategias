const q = new URLSearchParams(location.search), W = +(q.get("w") || 390), H = +(q.get("h") || 760);
const R = document.getElementById("r"), M = document.getElementById("m"), sal = [];
const dormir = (ms) => new Promise((r) => setTimeout(r, ms)), di = (t) => { sal.push(t); R.textContent = sal.join("\n"); };
async function cuadros(w, ms, cada) {
  const g = [], t0 = w.performance.now(); let a = t0, i = 0;
  while (w.performance.now() - t0 < ms) { cada?.(i++); await new Promise((r) => w.requestAnimationFrame(r)); const n = w.performance.now(); g.push(n - a); a = n; }
  g.sort((x, y) => x - y); return `${Math.round(1000 * g.length / (a - t0))} (peor ${Math.round(g.at(-1))} ms)`;
}
(async () => {
  di(`${W}x${H}`);
  const f = document.createElement("iframe"); f.width = W; f.height = H; let err = "";
  for (const r of ["hoy", "estrategias/zona_de_ruido_A"]) {
    const t0 = performance.now(); f.src = `/?b=${Date.now()}#${r}`; M.replaceChildren(f); let w, d;
    for (;;) { await dormir(15); w = f.contentWindow; d = w.document; if (d.querySelector(".pantalla canvas") && d.querySelector(".clave")) break; if (performance.now() - t0 > 20000) { di("no cargó"); return; } }
    di(`\n${r}: curva lista en ${Math.round(performance.now() - t0)} ms`); w.addEventListener("error", (e) => { err += e.message.slice(0, 90); });
    di(`entrar ${await cuadros(w, 1500)}`); await dormir(300);
    const z = d.querySelector(".lienzo"), b = z.getBoundingClientRect();
    di(`mover ${await cuadros(w, 2000, (i) => z.dispatchEvent(new w.PointerEvent("pointermove", { bubbles: true, clientX: b.left + b.width * (0.5 + 0.45 * Math.sin(i / 20)), clientY: b.top + 90 })))} lee: ${d.querySelector(".p-t p").textContent}`);
    z.dispatchEvent(new w.PointerEvent("pointerout", { bubbles: true, relatedTarget: d.body }));
    di(`copiar termina en ${Math.round(d.querySelector(".boton").getBoundingClientRect().bottom)} de ${H}; desborda ${d.documentElement.scrollWidth - w.innerWidth}`);
    for (const k of [2, 0]) { d.querySelectorAll(".pantalla .elegir button")[k].click(); di(`periodo ${await cuadros(w, 900)}`); }
    for (const n of ["VWAP_Dual_M5", "Continuacion_apertura_M5"]) { const s = d.querySelector(".sumar select"); Object.getOwnPropertyDescriptor(w.HTMLSelectElement.prototype, "value").set.call(s, n); s.dispatchEvent(new w.Event("change", { bubbles: true })); di(`comparar ${await cuadros(w, 1300)}`); }
    di(`curvas ${d.querySelectorAll(".clave").length}; deslizar ${await cuadros(w, 4000, () => w.scrollBy(0, 14))}`);
    if (r === "hoy") { w.scrollTo(0, 0); await dormir(400); d.querySelectorAll(".todas button")[5].click(); di(`otra estrategia ${await cuadros(w, 1800)}`); }
    di(`errores: ${err || "ninguno"}; desborda ${d.documentElement.scrollWidth - w.innerWidth}`);
  }
  if (!q.has("deja")) M.replaceChildren(); di("FIN");
})();
