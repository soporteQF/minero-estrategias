const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const nf = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 0 });
const usd = (n, sg) => `${n < 0 ? "−" : sg && n > 0 ? "+" : ""}$${nf.format(Math.abs(Math.round(n)))}`;
const sem = (s) => s <= 5 ? "1 semana" : s / 5 < 10 ? `${Math.round(s / 5)} semanas` : s / 21 < 18 ? `${Math.round(s / 21)} meses` : `${(s / 252).toFixed(1).replace(".", ",")} años`;
const nombre = (e) => e.t + (e.d ? `<small>${e.d}</small>` : "");
const mk = (e) => `${e.sym} · ${e.tf.replace("M", "")} min`;
const NAV = ["Hoy", "Estrategias", "Carteras", "Minero"];
async function cargar(f) {
  const D = await (await fetch("/direcciones/datos.json")).json();
  const g = (k) => D.est.filter((e) => e.g === k).sort((a, b) => a.ses - b.ses);
  D.micro = g("micro"); D.demo = g("demo"); D.alerta = g("alerta"); D.papel = g("papel"); f(D);
  document.addEventListener("click", async (ev) => {
    const b = ev.target.closest("[data-copiar]"); if (!b) return; ev.stopPropagation();
    const t = b.innerHTML; try { await navigator.clipboard.writeText(await (await fetch(`/pine/${b.dataset.copiar}_indicador.pine.txt`)).text()); b.innerHTML = "Copiado"; } catch { b.innerHTML = "No se pudo"; }
    setTimeout(() => (b.innerHTML = t), 1800);
  });
}
