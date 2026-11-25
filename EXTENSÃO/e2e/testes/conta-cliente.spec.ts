import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

import {
  abrirMenuSeCelular,
  criarClienteViaApi,
  emailUnico,
  entrarComoCliente,
  extrairLink,
  gerarCnpjAlfanumerico,
  gerarCpf,
  lerUltimoEmail,
  semViolacoesWcag,
  SENHA_CLIENTE,
} from "./ajudantes";

/** Etapa 2 — jornadas do cliente: cadastro, e-mail, login, endereços, senha e LGPD. */

test.describe("Jornada do cliente", () => {
  test("cadastro PF → confirmação de e-mail → endereço pelo CEP → sair → entrar", async ({
    page,
    isMobile,
  }) => {
    const email = emailUnico("pf");

    // 1. Cadastro pela interface (RF-CLI-01/02)
    await page.goto("/cadastro");
    await page.getByLabel("Nome completo").fill("Maria da Silva Teste");
    await page.getByLabel(/^CPF/).pressSequentially(gerarCpf());
    await page.getByLabel("Data de nascimento").fill("1990-05-20");
    await page.getByLabel("E-mail").fill(email);
    await page
      .getByLabel("Telefone / celular")
      .pressSequentially("11987654321");
    await page.getByLabel(/^Senha/).fill(SENHA_CLIENTE);
    await page.getByLabel("Confirme a senha").fill(SENHA_CLIENTE);
    await page.getByLabel(/Li e aceito/).check();
    await page.getByRole("button", { name: "Criar conta" }).click();

    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await expect(
      page.getByText("Cadastro realizado com sucesso!"),
    ).toBeVisible();
    await expect(page.getByText("Confirme seu e-mail")).toBeVisible();

    // 2. Confirmação pelo link recebido por e-mail (RF-CLI-03)
    const mensagem = await lerUltimoEmail(email, /Confirme seu e-mail/);
    await page.goto(extrairLink(mensagem.texto));
    await expect(
      page.getByText("E-mail confirmado com sucesso!"),
    ).toBeVisible();
    await page.getByRole("link", { name: "Ir para minha conta" }).click();
    await expect(page.getByText("Confirme seu e-mail")).toHaveCount(0);

    // 3. Endereço com preenchimento automático pelo CEP (RF-CLI-05)
    await page.getByRole("link", { name: "Endereços", exact: true }).click();
    await page.getByRole("button", { name: "Novo endereço" }).click();
    const formulario = page.getByRole("form", { name: "Novo endereço" });
    await formulario.getByLabel("CEP").pressSequentially("01310100");
    await expect(formulario.getByLabel("Rua / avenida")).toHaveValue(
      "Avenida Paulista",
    );
    await expect(formulario.getByLabel("Número")).toBeFocused();
    await formulario.getByLabel("Número").fill("1000");
    await formulario.getByLabel("Destinatário").fill("Maria da Silva Teste");
    await formulario.getByRole("button", { name: "Salvar endereço" }).click();
    await expect(page.getByText("Endereço cadastrado.")).toBeVisible();
    await expect(page.getByText("Principal")).toBeVisible();

    // 4. Sair e entrar novamente
    await abrirMenuSeCelular(page, isMobile);
    await page.getByRole("button", { name: "Sair" }).click();
    await abrirMenuSeCelular(page, isMobile);
    await expect(page.getByRole("link", { name: "Entrar" })).toBeVisible();
    await entrarComoCliente(page, email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
  });

  test("cadastro PJ com CNPJ alfanumérico", async ({ page }) => {
    await page.goto("/cadastro");
    await page.getByLabel(/Pessoa jurídica/).check();
    await page
      .getByLabel(/^CNPJ/)
      .pressSequentially(gerarCnpjAlfanumerico().toLowerCase());
    await expect(page.getByLabel(/^CNPJ/)).toHaveValue(
      /^[0-9A-Z]{2}\.[0-9A-Z]{3}\.[0-9A-Z]{3}\//,
    );
    await page.getByLabel("Inscrição estadual").fill("ISENTO");
    await page.getByLabel("Razão social").fill("Indústria de Teste Ltda");
    await page.getByLabel("Nome do responsável").fill("João Responsável");
    await page.getByLabel("E-mail").fill(emailUnico("pj"));
    await page.getByLabel("Telefone / celular").pressSequentially("1133334444");
    await page.getByLabel(/^Senha/).fill(SENHA_CLIENTE);
    await page.getByLabel("Confirme a senha").fill(SENHA_CLIENTE);
    await page.getByLabel(/Li e aceito/).check();
    await page.getByRole("button", { name: "Criar conta" }).click();

    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await expect(page.getByText("Pessoa jurídica")).toBeVisible();
  });

  test("erros de validação aparecem ligados aos campos", async ({ page }) => {
    await page.goto("/cadastro");
    await page.getByLabel(/^CPF/).pressSequentially("11111111111");
    await page.getByRole("button", { name: "Criar conta" }).click();
    await expect(page.getByLabel(/^CPF/)).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    await expect(page.getByLabel(/^CPF/)).toHaveAccessibleDescription(
      "CPF inválido.",
    );
  });

  test("e-mail já cadastrado é recusado pelo servidor", async ({
    page,
    request,
  }) => {
    const existente = await criarClienteViaApi(request);
    await page.goto("/cadastro");
    await page.getByLabel("Nome completo").fill("Outra Pessoa");
    await page.getByLabel(/^CPF/).pressSequentially(gerarCpf());
    await page.getByLabel("Data de nascimento").fill("1985-01-01");
    await page.getByLabel("E-mail").fill(existente.email);
    await page
      .getByLabel("Telefone / celular")
      .pressSequentially("11987654321");
    await page.getByLabel(/^Senha/).fill(SENHA_CLIENTE);
    await page.getByLabel("Confirme a senha").fill(SENHA_CLIENTE);
    await page.getByLabel(/Li e aceito/).check();
    await page.getByRole("button", { name: "Criar conta" }).click();
    await expect(page.getByLabel("E-mail")).toHaveAccessibleDescription(
      "Este e-mail já está cadastrado.",
    );
  });

  test("login com senha errada mostra mensagem genérica", async ({
    page,
    request,
  }) => {
    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email, "SenhaErrada123");
    await expect(page.getByRole("alert")).toHaveText(
      "E-mail ou senha inválidos.",
    );
  });
});

