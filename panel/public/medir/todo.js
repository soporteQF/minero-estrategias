const q = new URLSearchParams(location.search), W = +(q.get("w") || 390), H = +(q.get("h") || 760), R = document.getElementById("r"), M = document.getElementById("m"), sal = [];
const dormir = (ms) => new Promise((r) => setTimeout(r, ms)), di = (t) => { sal.push(t); R.textContent = sal.join("\n"); };
async function cu(w, ms, cada) {
  const g = [], t0 = w.performance.now(); let a = t0;
  while (w.performance.now() - t0 < ms) { cada?.(); await new Promise((r) => w.requestAnimationFrame(r)); const n = w.performance.now(); g.push(n - a); a = n; }
  g.sort((x, y) => x - y); return `${Math.round((1000 * g.length) / (a - t0))}/${Math.round(g.at(-1))}ms`;
}
const S = "estrategias/zona_de_ruido_A";
const rutas = q.get("r") ? q.get("r").split(",") : ["hoy", "estrategias", "carteras", "minero", "minero/busquedas", "minero/afinar", S, `${S}/reglas`, `${S}/resultados`, `${S}/cuentas`, `${S}/pruebas`, `${S}/operaciones`, "estrategias/gen_070fee9006"];
(async () => {
  di(`${W}x${H}: cuadros por segundo / peor cuadro`);
  const f = document.createElement("iframe"); f.width = W; f.height = H; f.style.border = 0; f.src = `/?b=${Date.now()}#minero/datos`; M.append(f); await dormir(3500);
  const w = f.contentWindow, d = w.document; let err = ""; w.addEventListener("error", (e) => { err += `${e.message.slice(0, 90)} `; });
  for (const r of rutas) {
    w.location.hash = r; const e = await cu(w, 1300); w.scrollTo(0, 0);
    const s = await cu(w, 1500, () => w.scrollBy(0, W < 800 ? 16 : 22));
    di(`${r.replace(S, "A")}: entrar ${e}, deslizar ${s}, desborda ${d.documentElement.scrollWidth - w.innerWidth}, alto ${d.documentElement.scrollHeight}, ${d.querySelector("h1")?.textContent.slice(0, 30)}${d.body.textContent.includes("no se pudo mostrar") ? " FALLO" : ""}`);
  }
  di(`errores: ${err || "ninguno"}`); di("FIN");
})();
