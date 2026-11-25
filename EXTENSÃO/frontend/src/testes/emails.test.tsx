import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { EmailSaida } from "../servicos/emails";
import { ADMIN_LOGADO, contarChamadas, renderizarApp, simularApi } from "./utilitarios";

/** Etapa 7 — acompanhamento dos e-mails automáticos. */

const ADMIN = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/estoque/alertas": [],
};

const FALHOU: EmailSaida = {
  id: 12, evento: "EM-03", destinatario: "maria@exemplo.com.br",
  assunto: "Recebemos seu pedido ELC-2026-000007 — Elicibelts", pedido_id: 7,
  status: "FALHOU", tentativas: 6, proxima_tentativa_em: null,
  ultimo_erro: "ServicoIndisponivelErro", enviado_em: null, criado_em: "2026-11-11T13:00:00Z",
}; // prettier-ignore

const SITUACAO = {
  provedor: "Arquivo local (dados/emails) — nenhum e-mail sai do computador",
  envio_real: false,
  remetente: "Elicibelts <nao-responda@elicibelts.invalid>",
  falhas: 1,
};

describe("E-mails (admin)", () => {
  it("mostra a configuração, as falhas e reenvia", async () => {
    const api = simularApi({
      ...ADMIN,
      "GET /admin/emails/situacao": SITUACAO,
      "GET /admin/emails": { itens: [FALHOU], total: 1, pagina: 1, tamanho: 20, total_paginas: 1 },
      "POST /admin/emails/12/reenviar": { ...FALHOU, status: "PENDENTE", tentativas: 0 },
    });
    renderizarApp("/admin/emails");
    expect(await screen.findByText(/apenas gravados neste computador/)).toBeInTheDocument();
    expect(screen.getByText(/1 e-mail\(s\) não puderam ser enviados/)).toBeInTheDocument();

    const tabela = await screen.findByRole("table", { name: "Lista de e-mails" });
    expect(within(tabela).getByText(/6 tentativa\(s\)/)).toBeInTheDocument();
    expect(within(tabela).getByRole("link", { name: "ver pedido" })).toHaveAttribute(
      "href",
      "/admin/pedidos/7",
    );
    await userEvent.click(within(tabela).getByRole("button", { name: /Reenviar/ }));
    expect(await screen.findByText("E-mail nº 12 colocado de volta na fila.")).toBeInTheDocument();
    expect(within(tabela).getByText("Na fila")).toBeInTheDocument();
    expect(contarChamadas(api, "/reenviar")).toBe(1);
  });

  it("envia e-mail de teste e o painel avisa sobre falhas", async () => {
    simularApi({
      ...ADMIN,
      "GET /admin/emails/situacao": SITUACAO,
      "GET /admin/emails": { itens: [], total: 0, pagina: 1, tamanho: 20, total_paginas: 1 },
      "POST /admin/emails/teste": { mensagem: "E-mail de teste colocado na fila para admin." },
      "GET /admin/pedidos": { itens: [], total: 0, pagina: 1, tamanho: 20, total_paginas: 1 },
    });
    renderizarApp("/admin/emails");
    await userEvent.click(
      await screen.findByRole("button", { name: "Enviar e-mail de teste para mim" }),
    );
    expect(await screen.findByText(/E-mail de teste colocado na fila/)).toBeInTheDocument();

    renderizarApp("/admin");
    expect(await screen.findByRole("link", { name: "Ver e-mails" })).toHaveAttribute(
      "href",
      "/admin/emails?status=FALHOU",
    );
  });
});