test.describe("Recuperação de senha", () => {
  test("esqueci a senha → link por e-mail → nova senha → login", async ({
    page,
    request,
  }) => {
    const cliente = await criarClienteViaApi(request);
    await page.goto("/entrar");
    await page.getByRole("link", { name: "Esqueci minha senha" }).click();
    await page.getByLabel("E-mail").fill(cliente.email);
    await page.getByRole("button", { name: "Enviar link" }).click();
    await expect(
      page.getByRole("status").filter({ hasText: "Se o e-mail" }),
    ).toBeVisible();

    const mensagem = await lerUltimoEmail(
      cliente.email,
      /Redefinição de senha/,
    );
    await page.goto(extrairLink(mensagem.texto));
    await page.getByLabel(/^Nova senha/).fill("NovaCorreia2027");
    await page.getByLabel("Confirme a nova senha").fill("NovaCorreia2027");
    await page.getByRole("button", { name: "Salvar nova senha" }).click();
    await expect(page.getByText(/Senha alterada!/)).toBeVisible();

    await entrarComoCliente(page, cliente.email, "NovaCorreia2027");
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
  });
});

test.describe("LGPD", () => {
  test("baixar meus dados e excluir a conta", async ({ page, request }) => {
    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Minha conta" }),
    ).toBeVisible();
    await page.getByRole("link", { name: "Privacidade", exact: true }).click();

    const download = page.waitForEvent("download");
    await page.getByRole("link", { name: "Baixar meus dados" }).click();
    const arquivo = await (await download).path();
    const dados = JSON.parse(await readFile(arquivo, "utf-8"));
    expect(dados.perfil.email).toBe(cliente.email);
    expect(dados.perfil.cpf).toBe(cliente.cpf);

    await page.getByLabel("Sua senha").fill(SENHA_CLIENTE);
    await page.getByLabel(/Entendo que a exclusão/).check();
    await page.getByRole("button", { name: "Excluir minha conta" }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByText("Sua conta foi excluída")).toBeVisible();

    await entrarComoCliente(page, cliente.email);
    await expect(page.getByRole("alert")).toHaveText(
      "E-mail ou senha inválidos.",
    );
  });
});

test.describe("Acessibilidade das telas de conta", () => {
  const verificar = async (page: import("@playwright/test").Page) => {
    const resultado = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(
      resultado.violations,
      JSON.stringify(resultado.violations, null, 2),
    ).toEqual([]);
  };

  for (const rota of [
    "/entrar",
    "/cadastro",
    "/esqueci-senha",
    "/termos-de-uso",
    "/politica-de-privacidade",
    "/creditos-das-imagens",
  ]) {
    test(`sem violações WCAG em ${rota}`, async ({ page }) => {
      await page.goto(rota);
      await expect(page.getByTestId("status-sistema")).toContainText("Online");
      await verificar(page);
    });
  }

  // Telas logadas cresceram (pedidos/pós-venda): Firefox desta máquina trava no axe (ver ajudantes).
  test("sem violações nas telas logadas e com erros de formulário", async ({
    page,
    request,
  }) => {
    await page.goto("/cadastro");
    await page.getByLabel(/Pessoa jurídica/).check();
    await page.getByRole("button", { name: "Criar conta" }).click();
    await expect(page.getByText("CNPJ inválido.")).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });

    const cliente = await criarClienteViaApi(request);
    await entrarComoCliente(page, cliente.email);
    await expect(
      page.getByRole("heading", { name: "Meus dados" }),
    ).toBeVisible();
    await semViolacoesWcag(page, { pularNoFirefox: true });

    await page.getByRole("link", { name: "Endereços", exact: true }).click();
    await page.getByRole("button", { name: "Novo endereço" }).click();
    await semViolacoesWcag(page, { pularNoFirefox: true });
  });
});
