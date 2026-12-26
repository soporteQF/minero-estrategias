// TEMPORAL: solo en la vista previa, para elegir la letra. Se quita antes de publicar.
export const LETRAS = {
  gsans: ["Google Sans Flex", ["100 900"]], zen: ["Zen Maru", ["300", "400", "500", "700"]],
  mplus: ["M PLUS Rounded", ["100", "300", "400", "500", "700"]], quick: ["Quicksand", ["300 700"]],
  dosis: ["Dosis", ["200 800"]], kod: ["Kodchasan", ["200", "300", "400", "500", "600"]],
  nunito: ["Nunito", ["200 900"]], livvic: ["Livvic", ["200", "300", "400", "500", "600"]],
};
export function letra() {
  const pide = new URLSearchParams(location.search).get("letra");
  try { if (pide) sessionStorage.letra = pide; } catch {}
  let k = pide; try { k ||= sessionStorage.letra; } catch {}
  if (!LETRAS[k]) return;
  for (const s of document.styleSheets) try { [...s.cssRules].forEach((r, i) => { if (r.type === 5) s.deleteRule(i); }); } catch {}
  const e = document.createElement("style");
  e.textContent = LETRAS[k][1].map((p) => `@font-face{font-family:Acero;src:url(/f/${k}-${p.replace(" ", "_")}.woff2) format("woff2");font-weight:${p};size-adjust:${{ dosis: 104, livvic: 95, kod: 88, mplus: 90 }[k] || 92}%;font-display:swap}`).join("");
  document.head.append(e); document.documentElement.dataset.letra = k;
}
