import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

import { semViolacoesWcag, SESSAO_ADMIN } from "./ajudantes";

/** Etapa 9 — dashboard, relatórios (download real) e planilha de produtos. */

test.describe("Relatórios e dashboard", () => {
  test.use({ storageState: SESSAO_ADMIN });

  test("dashboard com indicadores e gráfico acessível", async ({ page }) => {
    await page.goto("/admin");
    await expect(page.getByText("Vendas no mês")).toBeVisible();
    const grafico = page.getByRole("img", { name: /Faturamento por mês/ });
    await expect(grafico).toBeVisible();
    await page.getByRole("button", { name: "Ver como tabela" }).click();
    await expect(
      page.getByRole("table", { name: /Faturamento por mês/ }),
    ).toBeVisible();
    await expect(
      page.getByRole("status").filter({ hasText: "Carregando" }),
    ).toHaveCount(0);
    await semViolacoesWcag(page, { pularNoFirefox: true });
  });

  test("gera relatório e baixa Excel, CSV e PDF", async ({ page }) => {
    await page.goto("/admin/relatorios?codigo=REL-05");
    await expect(page.getByRole("table", { name: "Posição de estoque e valorização" }))
      .toBeVisible(); // prettier-ignore
    for (const [rotulo, extensao] of [
      ["Baixar Excel", ".xlsx"],
      ["Baixar CSV", ".csv"],
      ["Baixar PDF", ".pdf"],
    ] as const) {
      const download = page.waitForEvent("download");
      await page.getByRole("link", { name: rotulo }).click();
      expect((await download).suggestedFilename()).toBe(`REL-05${extensao}`);
    }
    await semViolacoesWcag(page, { pularNoFirefox: true });
  });

  test("planilha de produtos: exporta e confere a prévia da reimportação", async ({
    page,
  }) => {
    await page.goto("/admin/relatorios");
    const download = page.waitForEvent("download");
    await page.getByRole("link", { name: "Exportar produtos (CSV)" }).click();
    const conteudo = await readFile(await (await download).path());
    await page.getByLabel(/Planilha para importar/).setInputFiles({
      name: "produtos.csv",
      mimeType: "text/csv",
      buffer: conteudo,
    });
    await page
      .getByRole("button", { name: "Conferir planilha (prévia)" })
      .click();
    await expect(
      page.getByText(/Prévia ok: 0 produto\(s\) novo\(s\)/),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: /^Gravar \d+ produto/ }),
    ).toBeVisible();
  });

  test("backup: gera pela tela e lista, sem violações WCAG", async ({
    page,
  }) => {
    await page.goto("/admin/backup");
    await page.getByRole("button", { name: "Fazer backup agora" }).click();
    await expect(
      page.getByText(/Backup gerado: elicibelts-\d{8}-\d{6}\.zip/),
    ).toBeVisible();
    await expect(
      page.getByRole("table", { name: "Backups existentes" }),
    ).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });
  });
});
