/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Em desenvolvimento o Vite roda na porta 5173 e repassa /api para o FastAPI (8000).
// Em produção o FastAPI serve o build (pasta dist) — mesma origem.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      // Fotos dos produtos são servidas pela API (pasta dados/imagens).
      "/imagens": "http://127.0.0.1:8000",
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/testes/configuracao.ts"],
    // Testes que digitam em formulários longos (ex.: cadastro de produto) passam de 5 s.
    testTimeout: 15_000,
    css: false,
  },
});
