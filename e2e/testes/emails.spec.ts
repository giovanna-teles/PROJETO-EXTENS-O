import { expect, test } from "@playwright/test";

import {
  clientePronto,
  finalizarCom,
  lerUltimoEmail,
  semViolacoesWcag,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 7 — e-mails automáticos saem pela fila e aparecem no painel. */

test.describe("E-mails automáticos", () => {
  test("pedido gera e-mail ao cliente e ao admin, visível em Admin → E-mails", async ({
    page,
    request,
    browser,
  }) => {
    const cliente = await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);

    // EM-03: o cliente recebe o pedido com as instruções para pagar.
    const recebido = await lerUltimoEmail(
      cliente.email,
      /Recebemos seu pedido/,
    );
    expect(recebido.assunto).toContain(numero);
    expect(recebido.texto).toContain("pix-demonstracao@elicibelts.invalid");
    expect(recebido.texto).toContain(`/minha-conta/pedidos/${numero}`);

    // EM-09 fica registrado e acessível ao admin.
    const contexto = await browser.newContext({ storageState: SESSAO_ADMIN });
    const admin = await contexto.newPage();
    await admin.goto("/admin/emails");
    await expect(
      admin.getByRole("heading", { name: "Configuração de envio" }),
    ).toBeVisible();
    const tabela = admin.getByRole("table", { name: "Lista de e-mails" });
    await expect(
      tabela.getByText(`Novo pedido ${numero}`, { exact: false }),
    ).toBeVisible();
    await expect(
      admin.getByRole("status").filter({ hasText: "Carregando" }),
    ).toHaveCount(0);
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await contexto.close();
  });
});
