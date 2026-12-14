import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const brandDir = fileURLToPath(new URL("../brand", import.meta.url));

export default defineConfig({
  plugins: [react()],
  publicDir: fileURLToPath(new URL("../brand/favicon", import.meta.url)),
  resolve: {
    alias: { "@brand": brandDir },
  },
  server: {
    fs: { allow: [".", brandDir] },
    proxy: {
      "/api": { target: process.env.API_URL ?? "http://localhost:8000", changeOrigin: true },
    },
  },
});
