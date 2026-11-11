import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import {
  criarClienteViaApi,
  entrarComoCliente,
  extrairLink,
  lerUltimoEmail,
  semViolacoesWcag,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 5 — pedidos e pagamentos (RF-CLI-12/13, RF-ADM-08/09). */

/** Cliente com e-mail confirmado, endereço e 1 item no carrinho, já logado em `page`. */
async function clientePronto(page: Page, request: APIRequestContext) {
  const cliente = await criarClienteViaApi(request);
  const email = await lerUltimoEmail(cliente.email, /Confirme seu e-mail/);
  await page.goto(extrairLink(email.texto));
  await expect(page.getByText("E-mail confirmado com sucesso!")).toBeVisible();
  await entrarComoCliente(page, cliente.email);
  await expect(page.getByRole("heading", { name: "Minha conta" })).toBeVisible();

  // Endereço e item via API (mesma sessão do navegador): o foco aqui é o pedido.
  const api = page.request;
  const csrf =
    (await page.context().cookies()).find((c) => c.name === "elicibelts_csrf")
      ?.value ?? "";
  const cabecalhos = { "X-CSRF-Token": csrf };
  const endereco = await api.post("/api/v1/minha-conta/enderecos", {
    headers: cabecalhos,
    data: {
      destinatario: "Cliente E2E", cep: "01310100", logradouro: "Avenida Paulista",
      numero: "1000", bairro: "Bela Vista", cidade: "São Paulo", uf: "SP",
    }, // prettier-ignore
  });
  expect(endereco.ok()).toBeTruthy();
  // Sorteia entre os produtos com folga de estoque: os 4 navegadores compram em paralelo.
  const busca = await api.get(
    "/api/v1/catalogo/produtos?disponivel=1&ordenar=nome&tamanho=50",
  );
  const candidatos = (
    (await busca.json()).itens as { id: number; estoque_disponivel: number }[]
  ).filter((p) => p.estoque_disponivel >= 5);
  expect(candidatos.length).toBeGreaterThan(0);
  const produto = candidatos[Math.floor(Math.random() * candidatos.length)]!;
  const item = await api.put(`/api/v1/carrinho/itens/${produto.id}`, {
    headers: cabecalhos,
    data: { quantidade: 1 },
  });
  expect(item.ok()).toBeTruthy();
  return cliente;
}

async function finalizarCom(page: Page, forma: RegExp): Promise<string> {
  await page.goto("/checkout");
  await page.getByRole("radio", { name: /Econômico/ }).check();
  await page.getByRole("radio", { name: forma }).check();
  await expect(page.getByText(/ficam reservados para você/)).toBeVisible();
  await page.getByRole("button", { name: "Finalizar pedido" }).click();
  await expect(page.getByText("Pedido realizado!")).toBeVisible();
  return page.url().split("/").pop() ?? "";
}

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

    const contextoAdmin = await browser.newContext({ storageState: SESSAO_ADMIN });
    const admin = await contextoAdmin.newPage();
    await admin.goto(`/admin/pedidos?busca=${numero}`);
    await admin.getByRole("link", { name: numero }).click();
    await admin.getByRole("button", { name: "Simular Pix aprovado" }).click();
    await expect(admin.getByText(/Aviso “APROVADO”/)).toBeVisible();
    await contextoAdmin.close();

    // A página do cliente consulta o status sozinha (a cada 10 s).
    await expect(page.getByText("Pagamento aprovado pelo gateway.")).toBeVisible({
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
    await expect(page.getByText("Motivo do cancelamento: Cancelado pelo cliente.")).toBeVisible();

    await page.getByRole("link", { name: "← Meus pedidos" }).click();
    const linha = page.getByRole("listitem").filter({ hasText: numero });
    await expect(linha).toContainText("Cancelado");
  });

  test("outro cliente não consegue abrir o pedido (IDOR)", async ({ page, request, browser }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);

    const intruso = await criarClienteViaApi(request);
    const contexto = await browser.newContext();
    const outra = await contexto.newPage();
    await entrarComoCliente(outra, intruso.email);
    await expect(outra.getByRole("heading", { name: "Minha conta" })).toBeVisible();
    await outra.goto(`/minha-conta/pedidos/${numero}`);
    await expect(outra.getByRole("alert")).toHaveText("Pedido não encontrado.");
    await contexto.close();
  });

  test("páginas de pedido sem violações WCAG", async ({ page, request, browser }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);
    await semViolacoesWcag(page, { pularNoFirefox: true });
    await page.goto("/minha-conta/pedidos");
    await expect(page.getByRole("link", { name: `Pedido ${numero}` })).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });

    const contextoAdmin = await browser.newContext({ storageState: SESSAO_ADMIN });
    const admin = await contextoAdmin.newPage();
    await admin.goto(`/admin/pedidos?busca=${numero}`);
    await expect(admin.getByRole("link", { name: numero })).toBeVisible();
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await admin.getByRole("link", { name: numero }).click();
    await expect(admin.getByRole("heading", { name: `Pedido ${numero}` })).toBeVisible();
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await contextoAdmin.close();
  });
});
