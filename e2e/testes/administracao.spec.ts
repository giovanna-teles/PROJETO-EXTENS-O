import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import {
  criarClienteViaApi,
  entrarComoCliente,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 2 — área administrativa: permissões, gestão de clientes e auditoria. */

test.describe("Permissões", () => {
  test("cliente não acessa a área administrativa", async ({
    page,
    request,
  }) => {
    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();

    await page.goto("/admin/clientes");
    await expect(page).toHaveURL("/minha-conta");

    const api = await page.request.get("/api/v1/admin/clientes");
    expect(api.status()).toBe(403);
  });

  test("visitante é levado ao login e volta para a página pedida", async ({
    page,
  }) => {
    await page.goto("/minha-conta/seguranca");
    await expect(page).toHaveURL(/\/entrar\?voltar=/);
  });
});

test.describe("Administrador", () => {
  test.use({ storageState: SESSAO_ADMIN });

  test("busca, bloqueia e desbloqueia um cliente (com auditoria)", async ({
    page,
    browser,
    request,
  }) => {
    const cliente = await criarClienteViaApi(request);

    await page.goto("/admin/clientes");
    await page.getByLabel("Buscar").fill(cliente.email);
    await page.getByRole("button", { name: "Filtrar" }).click();
    await expect(page).toHaveURL(/busca=/);
    await page.getByRole("link", { name: cliente.nome }).click();
    await expect(
      page.getByRole("heading", { name: cliente.nome }),
    ).toBeVisible();

    await page
      .getByLabel("Motivo do bloqueio")
      .fill("Teste automatizado de bloqueio");
    await page.getByRole("button", { name: "Bloquear cliente" }).click();
    await expect(page.getByText("Cliente bloqueado.")).toBeVisible();
    await expect(page.getByText("Bloqueado", { exact: true })).toBeVisible();

    // O cliente bloqueado não consegue entrar (RN-CLI-06).
    const contextoCliente = await browser.newContext();
    const paginaCliente = await contextoCliente.newPage();
    await entrarComoCliente(paginaCliente, cliente.email);
    await expect(paginaCliente.getByRole("alert")).toContainText(
      "Sua conta está bloqueada",
    );
    await contextoCliente.close();

    await page.getByRole("button", { name: "Desbloquear cliente" }).click();
    await expect(page.getByText("Cliente desbloqueado.")).toBeVisible();

    // A ação fica registrada na auditoria.
    await page
      .getByRole("navigation", { name: "Menu administrativo" })
      .getByRole("link", { name: "Auditoria" })
      .click();
    await page.getByLabel(/^Ação/).selectOption("CLIENTE_BLOQUEADO");
    await page.getByRole("button", { name: "Filtrar" }).click();
    await expect(
      page.getByRole("cell", { name: "Cliente bloqueado" }).first(),
    ).toBeVisible();
  });

  test("telas administrativas sem violações WCAG", async ({ page }) => {
    for (const rota of ["/admin", "/admin/clientes", "/admin/auditoria"]) {
      await page.goto(rota);
      await expect(
        page.getByRole("navigation", { name: "Menu administrativo" }),
      ).toBeVisible();
      await expect(
        page.getByRole("status").filter({ hasText: "Carregando" }),
      ).toHaveCount(0);
      const resultado = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      expect(
        resultado.violations,
        `${rota}: ${JSON.stringify(resultado.violations, null, 2)}`,
      ).toEqual([]);
    }
  });
});
