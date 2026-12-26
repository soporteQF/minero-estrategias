// TEMPORAL: solo en la vista previa, para elegir la letra. Se quita antes de publicar.
const LETRAS = [
  ["quick", ["300 700"], 92], ["zen", ["300", "400", "500", "700"], 94], ["kod", ["200", "300", "400", "500", "600"], 88],
];
export function letra() {
  let n = +new URLSearchParams(location.search).get("letra");
  if (!LETRAS[n - 1]) try { n = +localStorage.letra || 1; } catch { n = 1; }
  const [k, pesos, talla] = LETRAS[n - 1] || LETRAS[0];
  for (const s of document.styleSheets) try { [...s.cssRules].forEach((r, i) => { if (r.type === 5) s.deleteRule(i); }); } catch {}
  const e = document.createElement("style");
  e.textContent = pesos.map((p) => `@font-face{font-family:Acero;src:url(/f/${k}-${p.replace(" ", "_")}.woff2) format("woff2");font-weight:${p};size-adjust:${talla}%;font-display:swap}`).join("")
    + "h1{letter-spacing:-.012em}.clave strong,.cifra b,.tramos strong{letter-spacing:-.012em!important}.probar{position:fixed;z-index:8;right:14px;bottom:14px;display:flex;gap:4px;align-items:center;padding:5px 5px 5px 16px;border-radius:99px;color:#eef1f1;background:linear-gradient(#343b3d,#121516);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 10px 20px -6px rgba(0,0,0,.7);font-size:16px}.probar button{width:38px;height:38px;border-radius:50%;text-align:center}.probar [aria-pressed=true]{background:linear-gradient(#f1f4f4,#a5aeb0);color:#101314}";
  document.head.append(e);
  const b = document.createElement("div"); b.className = "probar"; b.append("Letra ");
  LETRAS.forEach((_, i) => {
    const x = document.createElement("button"); x.textContent = i + 1; x.ariaPressed = i + 1 === n; x.ariaLabel = `Letra ${i + 1}`;
    x.onclick = () => { try { localStorage.letra = i + 1; } catch {} const u = new URL(location); u.searchParams.set("letra", i + 1); history.replaceState(null, "", u); location.reload(); };
    b.append(x);
  });
  document.body.append(b);
}
