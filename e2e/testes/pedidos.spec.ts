import { expect, test } from "@playwright/test";

import {
  clientePronto,
  criarClienteViaApi,
  entrarComoCliente,
  finalizarCom,
  semViolacoesWcag,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 5 — pedidos e pagamentos (RF-CLI-12/13, RF-ADM-08/09). */

test.describe("Pedidos", () => {
  test("Pix automático: código copia e cola e confirmação pelo gateway (simulado)", async ({
    page,
    request,
    browser,
  }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /^Pix (?!\(chave\))/);
    await expect(page.getByText("Pix copia e cola")).toBeVisible();
    await expect(page.getByText(/SIMULADO/)).toBeVisible();
    // Sem envio de comprovante no Pix automático
    await expect(page.getByLabel(/Envie o comprovante/)).toHaveCount(0);

    const contextoAdmin = await browser.newContext({
      storageState: SESSAO_ADMIN,
    });
    const admin = await contextoAdmin.newPage();
    await admin.goto(`/admin/pedidos?busca=${numero}`);
    await admin.getByRole("link", { name: numero }).click();
    await admin.getByRole("button", { name: "Simular Pix aprovado" }).click();
    await expect(admin.getByText(/Aviso “APROVADO”/)).toBeVisible();
    await contextoAdmin.close();

    // A página do cliente consulta o status sozinha (a cada 10 s).
    await expect(
      page.getByText("Pagamento aprovado pelo gateway."),
    ).toBeVisible({
      timeout: 20_000,
    });
  });

  test("cliente cancela pedido não pago e ele aparece na lista como cancelado", async ({
    page,
    request,
  }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Transferência bancária/);
    await expect(page.getByText(/DEMONSTRAÇÃO — Banco 000/)).toBeVisible();

    await page.getByRole("button", { name: "Cancelar pedido" }).click();
    await page.getByRole("button", { name: "Sim, cancelar pedido" }).click();
    await expect(
      page.getByText("Motivo do cancelamento: Cancelado pelo cliente."),
    ).toBeVisible();

    await page.getByRole("link", { name: "← Meus pedidos" }).click();
    const linha = page.getByRole("listitem").filter({ hasText: numero });
    await expect(linha).toContainText("Cancelado");
  });

  test("outro cliente não consegue abrir o pedido (IDOR)", async ({
    page,
    request,
    browser,
  }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);

    const intruso = await criarClienteViaApi(request);
    const contexto = await browser.newContext();
    const outra = await contexto.newPage();
    await entrarComoCliente(outra, intruso.email);
    await expect(
      outra.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await outra.goto(`/minha-conta/pedidos/${numero}`);
    await expect(outra.getByRole("alert")).toHaveText("Pedido não encontrado.");
    await contexto.close();
  });

  test("páginas de pedido sem violações WCAG", async ({
    page,
    request,
    browser,
  }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);
    await semViolacoesWcag(page, { pularNoFirefox: true });
    await page.goto("/minha-conta/pedidos");
    await expect(
      page.getByRole("link", { name: `Pedido ${numero}` }),
    ).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });

    const contextoAdmin = await browser.newContext({
      storageState: SESSAO_ADMIN,
    });
    const admin = await contextoAdmin.newPage();
    await admin.goto(`/admin/pedidos?busca=${numero}`);
    await expect(admin.getByRole("link", { name: numero })).toBeVisible();
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await admin.getByRole("link", { name: numero }).click();
    await expect(
      admin.getByRole("heading", { name: `Pedido ${numero}` }),
    ).toBeVisible();
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await contextoAdmin.close();
  });
});
