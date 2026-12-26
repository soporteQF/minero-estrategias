// Mide peso, tiempo hasta ver contenido, cambio de pestaña y deslizamiento, en un marco del tamaño pedido.
const q = new URLSearchParams(location.search), W = +(q.get("w") || 390), H = +(q.get("h") || 800);
const R = document.getElementById("r"), M = document.getElementById("m"), sal = [];
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const cuadro = (w) => new Promise((r) => w.requestAnimationFrame(r));
const di = (t) => { sal.push(t); R.textContent = sal.join("\n"); };
const p = (x) => Math.round(x);
async function cuadros(w, ms, cada) {
  const g = []; const t0 = w.performance.now(); let a = t0, i = 0;
  while (w.performance.now() - t0 < ms) { cada && cada(i++); await cuadro(w); const n = w.performance.now(); g.push(n - a); a = n; }
  g.sort((x, y) => x - y);
  return { fps: p(1000 * g.length / (a - t0)), p95: p(g[Math.floor(g.length * 0.95)] || 0), peor: p(g[g.length - 1] || 0) };
}
(async () => {
  let k = 0; const b0 = performance.now(); for (let i = 0; i < 3e7; i++) k += Math.sqrt(i); const bench = performance.now() - b0;
  di(`${W}x${H} · referencia de procesador ${p(bench)} ms (${k > 0 ? "ok" : ""})`);
  const f = document.createElement("iframe"); f.width = W; f.height = H; const t0 = performance.now(); f.src = q.get("u") || "/"; M.append(f);
  let w, d;
  for (;;) { await dormir(20); w = f.contentWindow; d = w.document; const m = d.querySelector("main"); if (m && m.scrollHeight > 300) break; if (performance.now() - t0 > 30000) return di("no cargó"); }
  const listo = performance.now() - t0; await dormir(2500);
  const rec = w.performance.getEntriesByType("resource"); const s = (a) => p(a.reduce((x, e) => x + (e.encodedBodySize || 0), 0) / 1024), u = (a) => p(a.reduce((x, e) => x + (e.decodedBodySize || 0), 0) / 1024);
  di(`contenido a los ${p(listo)} ms · bajado ${s(rec)} KB (${u(rec)} KB abierto) en ${rec.length} archivos · datos ${s(rec.filter((e) => /json/.test(e.name)))} KB`);
  let largas = []; try { new w.PerformanceObserver((l) => largas.push(...l.getEntries())).observe({ type: "longtask", buffered: true }); } catch {}
  await dormir(100); di(`tareas que traban al cargar: ${largas.length}, suman ${p(largas.reduce((a, e) => a + e.duration, 0))} ms, la peor ${p(Math.max(0, ...largas.map((e) => e.duration)))} ms`);
  di("pestaña | cambio ms | trabas ms | fps al entrar | peor cuadro | fps al deslizar | p95 | peor | alto px | elementos | animaciones fijas");
  const nav = () => [...(d.querySelector("nav") || d).querySelectorAll("button,a")]; const nombres = nav().map((x) => x.textContent.trim());
  const extra = (q.get("rutas") || "").split(",").filter(Boolean);
  for (const n of [...nombres, ...extra.map((x) => "#" + x)]) {
    largas = []; const a = w.performance.now(), html0 = d.querySelector("main")?.innerText.slice(0, 200);
    if (n[0] === "#") w.location.hash = n; else nav().find((x) => x.textContent.trim() === n).click();
    const primera = n === nombres[0];
    while (!primera && w.performance.now() - a < 6000) { await cuadro(w); const m = d.querySelector("main"); if (m && m.innerText.slice(0, 200) !== html0 && m.innerText.length > 100) break; }
    const c = w.performance.now() - a; const e = await cuadros(w, 1500); await dormir(1200);
    const alto = d.documentElement.scrollHeight; w.scrollTo(0, 0);
    const sc = await cuadros(w, 2000, () => w.scrollBy(0, 45)); const tr = p(largas.reduce((x, y) => x + y.duration, 0)); await dormir(300);
    let an = 0; try { an = d.getAnimations().filter((x) => x.playState === "running").length; } catch {}
    di(`${n} | ${p(c)} | ${tr} | ${e.fps} | ${e.peor} | ${sc.fps} | ${sc.p95} | ${sc.peor} | ${alto} | ${d.querySelectorAll("*").length} | ${an}`);
    w.scrollTo(0, 0); await dormir(200);
  }
  f.remove(); di("FIN");
})();
