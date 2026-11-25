import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { ConfiguracoesPagamento } from "../servicos/pedidos";
import { PEDIDO_ADMIN_EXEMPLO, PEDIDO_EXEMPLO } from "./dadosPedidos";
import {
  ADMIN_LOGADO,
  CLIENTE_LOGADO,
  contarChamadas,
  corpoEnviado,
  renderizarApp,
  resposta,
  simularApi,
} from "./utilitarios";

const CLIENTE = { "GET /auth/sessao": { usuario: CLIENTE_LOGADO }, "GET /carrinho": null };
const ADMIN = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/estoque/alertas": [],
};
const PAGINA_VAZIA = { itens: [], total: 0, pagina: 1, tamanho: 20, total_paginas: 1 };

describe("Meus pedidos (cliente)", () => {
  it("lista os pedidos com status e total", async () => {
    simularApi({
      ...CLIENTE,
      "GET /pedidos": {
        ...PAGINA_VAZIA,
        total: 1,
        itens: [
          {
            numero: "ELC-2026-000007", status: "PAGO", status_nome: "Pago",
            criado_em: "2026-11-11T13:00:00Z", total_centavos: 7200, quantidade_itens: 2,
            forma_pagamento: "PIX_MANUAL", pagamento_status: "APROVADO",
          },
        ],
      },
    }); // prettier-ignore
    renderizarApp("/minha-conta/pedidos");
    const link = await screen.findByRole("link", { name: "Pedido ELC-2026-000007" });
    expect(link).toHaveAttribute("href", "/minha-conta/pedidos/ELC-2026-000007");
    expect(screen.getByText("R$ 72,00")).toBeInTheDocument();
    expect(screen.getByText("Pago")).toBeInTheDocument();
  });

  it("lista vazia convida a comprar", async () => {
    simularApi({ ...CLIENTE, "GET /pedidos": PAGINA_VAZIA });
    renderizarApp("/minha-conta/pedidos");
    expect(await screen.findByText(/ainda não fez nenhum pedido/)).toBeInTheDocument();
  });

  it("mostra instruções do Pix e envia o comprovante", async () => {
    const api = simularApi({
      ...CLIENTE,
      "GET /pedidos/ELC-2026-000007": PEDIDO_EXEMPLO,
      "POST /pedidos/ELC-2026-000007/comprovante": {
        ...PEDIDO_EXEMPLO,
        pagamento: {
          ...PEDIDO_EXEMPLO.pagamento,
          status: "EM_ANALISE",
          comprovante_enviado: true,
          comprovante_enviado_em: "2026-11-11T13:10:00Z",
        },
      },
    });
    renderizarApp("/minha-conta/pedidos/ELC-2026-000007");
    expect(await screen.findByText("financeiro@elicibelts.com.br")).toBeInTheDocument();
    expect(screen.getByText("Titular: Elicibelts Ltda")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copiar chave Pix" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Enviar comprovante" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Escolha o arquivo");

    const arquivo = new File(["%PDF-1.4"], "comprovante.pdf", { type: "application/pdf" });
    await userEvent.upload(screen.getByLabelText(/Envie o comprovante/), arquivo);
    await userEvent.click(screen.getByRole("button", { name: "Enviar comprovante" }));
    expect(await screen.findByText(/Comprovante enviado!/)).toBeInTheDocument();
    expect(screen.getByText(/Recebemos seu comprovante/)).toBeInTheDocument();
    expect(contarChamadas(api, "/comprovante")).toBe(1);
  });

  it("recusa comprovante maior que 5 MB sem enviar", async () => {
    const api = simularApi({ ...CLIENTE, "GET /pedidos/ELC-2026-000007": PEDIDO_EXEMPLO });
    renderizarApp("/minha-conta/pedidos/ELC-2026-000007");
    const grande = new File([new Uint8Array(5 * 1024 * 1024 + 1)], "c.pdf", {
      type: "application/pdf",
    });
    await userEvent.upload(await screen.findByLabelText(/Envie o comprovante/), grande);
    await userEvent.click(screen.getByRole("button", { name: "Enviar comprovante" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("5 MB");
    expect(contarChamadas(api, "/comprovante")).toBe(0);
  });

  it("cancela o pedido após confirmação", async () => {
    simularApi({
      ...CLIENTE,
      "GET /pedidos/ELC-2026-000007": PEDIDO_EXEMPLO,
      "POST /pedidos/ELC-2026-000007/cancelar": {
        ...PEDIDO_EXEMPLO,
        status: "CANCELADO",
        status_nome: "Cancelado",
        motivo_cancelamento: "Cancelado pelo cliente.",
        pode_cancelar: false,
        pode_enviar_comprovante: false,
      },
    });
    renderizarApp("/minha-conta/pedidos/ELC-2026-000007");
    await userEvent.click(await screen.findByRole("button", { name: "Cancelar pedido" }));
    await userEvent.click(screen.getByRole("button", { name: "Sim, cancelar pedido" }));
    expect(await screen.findByText(/Motivo do cancelamento/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancelar pedido" })).not.toBeInTheDocument();
  });

  it("pedido de outra pessoa ou inexistente mostra erro", async () => {
    simularApi({
      ...CLIENTE,
      "GET /pedidos/ELC-2026-999999": () =>
        resposta(404, { erro: { codigo: "NAO_ENCONTRADO", mensagem: "Pedido não encontrado." } }),
    });
    renderizarApp("/minha-conta/pedidos/ELC-2026-999999");
    expect(await screen.findByRole("alert")).toHaveTextContent("Pedido não encontrado.");
  });
});

describe("Pedidos (admin)", () => {
  it("filtra pedidos com comprovante em análise", async () => {
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos": {
        ...PAGINA_VAZIA,
        total: 1,
        itens: [
          {
            id: 7, numero: "ELC-2026-000007", status: "AGUARDANDO_PAGAMENTO",
            status_nome: "Aguardando pagamento", criado_em: "2026-11-11T13:00:00Z",
            total_centavos: 7200, quantidade_itens: 2, forma_pagamento: "PIX_MANUAL",
            pagamento_status: "EM_ANALISE", cliente_nome: "Maria da Silva",
            cliente_email: "maria@exemplo.com.br",
          },
        ],
      },
    }); // prettier-ignore
    renderizarApp("/admin/pedidos");
    const tabela = await screen.findByRole("table", { name: "Lista de pedidos" });
    expect(within(tabela).getByText("Comprovante em análise")).toBeInTheDocument();

    await userEvent.click(screen.getByLabelText(/comprovante aguardando conferência/));
    await userEvent.click(screen.getByRole("button", { name: "Filtrar" }));
    await waitFor(() => {
      const urls = (api.mock.calls as [string][]).map(([url]) => url);
      expect(urls.some((u) => u.includes("pagamento_em_analise=true"))).toBe(true);
    });
  });

  it("confirma o pagamento manual", async () => {
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": PEDIDO_ADMIN_EXEMPLO,
      "POST /admin/pedidos/7/confirmar-pagamento": {
        ...PEDIDO_ADMIN_EXEMPLO,
        status: "PAGO",
        status_nome: "Pago",
        proximos_status: ["CANCELADO", "EM_SEPARACAO"],
      },
      "POST /admin/pedidos/7/status": {
        ...PEDIDO_ADMIN_EXEMPLO,
        status: "EM_SEPARACAO",
        status_nome: "Em separação",
        proximos_status: ["CANCELADO", "ENVIADO"],
      },
    });
    renderizarApp("/admin/pedidos/7");
    expect(await screen.findByText("CPF: 529.982.247-25")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirmar pagamento" }));
    await userEvent.type(screen.getByLabelText(/Observação \(opcional/), "Conferido no extrato");
    await userEvent.click(screen.getByRole("button", { name: "Confirmar pagamento recebido" }));
    expect(await screen.findByText("Pedido agora está “Pago”.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/confirmar-pagamento")).toEqual({
      observacao: "Conferido no extrato",
    });
    await userEvent.click(screen.getByRole("button", { name: "Iniciar separação" }));
    await userEvent.click(screen.getByRole("button", { name: "Mover para “Em separação”" }));
    // Etapa 6: em separação, o próximo passo é o envio (exige NF-e e rastreio).
    expect(await screen.findByText("Pedido agora está “Em separação”.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Marcar como enviado" })).toBeInTheDocument();
  });

  it("exige motivo para cancelar", async () => {
    const api = simularApi({ ...ADMIN, "GET /admin/pedidos/7": PEDIDO_ADMIN_EXEMPLO });
    renderizarApp("/admin/pedidos/7");
    await userEvent.click(await screen.findByRole("button", { name: "Cancelar pedido" }));
    // O botão que abriu o formulário some; o de confirmação tem o mesmo nome.
    await userEvent.click(screen.getByRole("button", { name: "Cancelar pedido" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Informe o motivo");
    expect(contarChamadas(api, "/admin/pedidos/7/status")).toBe(0);
  });

  it("salva a observação interna", async () => {
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": PEDIDO_ADMIN_EXEMPLO,
      "PUT /admin/pedidos/7/observacao": {
        ...PEDIDO_ADMIN_EXEMPLO,
        observacao_interna: "Ligar antes",
      },
    });
    renderizarApp("/admin/pedidos/7");
    await userEvent.type(
      await screen.findByRole("textbox", { name: /Observação interna/ }),
      "Ligar antes",
    );
    await userEvent.click(screen.getByRole("button", { name: "Salvar observação" }));
    expect(await screen.findByText("Observação salva.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/observacao")).toEqual({ texto: "Ligar antes" });
  });

  it("painel avisa sobre comprovantes aguardando conferência", async () => {
    simularApi({
      ...ADMIN,
      "GET /admin/pedidos": { ...PAGINA_VAZIA, total: 2 },
    });
    renderizarApp("/admin");
    expect(await screen.findByRole("link", { name: "Conferir pagamentos" })).toHaveAttribute(
      "href",
      "/admin/pedidos?em_analise=1",
    );
  });

  it("configura as formas de pagamento e mostra erros por campo", async () => {
    const inicial: ConfiguracoesPagamento = {
      pix_manual_ativo: false, pix_chave: null, pix_titular: null, transferencia_ativa: false,
      transferencia_instrucoes: null, pix_automatico_ativo: false, desconto_pix_percentual: 0,
      expiracao_pix_minutos: 30, expiracao_transferencia_horas: 72, gateway_disponivel: false,
    }; // prettier-ignore
    let tentativa = 0;
    const api = simularApi({
      ...ADMIN,
      "GET /admin/configuracoes/loja": {
        cep_origem: null, frete_gratis_ativo: false, frete_gratis_valor_minimo_centavos: 0,
        valor_minimo_pedido_centavos: 0, provedor_frete: "tabela",
      },
      "GET /admin/frete/tabela": [],
      "GET /admin/configuracoes/pagamento": inicial,
      "PUT /admin/configuracoes/pagamento": () => {
        tentativa += 1;
        return tentativa === 1
          ? resposta(422, { erro: { codigo: "DADOS_INVALIDOS", mensagem: "Revise as formas de pagamento.",
              detalhes: [{ campo: "pix_chave", mensagem: "Informe a chave Pix e o titular." }] } })
          : resposta(200, inicial);
      },
    }); // prettier-ignore
    renderizarApp("/admin/configuracoes");
    const formulario = await screen.findByRole("form", { name: "Formas de pagamento" });
    expect(within(formulario).getByLabelText(/Pix com confirmação automática/)).toBeDisabled();

    await userEvent.click(within(formulario).getByLabelText(/Aceitar Pix pela chave/));
    await userEvent.click(within(formulario).getByRole("button", { name: /Salvar formas/ }));
    expect(await within(formulario).findByLabelText("Chave Pix")).toHaveAccessibleDescription(
      "Informe a chave Pix e o titular.",
    );

    await userEvent.type(within(formulario).getByLabelText("Chave Pix"), "pix@loja.com");
    await userEvent.type(within(formulario).getByLabelText("Titular da conta"), "Loja");
    const desconto = within(formulario).getByLabelText("Desconto no Pix (%)");
    await userEvent.clear(desconto);
    await userEvent.type(desconto, "5");
    await userEvent.click(within(formulario).getByRole("button", { name: /Salvar formas/ }));
    expect(await within(formulario).findByText("Formas de pagamento salvas.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/admin/configuracoes/pagamento")).toMatchObject({
      pix_manual_ativo: true,
      pix_chave: "pix@loja.com",
      pix_titular: "Loja",
      desconto_pix_percentual: 5,
      pix_automatico_ativo: false,
    });
  });
});
