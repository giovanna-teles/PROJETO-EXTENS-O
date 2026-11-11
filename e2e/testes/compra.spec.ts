import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

import {
  abrirMenuSeCelular,
  criarClienteViaApi,
  entrarComoCliente,
  extrairLink,
  lerUltimoEmail,
  semViolacoesWcag,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 4 — carrinho, cupom, frete e checkout (RF-CLI-08..11). */

/** Abre o primeiro produto com estoque do catálogo e devolve o nome. */
async function abrirProdutoComEstoque(page: Page): Promise<string> {
  await page.goto("/catalogo?disponivel=1&ordenar=nome");
  const primeiro = page.getByRole("article").first();
  const nome = await primeiro.getByRole("heading").innerText();
  await primeiro.getByRole("link").click();
  await expect(
    page.getByRole("heading", { name: nome, level: 1 }),
  ).toBeVisible();
  return nome;
}

async function cadastrarEnderecoPeloCep(page: Page) {
  await page.goto("/minha-conta/enderecos");
  await page.getByRole("button", { name: "Novo endereço" }).click();
  const formulario = page.getByRole("form", { name: "Novo endereço" });
  await formulario.getByLabel(/^CEP/).pressSequentially("01310100");
  await expect(formulario.getByLabel(/^Rua/)).toHaveValue("Avenida Paulista");
  await formulario.getByLabel(/^Número/).fill("1000");
  await formulario.getByLabel(/^Destinatário/).fill("Cliente E2E");
  await formulario.getByRole("button", { name: "Salvar endereço" }).click();
  await expect(page.getByText("Endereço cadastrado.")).toBeVisible();
}

test.describe("Jornada de compra", () => {
  test("visitante monta o carrinho, simula frete, entra e chega à revisão do pedido", async ({
    page,
    request,
    isMobile,
  }) => {
    const cliente = await criarClienteViaApi(request);

    // 1. Visitante adiciona ao carrinho (guardado no navegador)
    const nome = await abrirProdutoComEstoque(page);
    await page.getByLabel("Quantidade").fill("2");
    await page.getByRole("button", { name: "Adicionar ao carrinho" }).click();
    await expect(
      page.getByText("2 unidade(s) adicionada(s) ao carrinho."),
    ).toBeVisible();

    // 2. Simulação de frete pelo CEP (RF-CLI-08)
    await page.getByLabel("CEP de entrega").fill("01310-100");
    await page.getByRole("button", { name: "Calcular" }).click();
    await expect(
      page.getByRole("list", { name: "Opções de entrega" }),
    ).toContainText("Econômico");

    // 3. Carrinho
    await abrirMenuSeCelular(page, isMobile);
    await page.getByRole("link", { name: /Carrinho 2 itens/ }).click();
    await expect(page.getByRole("link", { name: nome })).toBeVisible();
    await page
      .getByRole("button", { name: "Continuar para a entrega" })
      .click();

    // 4. Login: o carrinho do navegador é unido ao da conta
    await expect(page).toHaveURL(/\/entrar\?voltar=%2Fcheckout/);
    await page.getByLabel("E-mail").fill(cliente.email);
    await page.getByLabel("Senha").fill("CorreiaForte2026");
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(
      page.getByRole("heading", { name: "Finalizar compra" }),
    ).toBeVisible();
    await expect(page.getByText(`2 × ${nome}`)).toBeVisible();
    // RN-CLI-04: sem e-mail confirmado não dá para comprar
    await expect(
      page.getByText(/Confirme seu e-mail para poder comprar/),
    ).toBeVisible();

    // 5. Confirma o e-mail e cadastra o endereço
    const email = await lerUltimoEmail(cliente.email, /Confirme seu e-mail/);
    await page.goto(extrairLink(email.texto));
    await expect(
      page.getByText("E-mail confirmado com sucesso!"),
    ).toBeVisible();
    await cadastrarEnderecoPeloCep(page);

    // 6. Checkout: escolhe a entrega e confere o total
    await page.goto("/checkout");
    await expect(page.getByText("Escolha a forma de entrega.")).toBeVisible();
    await page.getByRole("radio", { name: /Econômico/ }).check();
    await expect(page.getByText(/Tudo certo!/)).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Ir para o pagamento" }),
    ).toBeDisabled();
  });

  test("não deixa adicionar mais que o estoque", async ({ page }) => {
    await abrirProdutoComEstoque(page);
    const texto = await page.locator("#disponivel-produto").innerText();
    const maximo = Number(texto.match(/\d+/)?.[0]);
    await page.getByLabel("Quantidade").fill(String(maximo + 1));
    await page.getByRole("button", { name: "Adicionar ao carrinho" }).click();
    await expect(page.getByRole("alert")).toContainText(`no máximo ${maximo}`);
  });
});

