import { createRoot } from "react-dom/client";
import { pedir } from "./lib/datos";
import { conTildes, ponerTitulos } from "./lib/fmt";

const raiz = createRoot(document.getElementById("root"));
// en esta rama Hoy son tres propuestas; el resto del panel sigue como está publicado
const esHoy = () => { const h = location.hash.slice(1); return !h || h === "hoy" || /^v[123]$/.test(h); };
const lado = esHoy();
addEventListener("hashchange", () => { if (esHoy() !== lado) location.reload(); });
const vista = lado ? import("./propuestas/Propuestas") : import("./Viejo");
Promise.all([pedir("base.json"), vista]).then(([base, { default: Vista }]) => {
  for (const x of base.lista) x.t = conTildes(x.t);
  ponerTitulos(Object.fromEntries(base.lista.map((x) => [x.n, x.t])));
  raiz.render(<Vista base={base} />);
}, () => raiz.render(<p>No se pudieron cargar los datos del minero. Recarga la página en un momento.</p>));
