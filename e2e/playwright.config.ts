import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

/**
 * Testes E2E (sistêmicos) — obrigatórios antes de qualquer entrega (doc 07).
 *
 * Sobe o sistema REAL: FastAPI servindo o build do React, com um banco SQLite exclusivo
 * para os testes (e2e/.dados/e2e.db), nunca o banco de produção.
 * Pré-requisito: `npm run build` no frontend (o script testar_tudo.ps1 já faz isso).
 */
const PORTA = 8010;
const raiz = path.resolve(import.meta.dirname, "..");
const bancoE2e = path.join(import.meta.dirname, ".dados", "e2e.db").replaceAll("\\", "/");

export default defineConfig({
  testDir: "./testes",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "relatorio" }]],
  globalSetup: "./configuracao-global.ts",
  use: {
    baseURL: `http://127.0.0.1:${PORTA}`,
    locale: "pt-BR",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
    { name: "celular", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: `python -m uv run alembic upgrade head && python -m uv run uvicorn app.main:app --host 127.0.0.1 --port ${PORTA}`,
    cwd: path.join(raiz, "backend"),
    url: `http://127.0.0.1:${PORTA}/api/v1/saude`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: {
      AMBIENTE: "teste",
      DATABASE_URL: `sqlite+aiosqlite:///${bancoE2e}`,
      CAMINHO_FRONTEND_DIST: path.join(raiz, "frontend", "dist"),
    },
  },
});