test.describe("Cupom", () => {
  test("admin cria cupom e o cliente aplica no carrinho", async ({
    browser,
    request,
  }) => {
    const codigo = `E2E${randomUUID().slice(0, 6).toUpperCase()}`;

    const admin = await browser.newContext({ storageState: SESSAO_ADMIN });
    const paginaAdmin = await admin.newPage();
    await paginaAdmin.goto("/admin/cupons");
    await paginaAdmin.getByRole("button", { name: "Novo cupom" }).click();
    await paginaAdmin.getByLabel(/^Código/).fill(codigo);
    await paginaAdmin.getByLabel(/^Desconto \(%\)/).fill("10");
    await paginaAdmin.getByRole("button", { name: "Salvar cupom" }).click();
    await expect(paginaAdmin.getByText(`Cupom ${codigo} salvo.`)).toBeVisible();
    await admin.close();

    const cliente = await criarClienteViaApi(request);
    const contexto = await browser.newContext();
    const page = await contexto.newPage();
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await abrirProdutoComEstoque(page);
    await page.getByRole("button", { name: "Adicionar ao carrinho" }).click();
    await expect(page.getByText(/adicionada\(s\) ao carrinho/)).toBeVisible();
    await page.goto("/carrinho");
    await page.getByLabel("Cupom de desconto").fill(codigo);
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(
      page.getByText(`${codigo} aplicado`, { exact: false }),
    ).toBeVisible();
    await expect(page.getByText(`Cupom ${codigo}`, { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Remover cupom" }).click();
    await expect(page.getByLabel("Cupom de desconto")).toBeVisible();
    await contexto.close();
  });

  test("cupom inexistente mostra erro no campo", async ({ page, request }) => {
    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await abrirProdutoComEstoque(page);
    await page.getByRole("button", { name: "Adicionar ao carrinho" }).click();
    await page.goto("/carrinho");
    await page.getByLabel("Cupom de desconto").fill("NAOEXISTE");
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(
      page.getByLabel("Cupom de desconto"),
    ).toHaveAccessibleDescription("Cupom inválido.");
  });
});

test.describe("Acessibilidade", () => {
  test("carrinho e checkout sem violações WCAG", async ({ page, request }) => {
    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await abrirProdutoComEstoque(page);
    await semViolacoesWcag(page, { pularNoFirefox: true });
    await page.getByRole("button", { name: "Adicionar ao carrinho" }).click();
    await page.goto("/carrinho");
    await expect(page.getByRole("heading", { name: "Resumo" })).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });
    await page.goto("/checkout");
    await expect(
      page.getByRole("heading", { name: "Resumo do pedido" }),
    ).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });
  });

  test.describe("admin", () => {
    test.use({ storageState: SESSAO_ADMIN });
    test("cupons e configurações sem violações WCAG", async ({ page }) => {
      for (const rota of ["/admin/cupons", "/admin/configuracoes"]) {
        await page.goto(rota);
        await expect(
          page.getByRole("navigation", { name: "Menu administrativo" }),
        ).toBeVisible();
        await expect(
          page.getByRole("status").filter({ hasText: "Carregando" }),
        ).toHaveCount(0);
        await semViolacoesWcag(page, { pularNoFirefox: true });
      }
    });
  });
});
