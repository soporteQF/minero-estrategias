import { createRoot } from "react-dom/client";
import App from "./App";
import { pedir } from "./lib/datos";
import { ponerTitulos } from "./lib/fmt";
import "./estilo.css";

const raiz = createRoot(document.getElementById("root"));
pedir("base.json").then((base) => {
  ponerTitulos(Object.fromEntries(base.lista.map((x) => [x.n, x.t])));
  raiz.render(<App base={base} />);
}, () => raiz.render(<p className="fallo">No se pudieron cargar los datos del minero. Recarga la página en un momento.</p>));
