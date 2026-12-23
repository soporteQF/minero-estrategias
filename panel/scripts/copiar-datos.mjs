// Copia el estado exportado por el minero (estado/panel/datos.json) a public/ antes de compilar.
// El panel lo carga con fetch al abrir (no va dentro del JS).
import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const aqui = dirname(fileURLToPath(import.meta.url));
const origen = resolve(aqui, "../../estado/panel/datos.json");
const destino = resolve(aqui, "../public/datos.json");
mkdirSync(dirname(destino), { recursive: true });
if (!existsSync(origen)) {
  console.error("No encuentro estado/panel/datos.json. Corre: python -m minero.panel");
  process.exit(1);
}
copyFileSync(origen, destino);
console.log("datos del minero copiados");
