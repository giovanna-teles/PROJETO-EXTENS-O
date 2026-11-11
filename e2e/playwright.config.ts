import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

/**
 * Testes E2E (sistêmicos) — obrigatórios antes de qualquer entrega (doc 07).
 *
 * Sobe o sistema REAL: FastAPI servindo o build do React, com banco SQLite exclusivo
 * (e2e/.dados/e2e.db, recriado a cada execução) e integrações simuladas (CEP e e-mail).
 * Pré-requisito: `npm run build` no frontend (o script testar_tudo.ps1 já faz isso).
 */
const PORTA = 8010;
const URL_BASE = `http://127.0.0.1:${PORTA}`;
const raiz = path.resolve(import.meta.dirname, "..");
const PASTA_DADOS = path.join(import.meta.dirname, ".dados");

const navegadores = [
  { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  { name: "webkit", use: { ...devices["Desktop Safari"] } },
  { name: "celular", use: { ...devices["Pixel 7"] } },
];

export default defineConfig({
  testDir: "./testes",
  fullyParallel: true,
  // Notebook de 4 núcleos: com 4 navegadores simultâneos + o servidor, o WebKit estoura o tempo
  // de vez em quando. 3 em paralelo mantém a suíte estável sem esconder falhas com repetições.
  workers: 3,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "relatorio" }]],
  globalSetup: "./configuracao-global.ts",
  expect: { timeout: 10_000 },
  timeout: 60_000, // testes que percorrem várias telas com verificação de acessibilidade
  use: {
    baseURL: URL_BASE,
    locale: "pt-BR",
    timezoneId: "America/Sao_Paulo",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    // Faz o login do administrador (com 2FA) uma vez e guarda a sessão para os demais testes.
    {
      name: "preparacao",
      testMatch: /preparacao\.setup\.ts/,
      use: devices["Desktop Chrome"],
    },
    ...navegadores.map((n) => ({ ...n, dependencies: ["preparacao"] })),
  ],
  webServer: {
    command:
      "powershell -NoProfile -ExecutionPolicy Bypass -File iniciar-servidor.ps1",
    cwd: import.meta.dirname,
    url: `${URL_BASE}/api/v1/saude`,
    reuseExistingServer: false,
    timeout: 180_000,
    env: {
      PORTA_E2E: String(PORTA),
      AMBIENTE: "teste",
      DATABASE_URL: `sqlite+aiosqlite:///${path.join(PASTA_DADOS, "e2e.db").replaceAll("\\", "/")}`,
      CAMINHO_FRONTEND_DIST: path.join(raiz, "frontend", "dist"),
      CAMINHO_CHAVE_LOCAL: path.join(PASTA_DADOS, "chave.key"),
      PASTA_EMAILS: path.join(PASTA_DADOS, "emails"),
      PASTA_IMAGENS: path.join(PASTA_DADOS, "imagens"),
      PASTA_COMPROVANTES: path.join(PASTA_DADOS, "comprovantes"),
      PROVEDOR_CEP: "simulado",
      // Gateway de pagamento SIMULADO (bloqueado em produção) para testar o Pix automático.
      GATEWAY_PAGAMENTO: "simulado",
      WEBHOOK_SEGREDO: "segredo-somente-e2e",
      INTERVALO_TAREFAS_SEGUNDOS: "30",
      // Pós-venda (Etapa 6): NF-e e etiquetas SIMULADAS (sem valor fiscal; bloqueadas em produção).
      PASTA_DOCUMENTOS: path.join(PASTA_DADOS, "documentos"),
      PASTA_BACKUPS: path.join(PASTA_DADOS, "backups"),
      PROVEDOR_NFE: "simulado",
      ETIQUETAS_SIMULADAS: "true",
      MELHOR_ENVIO_TOKEN: "",
      URL_PUBLICA: URL_BASE,
      // Vários navegadores rodam em paralelo a partir do mesmo IP.
      LIMITE_CADASTROS_POR_MINUTO: "1000",
      LIMITE_TENTATIVAS_POR_MINUTO: "1000",
      ELICIBELTS_ADMIN_SENHA: "GestaoCorreias2026",
      // Hash de senha leve SÓ nos testes: 4 navegadores fazem login ao mesmo tempo nesta máquina.
      ARGON2_TEMPO: "1",
      ARGON2_MEMORIA_KIB: "8192",
      ARGON2_PARALELISMO: "1",
    },
  },
});
