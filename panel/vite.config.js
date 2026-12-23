import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
// el JS ya no lleva los datos (van en public/datos.json); el aviso queda apenas por encima de las librerías
export default defineConfig({ plugins: [react()], build: { chunkSizeWarningLimit: 600 } });
