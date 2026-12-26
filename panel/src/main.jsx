import { createRoot } from "react-dom/client";
import { pedir } from "./lib/datos";
import { conTildes, ponerTitulos } from "./lib/fmt";

const raiz = createRoot(document.getElementById("root"));
pedir("base.json").then(async (base) => {
  for (const x of base.lista) x.t = conTildes(x.t);
  ponerTitulos(Object.fromEntries(base.lista.map((x) => [x.n, x.t])));
  // en esta rama Hoy y la ficha de lo que sigue el minero ya van en acero; el resto sigue como está publicado
  const siguen = new Set(base.lista.filter((x) => x.g !== "guardada").map((x) => x.n));
  const enAcero = () => { const h = decodeURIComponent(location.hash.slice(1)), [v, n, parte] = h.split("/"); return !h || h === "hoy" || (v === "estrategias" && siguen.has(n) && !parte); };
  const lado = enAcero();
  addEventListener("hashchange", () => { if (enAcero() !== lado) location.reload(); });
  const { default: Vista } = await (lado ? import("./acero/Acero") : import("./Viejo"));
  raiz.render(<Vista base={base} />);
}).catch(() => raiz.render(<p>No se pudieron cargar los datos del minero. Recarga la página en un momento.</p>));
