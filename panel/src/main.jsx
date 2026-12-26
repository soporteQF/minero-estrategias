import { createRoot } from "react-dom/client";
import { pedir } from "./lib/datos";
import { conTildes, ponerTitulos } from "./lib/fmt";
import Acero from "./acero/Acero";
import { letra } from "./letras"; // temporal

letra();

const raiz = createRoot(document.getElementById("root"));
pedir("base.json").then((base) => {
  for (const x of base.lista) x.t = conTildes(x.t);
  ponerTitulos(Object.fromEntries(base.lista.map((x) => [x.n, x.t])));
  raiz.render(<Acero base={base} />);
}).catch(() => raiz.render(<p style={{ padding: 24 }}>No se pudieron cargar los datos del minero. Recarga la página en un momento.</p>));
