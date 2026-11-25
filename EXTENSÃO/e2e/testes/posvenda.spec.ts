import type { Browser, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import {
  clientePronto,
  finalizarCom,
  semViolacoesWcag,
  SESSAO_ADMIN,
} from "./ajudantes";

/** Etapa 6 — NF-e, envio, cancelamento com estorno e devolução (RF-CLI-14, RF-ADM-10..12). */

const COMPROVANTE_PIX = {
  name: "pix-estorno.pdf",
  mimeType: "application/pdf",
  buffer: Buffer.from("%PDF-1.4\n% comprovante de estorno E2E\n"),
};

/** Abre o pedido no admin (nova aba logada) e confirma o pagamento manual. */
async function adminComPedidoPago(browser: Browser, numero: string) {
  const contexto = await browser.newContext({ storageState: SESSAO_ADMIN });
  const admin = await contexto.newPage();
  await admin.goto(`/admin/pedidos?busca=${numero}`);
  await admin.getByRole("link", { name: numero }).click();
  await admin.getByRole("button", { name: "Confirmar pagamento" }).click();
  await admin
    .getByRole("button", { name: "Confirmar pagamento recebido" })
    .click();
  await expect(admin.getByText("Pedido agora está “Pago”.")).toBeVisible();
  return { contexto, admin };
}

async function mudarStatus(
  admin: Page,
  abrir: string,
  confirmar: string,
  novo: string,
) {
  await admin.getByRole("button", { name: abrir }).click();
  await admin.getByRole("button", { name: confirmar }).click();
  await expect(admin.getByText(`Pedido agora está “${novo}”.`)).toBeVisible();
}

test.describe("Pós-venda", () => {
  test("NF-e, etiqueta, envio, entrega e devolução com estorno", async ({
    page,
    request,
    browser,
  }) => {
    test.setTimeout(150_000);
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Pix \(chave\)/);
    const { contexto, admin } = await adminComPedidoPago(browser, numero);

    // Separação → NF-e (simulada) → etiqueta (simulada) → enviado → entregue
    await mudarStatus(
      admin,
      "Iniciar separação",
      "Mover para “Em separação”",
      "Em separação",
    );
    await admin.getByRole("button", { name: "Emitir NF-e (simulada)" }).click();
    await expect(admin.getByText("NF-e emitida.")).toBeVisible();
    await expect(
      admin.getByText(/SIMULADA \(sem valor fiscal\)/),
    ).toBeVisible();
    await admin
      .getByRole("button", { name: "Gerar etiqueta (simulada)" })
      .click();
    await expect(admin.getByText("Etiqueta gerada.")).toBeVisible();
    const etiqueta = await admin.request.get(
      (await admin
        .getByRole("link", { name: "Baixar etiqueta (PDF)" })
        .getAttribute("href")) ?? "",
    );
    expect((await etiqueta.body()).subarray(0, 5).toString()).toBe("%PDF-");
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await mudarStatus(
      admin,
      "Marcar como enviado",
      "Confirmar envio",
      "Enviado",
    );
    await mudarStatus(
      admin,
      "Confirmar entrega",
      "Confirmar que o cliente recebeu",
      "Entregue",
    );

    // Cliente: rastreio, DANFE e solicitação de devolução (arrependimento)
    await page.reload();
    await expect(page.getByText(/^SM\d{9}BR$/)).toBeVisible();
    const danfe = await page.request.get(
      (await page
        .getByRole("link", { name: "Baixar DANFE (PDF)" })
        .getAttribute("href")) ?? "",
    );
    expect(danfe.headers()["content-type"]).toContain("application/pdf");
    await page.getByRole("button", { name: "Solicitar devolução" }).click();
    const formulario = page.getByRole("form", { name: "Solicitar devolução" });
    await formulario.getByLabel(/\(até 1\)/).fill("1");
    await formulario
      .getByLabel(/Conte o que aconteceu/)
      .fill("Comprei o modelo errado (E2E).");
    await formulario.getByLabel(/Chave Pix/).fill("cliente.e2e@exemplo.com.br");
    await semViolacoesWcag(page, { pularNoFirefox: true });
    await formulario
      .getByRole("button", { name: "Enviar solicitação" })
      .click();
    await expect(
      page.getByText(/Recebemos sua solicitação de devolução nº \d+/),
    ).toBeVisible();

    // Admin: aprova (instruções), recebe o produto e registra o estorno → pedido devolvido
    await admin.reload();
    await admin.getByRole("button", { name: "Aprovar devolução" }).click();
    await admin
      .getByLabel(/Instruções para o cliente/)
      .fill("Poste nos Correios com o código de autorização 123456 (E2E).");
    await admin.getByRole("button", { name: "Aprovar", exact: true }).click();
    await expect(admin.getByText(/Devolução aprovada/)).toBeVisible();
    await admin
      .getByRole("button", { name: "Registrar recebimento do produto" })
      .click();
    await admin.getByRole("button", { name: "Confirmar recebimento" }).click();
    await expect(admin.getByText(/Recebimento registrado/)).toBeVisible();
    await expect(admin.getByText("cliente.e2e@exemplo.com.br")).toBeVisible();
    await admin
      .getByLabel("Comprovante do Pix feito ao cliente")
      .setInputFiles(COMPROVANTE_PIX);
    await admin
      .getByRole("button", { name: "Registrar estorno feito" })
      .click();
    await expect(admin.getByText("Estorno registrado.")).toBeVisible();
    await expect(
      admin.getByRole("heading", { name: `Pedido ${numero}` }),
    ).toBeVisible();
    await expect(
      admin.getByText("Devolvido", { exact: true }).first(),
    ).toBeVisible();
    await contexto.close();

    // Cliente acompanha a conclusão e vê o comprovante do estorno
    await page.reload();
    await expect(page.getByText(/Concluída \(estornada\)/)).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Ver comprovante do estorno" }),
    ).toBeVisible();
  });

  test("cliente cancela pedido já pago informando a chave Pix", async ({
    page,
    request,
    browser,
  }) => {
    await clientePronto(page, request);
    const numero = await finalizarCom(page, /Transferência bancária/);
    const { contexto } = await adminComPedidoPago(browser, numero);
    await contexto.close();

    await page.reload();
    await page.getByRole("button", { name: "Cancelar pedido" }).click();
    await expect(page.getByText(/O pedido já foi pago/)).toBeVisible();
    await page.getByRole("button", { name: "Sim, cancelar pedido" }).click();
    await expect(page.getByRole("alert")).toContainText("Informe a chave Pix");
    await page
      .getByLabel(/Chave Pix para receber o estorno/)
      .fill("+5511987654321");
    await page.getByRole("button", { name: "Sim, cancelar pedido" }).click();
    await expect(
      page.getByText("Motivo do cancelamento: Cancelado pelo cliente."),
    ).toBeVisible();
    await expect(page.getByText(/em andamento/)).toBeVisible();
    await expect(
      page.getByText("A loja fará o Pix para a chave informada.", {
        exact: true,
      }),
    ).toBeVisible();
  });

  test("página de trocas e telas de pós-venda sem violações WCAG", async ({
    page,
    browser,
  }) => {
    await page.goto("/trocas-e-devolucoes");
    await expect(
      page.getByRole("heading", { name: "Trocas, devoluções e contato" }),
    ).toBeVisible();
    await expect(page.getByText(/7 dias corridos/)).toBeVisible();
    await semViolacoesWcag(page);

    const contexto = await browser.newContext({ storageState: SESSAO_ADMIN });
    const admin = await contexto.newPage();
    await admin.goto("/admin/pos-venda");
    await expect(
      admin.getByRole("heading", { name: "Estornos a fazer" }),
    ).toBeVisible();
    await expect(
      admin.getByRole("status").filter({ hasText: "Carregando" }),
    ).toHaveCount(0);
    await semViolacoesWcag(admin, { pularNoFirefox: true });
    await contexto.close();
  });
});
