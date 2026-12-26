import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
// los datos no van en el JS: los reparte scripts/copiar-datos.mjs en public/d
export default defineConfig({ plugins: [react()] });
