import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

import { semViolacoesWcag, SESSAO_ADMIN } from "./ajudantes";

/** Etapa 8 — financeiro: conta a pagar do início ao fim e telas acessíveis. */

test.describe("Financeiro", () => {
  test.use({ storageState: SESSAO_ADMIN });

  test("cria conta a pagar, registra o pagamento e cancela", async ({
    page,
  }) => {
    const descricao = `Energia E2E ${randomUUID().slice(0, 6)}`;
    await page.goto("/admin/financeiro");
    await page.getByRole("button", { name: "Novo lançamento" }).click();
    const formulario = page.getByRole("form", { name: "Novo lançamento" });
    await formulario.getByLabel(/^Descrição/).fill(descricao);
    await formulario
      .getByLabel(/^Categoria/)
      .selectOption({ label: "Energia" });
    await formulario.getByLabel(/^Valor/).fill("312,45");
    await formulario.getByRole("button", { name: "Salvar lançamento" }).click();
    await expect(page.getByText("Lançamento criado.")).toBeVisible();

    await page.getByLabel("Buscar").fill(descricao);
    await page.getByRole("button", { name: "Filtrar" }).click();
    const linha = page.getByRole("row").filter({ hasText: descricao });
    await expect(linha).toContainText("R$ 312,45");
    await linha.getByRole("button", { name: /^Pagar/ }).click();
    await page.getByRole("button", { name: "Confirmar" }).click();
    await expect(
      page.getByText(`“${descricao}” marcado como pago.`),
    ).toBeVisible();
    await expect(linha).toContainText("Paga");

    await linha.getByRole("button", { name: /^Cancelar/ }).click();
    await page
      .getByLabel("Motivo do cancelamento")
      .fill("Lançado em duplicidade (E2E)");
    await page.getByRole("button", { name: "Confirmar" }).click();
    await expect(page.getByText(`“${descricao}” cancelado.`)).toBeVisible();
  });

  test("abas do financeiro sem violações WCAG", async ({ page }) => {
    for (const [aba, titulo] of [
      ["contas", "Novo lançamento"],
      ["fluxo", "Atualizar"],
      ["dre", "Ano"],
      ["cadastros", "Salvar configurações"],
    ] as const) {
      await page.goto(`/admin/financeiro?aba=${aba}`);
      await expect(
        page.getByRole("button", { name: titulo }).or(page.getByLabel(titulo)),
      ).toBeVisible();
      await expect(
        page.getByRole("status").filter({ hasText: "Carregando" }),
      ).toHaveCount(0);
      await semViolacoesWcag(page, { pularNoFirefox: true });
    }
  });
});
