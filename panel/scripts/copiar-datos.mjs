// Copia el estado exportado por el minero (estado/panel/datos.json) a public/ antes de compilar.
// El panel lo carga con fetch al abrir (no va dentro del JS).
import { copyFileSync, existsSync, mkdirSync, readdirSync, rmSync } from "node:fs";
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
// los scripts de TradingView van aparte: el panel baja solo el que se copia
const pine = resolve(aqui, "../../estado/pine");
const pineSal = resolve(aqui, "../public/pine");
rmSync(pineSal, { recursive: true, force: true });
mkdirSync(pineSal, { recursive: true });
const scripts = existsSync(pine) ? readdirSync(pine).filter((f) => f.endsWith(".pine")) : [];
scripts.forEach((f) => copyFileSync(resolve(pine, f), resolve(pineSal, `${f}.txt`)));
console.log(`datos del minero copiados, ${scripts.length} scripts de TradingView`);
