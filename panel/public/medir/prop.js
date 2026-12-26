const q = new URLSearchParams(location.search), W = +(q.get("w") || 390), H = +(q.get("h") || 760);
const R = document.getElementById("r"), M = document.getElementById("m"), sal = [];
const dormir = (ms) => new Promise((r) => setTimeout(r, ms)), di = (t) => { sal.push(t); R.textContent = sal.join("\n"); };
async function cuadros(w, ms, cada) {
  const g = [], t0 = w.performance.now(); let a = t0, i = 0;
  while (w.performance.now() - t0 < ms) { cada?.(i++); await new Promise((r) => w.requestAnimationFrame(r)); const n = w.performance.now(); g.push(n - a); a = n; }
  g.sort((x, y) => x - y); return `${Math.round(1000 * g.length / (a - t0))} (peor ${Math.round(g.at(-1))} ms)`;
}
(async () => {
  di(`${W}x${H}\nversión | contenido ms | entrar | mover dedo o cursor | deslizar | cambiar periodo | cambiar estrategia | botón copiar termina en | ancho desborda | errores`);
  for (const v of [1, 2, 3]) {
    const f = document.createElement("iframe"); f.width = W; f.height = H; const t0 = performance.now(); f.src = `/?b=${v}${Date.now()}#v${v}`; M.replaceChildren(f);
    let w, d, err = ""; for (;;) { await dormir(15); w = f.contentWindow; d = w.document; if (d.querySelector("canvas") && d.querySelector(".lista")) break; if (performance.now() - t0 > 20000) { di(`v${v} no cargó`); break; } }
    const listo = Math.round(performance.now() - t0); w.addEventListener("error", (e) => { err += e.message.slice(0, 80); });
    const entra = await cuadros(w, 1500); await dormir(400);
    const z = d.querySelector(".relieve,.reloj,.billete"), b = z.getBoundingClientRect(), tipo = W > 800 ? "mouse" : "touch";
    const mv = await cuadros(w, 2000, (i) => { const a = i / 18; z.dispatchEvent(new w.PointerEvent("pointermove", { bubbles: true, pointerType: tipo, clientX: b.left + b.width / 2 + Math.cos(a) * b.width * 0.36, clientY: b.top + b.height / 2 + Math.sin(a) * b.width * 0.36 * (v === 2 ? 1 : 0.4) })); });
    const bot = Math.round(d.querySelector(".boton").getBoundingClientRect().bottom), des = d.documentElement.scrollWidth - w.innerWidth;
    const sc = await cuadros(w, 2000, () => w.scrollBy(0, 12)); w.scrollTo(0, 0); await dormir(300);
    d.querySelectorAll(".periodo button")[2].click(); const pe = await cuadros(w, 1400);
    d.querySelectorAll(".lista button")[7].click(); const es = await cuadros(w, 1800);
    di(`v${v} | ${listo} | ${entra} | ${mv} | ${sc} | ${pe} | ${es} | ${bot} de ${H} | ${des} | ${err}`);
  }
  M.replaceChildren(); di("FIN");
})();
