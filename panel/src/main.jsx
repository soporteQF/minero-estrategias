import { createRoot } from "react-dom/client";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./styles.css";
import App from "./App";
import { ponerTitulos } from "./lib/fmt";

// Los datos del minero se cargan aparte (public/datos.json): así cada corrida no cambia el JS del panel
// ni obliga a bajarlo de nuevo, y el JSON no queda dentro del código.
const raiz = createRoot(document.getElementById("root"));

fetch("/datos.json", { cache: "no-cache" })
  .then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  })
  .then((datos) => {
    ponerTitulos(datos.titulos);
    raiz.render(<App datos={datos} />);
  })
  .catch((e) => {
    raiz.render(
      <div style={{ padding: 32, fontFamily: "system-ui", color: "#ccc" }}>
        No se pudieron cargar los datos del minero ({String(e.message || e)}). Vuelve a cargar la página.
      </div>
    );
  });
