import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Pedido, PedidoAdmin } from "../servicos/pedidos";
import type { DadosEmpresa, PosVendaAdmin } from "../servicos/posvenda";
import { PEDIDO_ADMIN_EXEMPLO, PEDIDO_EXEMPLO, POSVENDA_VAZIO } from "./dadosPedidos";
import {
  ADMIN_LOGADO,
  CLIENTE_LOGADO,
  contarChamadas,
  corpoEnviado,
  renderizarApp,
  simularApi,
} from "./utilitarios";

/** Etapa 6 — telas de cancelamento com estorno, devoluções, NF-e e envio. */

const CLIENTE = { "GET /auth/sessao": { usuario: CLIENTE_LOGADO }, "GET /carrinho": null };
const ADMIN = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/estoque/alertas": [],
};
const URL_PEDIDO = "/pedidos/ELC-2026-000007";
const ITEM_ID = PEDIDO_EXEMPLO.itens[0]?.id ?? 0;

const PAGO: Pedido = {
  ...PEDIDO_EXEMPLO,
  status: "PAGO",
  status_nome: "Pago",
  pode_enviar_comprovante: false,
  posvenda: { ...POSVENDA_VAZIO, cancelamento_exige_chave_pix: true },
};

const ENTREGUE: Pedido = {
  ...PEDIDO_EXEMPLO,
  status: "ENTREGUE",
  status_nome: "Entregue",
  pode_cancelar: false,
  pode_enviar_comprovante: false,
  entregue_em: new Date().toISOString(),
  posvenda: {
    ...POSVENDA_VAZIO,
    envio: {
      transportadora: "Correios", servico: "PAC", codigo_rastreio: "AB123456789BR",
      url_rastreio: null, status: "ENTREGUE", eventos_rastreio: [], postado_em: null,
      entregue_em: null,
    },
    notas_fiscais: [
      { id: 3, tipo: "SAIDA", numero: 15, serie: 1, chave_acesso: "3".repeat(44),
        status: "AUTORIZADA", autorizada_em: null, tem_xml: true, tem_danfe: true },
    ],
    pode_solicitar_devolucao: true,
    arrependimento_ate: "2999-12-31",
    itens_devolviveis: [{ item_pedido_id: ITEM_ID, quantidade: 2 }],
  },
}; // prettier-ignore

describe("Pós-venda (cliente)", () => {
  it("cancelar pedido pago exige a chave Pix para o estorno", async () => {
    const api = simularApi({
      ...CLIENTE,
      [`GET ${URL_PEDIDO}`]: PAGO,
      [`POST ${URL_PEDIDO}/cancelar`]: {
        ...PAGO,
        status: "CANCELADO",
        status_nome: "Cancelado",
        pode_cancelar: false,
        motivo_cancelamento: "Cancelado pelo cliente.",
      },
    });
    renderizarApp(`/minha-conta${URL_PEDIDO}`);
    await userEvent.click(await screen.findByRole("button", { name: "Cancelar pedido" }));
    expect(screen.getByText(/valor integral de/)).toHaveTextContent("R$ 72,00");

    await userEvent.click(screen.getByRole("button", { name: "Sim, cancelar pedido" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Informe a chave Pix");
    expect(contarChamadas(api, "/cancelar")).toBe(0);

    await userEvent.type(
      screen.getByLabelText(/Chave Pix para receber o estorno/),
      "maria@exemplo.com.br",
    );
    await userEvent.click(screen.getByRole("button", { name: "Sim, cancelar pedido" }));
    expect(await screen.findByText(/Motivo do cancelamento/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/cancelar")).toEqual({ chave_pix: "maria@exemplo.com.br" });
  });

  it("mostra rastreio e NF-e e solicita devolução parcial", async () => {
    const api = simularApi({
      ...CLIENTE,
      [`GET ${URL_PEDIDO}`]: ENTREGUE,
      [`POST ${URL_PEDIDO}/devolucoes`]: {
        ...ENTREGUE,
        posvenda: {
          ...ENTREGUE.posvenda,
          devolucoes: [
            { id: 4, tipo: "ARREPENDIMENTO", status: "SOLICITADA", status_nome: "Solicitada",
              motivo: "Comprei errado", data_constatacao: null, itens: [], instrucoes_envio: null,
              justificativa_recusa: null, valor_estorno_centavos: null,
              criado_em: "2026-11-11T13:00:00Z", aprovada_em: null, recebido_em: null,
              estornado_em: null },
          ],
        },
      },
    }); // prettier-ignore
    renderizarApp(`/minha-conta${URL_PEDIDO}`);
    expect(await screen.findByText("AB123456789BR")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Baixar DANFE (PDF)" })).toHaveAttribute(
      "href",
      `/api/v1${URL_PEDIDO}/notas/3/danfe`,
    );

    await userEvent.click(screen.getByRole("button", { name: "Solicitar devolução" }));
    const formulario = screen.getByRole("form", { name: "Solicitar devolução" });
    await userEvent.click(within(formulario).getByRole("button", { name: "Enviar solicitação" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("ao menos um item");

    const quantidade = within(formulario).getByLabelText(/Correia A32 \(até 2\)/);
    await userEvent.clear(quantidade);
    await userEvent.type(quantidade, "1");
    await userEvent.type(
      within(formulario).getByLabelText(/Conte o que aconteceu/),
      "Comprei o modelo errado.",
    );
    await userEvent.type(within(formulario).getByLabelText(/Chave Pix/), "52998224725");
    await userEvent.click(within(formulario).getByRole("button", { name: "Enviar solicitação" }));
    expect(
      await screen.findByText(/Recebemos sua solicitação de devolução nº 4/),
    ).toBeInTheDocument();
    expect(corpoEnviado(api, "/devolucoes")).toEqual({
      tipo: "ARREPENDIMENTO",
      motivo: "Comprei o modelo errado.",
      data_constatacao: null,
      itens: [{ item_pedido_id: ITEM_ID, quantidade: 1 }],
      chave_pix: "52998224725",
    });
  });

  it("informa a chave Pix de um estorno aberto pela loja", async () => {
    const cancelado: Pedido = {
      ...PEDIDO_EXEMPLO,
      status: "CANCELADO",
      status_nome: "Cancelado",
      pode_cancelar: false,
      pode_enviar_comprovante: false,
      posvenda: {
        ...POSVENDA_VAZIO,
        estornos: [
          { id: 9, devolucao_id: null, valor_centavos: 7200, metodo: "PIX_MANUAL",
            status: "PENDENTE", concluido_em: null, aguardando_chave_pix: true,
            tem_comprovante: false },
        ],
      },
    }; // prettier-ignore
    const api = simularApi({
      ...CLIENTE,
      [`GET ${URL_PEDIDO}`]: cancelado,
      [`POST ${URL_PEDIDO}/estornos/9/chave-pix`]: cancelado,
    });
    renderizarApp(`/minha-conta${URL_PEDIDO}`);
    await userEvent.type(
      await screen.findByLabelText(/Chave Pix para receber o estorno/),
      "+5511987654321",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enviar chave Pix" }));
    await screen.findByRole("button", { name: "Enviar chave Pix" });
    expect(corpoEnviado(api, "/chave-pix")).toEqual({ chave_pix: "+5511987654321" });
  });
});

function adminCom(posvenda: Partial<PosVendaAdmin>, extra: Partial<PedidoAdmin> = {}): PedidoAdmin {
  return {
    ...PEDIDO_ADMIN_EXEMPLO,
    status: "EM_SEPARACAO",
    status_nome: "Em separação",
    proximos_status: ["CANCELADO", "ENVIADO"],
    ...extra,
    posvenda_admin: { ...PEDIDO_ADMIN_EXEMPLO.posvenda_admin, ...posvenda },
  };
}

describe("Pós-venda (admin)", () => {
  it("emite a NF-e e mostra os alertas", async () => {
    const base = adminCom({
      acoes: { ...PEDIDO_ADMIN_EXEMPLO.posvenda_admin.acoes, emissor_nfe: "SIMULADO",
               pode_emitir_nfe: true, pode_anexar_nfe_venda: true },
      alertas: ["Estorno pendente de R$ 72,00."],
    }); // prettier-ignore
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": base,
      "POST /admin/pedidos/7/nfe/emitir": adminCom({
        notas_fiscais: [
          { id: 1, tipo: "SAIDA", numero: 1, serie: 1, chave_acesso: "3".repeat(44),
            status: "AUTORIZADA", autorizada_em: "2026-11-11T13:00:00Z", tem_xml: true,
            tem_danfe: true, provedor: "SIMULADO", mensagem: "Autorizado (SIMULADO)",
            cancelada_em: null, justificativa_cancelamento: null,
            cancelavel_ate: "2999-01-01T00:00:00Z" },
        ],
      }),
    }); // prettier-ignore
    renderizarApp("/admin/pedidos/7");
    expect(await screen.findByText("Estorno pendente de R$ 72,00.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Emitir NF-e (simulada)" }));
    expect(await screen.findByText("NF-e emitida.")).toBeInTheDocument();
    expect(screen.getByText(/SIMULADA \(sem valor fiscal\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancelar NF-e nº 1" })).toBeInTheDocument();
    expect(contarChamadas(api, "/nfe/emitir")).toBe(1);
  });

  it("informa o rastreio de etiqueta comprada fora", async () => {
    const base = adminCom({
      acoes: { ...PEDIDO_ADMIN_EXEMPLO.posvenda_admin.acoes, pode_informar_rastreio: true },
    });
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": base,
      "PUT /admin/pedidos/7/envio": base,
    });
    renderizarApp("/admin/pedidos/7");
    await userEvent.click(
      await screen.findByRole("button", { name: "Informar código de rastreio" }),
    );
    const formulario = screen.getByRole("form", { name: "Informar rastreio" });
    await userEvent.type(within(formulario).getByLabelText(/Código de rastreio/), "AB123456789BR");
    await userEvent.type(within(formulario).getByLabelText(/Custo da etiqueta/), "18,90");
    await userEvent.click(within(formulario).getByRole("button", { name: "Salvar rastreio" }));
    expect(await screen.findByText("Rastreio salvo.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/envio")).toEqual({
      transportadora: "Entrega Elicibelts",
      servico: "Econômico",
      codigo_rastreio: "AB123456789BR",
      url_rastreio: null,
      custo_real_centavos: 1890,
    });
  });

  it("aprova devolução com o valor sugerido e exige comprovante do estorno", async () => {
    const base = adminCom(
      {
        devolucoes: [
          { id: 4, tipo: "DEFEITO", status: "SOLICITADA", status_nome: "Solicitada",
            motivo: "Rachou", data_constatacao: "2026-11-10",
            itens: [{ id: 8, item_pedido_id: ITEM_ID, sku: "ELC-A32", nome: "Correia A32",
                      quantidade: 1, destino: null }],
            instrucoes_envio: null, justificativa_recusa: null, valor_estorno_centavos: null,
            criado_em: "2026-11-11T13:00:00Z", aprovada_em: null, recebido_em: null,
            estornado_em: null, valor_sugerido_centavos: 3450 },
        ],
        estornos: [
          { id: 2, devolucao_id: null, valor_centavos: 7200, metodo: "PIX_MANUAL",
            status: "PENDENTE", concluido_em: null, aguardando_chave_pix: false,
            tem_comprovante: false, motivo: "Cancelamento do pedido",
            chave_pix: "pix.maria@exemplo.com.br" },
        ],
      },
      { status: "ENTREGUE", status_nome: "Entregue", proximos_status: ["DEVOLVIDO"],
        pode_cancelar: false },
    ); // prettier-ignore
    const api = simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": base,
      "POST /admin/pedidos/7/devolucoes/4/aprovar": base,
    });
    renderizarApp("/admin/pedidos/7");
    expect(await screen.findByText("pix.maria@exemplo.com.br")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Registrar estorno feito" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Anexe o comprovante");
    expect(contarChamadas(api, "/concluir")).toBe(0);

    await userEvent.click(screen.getByRole("button", { name: "Aprovar devolução" }));
    expect(screen.getByLabelText(/Valor do estorno/)).toHaveValue("34,50");
    await userEvent.type(
      screen.getByLabelText(/Instruções para o cliente/),
      "Poste com o código de autorização 123.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Aprovar" }));
    expect(await screen.findByText(/Devolução aprovada/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/aprovar")).toEqual({
      instrucoes_envio: "Poste com o código de autorização 123.",
      valor_estorno_centavos: 3450,
    });
  });

  it("estorno pelo gateway: a confirmação continua visível depois que o formulário some", async () => {
    const estorno = {
      id: 5, devolucao_id: null, valor_centavos: 7200, metodo: "GATEWAY" as const,
      status: "PENDENTE" as const, concluido_em: null, aguardando_chave_pix: false,
      tem_comprovante: false, motivo: "Cancelamento do pedido", chave_pix: null,
    }; // prettier-ignore
    simularApi({
      ...ADMIN,
      "GET /admin/pedidos/7": adminCom({ estornos: [estorno] }),
      "POST /admin/pedidos/7/estornos/5/concluir": adminCom({
        estornos: [{ ...estorno, status: "CONCLUIDO", concluido_em: "2026-11-11T14:00:00Z" }],
      }),
    });
    renderizarApp("/admin/pedidos/7");
    await userEvent.click(await screen.findByRole("button", { name: "Estornar pelo gateway" }));
    expect(await screen.findByText("Estorno registrado.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Estornar pelo gateway" })).not.toBeInTheDocument();
  });

  it("lista devoluções e estornos no Pós-venda e avisa no painel", async () => {
    simularApi({
      ...ADMIN,
      "GET /admin/pedidos": { itens: [], total: 0, pagina: 1, tamanho: 20, total_paginas: 1 },
      "GET /admin/posvenda/pendencias": { devolucoes_solicitadas: 2, estornos_pendentes: 1 },
      "GET /admin/estornos/pendentes": [
        { id: 2, pedido_id: 7, pedido_numero: "ELC-2026-000007", cliente_nome: "Maria",
          valor_centavos: 7200, metodo: "PIX_MANUAL", motivo: "Cancelamento do pedido",
          aguardando_chave_pix: true, criado_em: "2026-11-11T13:00:00Z" },
      ],
      "GET /admin/devolucoes": {
        itens: [
          { id: 4, pedido_id: 7, pedido_numero: "ELC-2026-000007", cliente_nome: "Maria",
            tipo: "DEFEITO", status: "SOLICITADA", status_nome: "Solicitada",
            quantidade_itens: 1, criado_em: "2026-11-11T13:00:00Z" },
        ],
        total: 1, pagina: 1, tamanho: 20, total_paginas: 1,
      },
    }); // prettier-ignore
    renderizarApp("/admin");
    expect(await screen.findByText(/2 devolução\(ões\)/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "Ver pós-venda" }));
    expect(
      await screen.findByText(/Aguardando o cliente informar a chave Pix/),
    ).toBeInTheDocument();
    const tabela = await screen.findByRole("table", { name: "Lista de devoluções" });
    expect(within(tabela).getByRole("link", { name: "ELC-2026-000007" })).toHaveAttribute(
      "href",
      "/admin/pedidos/7",
    );
  });

  it("salva os dados da empresa e a página de trocas mostra a identificação", async () => {
    const vazio: DadosEmpresa = {
      razao_social: null, nome_fantasia: null, cnpj: null, inscricao_estadual: null,
      regime_tributario: null, telefone: null, email_atendimento: null, cep: null,
      logradouro: null, numero: null, complemento: null, bairro: null, cidade: null, uf: null,
      nfe_serie: 1, dados_completos: false, provedor_nfe: "nenhum",
    }; // prettier-ignore
    const api = simularApi({
      ...ADMIN,
      "GET /admin/configuracoes/loja": {
        cep_origem: null, frete_gratis_ativo: false, frete_gratis_valor_minimo_centavos: 0,
        valor_minimo_pedido_centavos: 0, provedor_frete: "tabela",
      },
      "GET /admin/frete/tabela": [],
      "GET /admin/configuracoes/pagamento": {
        pix_manual_ativo: false, pix_chave: null, pix_titular: null, transferencia_ativa: false,
        transferencia_instrucoes: null, pix_automatico_ativo: false, desconto_pix_percentual: 0,
        expiracao_pix_minutos: 30, expiracao_transferencia_horas: 72,
      },
      "GET /admin/configuracoes/empresa": vazio,
      "PUT /admin/configuracoes/empresa": { ...vazio, razao_social: "Elicibelts Ltda" },
    }); // prettier-ignore
    renderizarApp("/admin/configuracoes");
    const formulario = await screen.findByRole("form", { name: "Dados da empresa" });
    expect(within(formulario).getByText(/Dados incompletos/)).toBeInTheDocument();
    await userEvent.type(within(formulario).getByLabelText("Razão social"), "Elicibelts Ltda");
    await userEvent.click(within(formulario).getByRole("button", { name: /Salvar dados/ }));
    expect(await within(formulario).findByText("Dados da empresa salvos.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/admin/configuracoes/empresa")).toMatchObject({
      razao_social: "Elicibelts Ltda",
      cnpj: null,
      nfe_serie: 1,
    });

    simularApi({
      "GET /configuracoes/empresa": {
        razao_social: "Elicibelts Ltda", nome_fantasia: null, cnpj: "11222333000181",
        telefone: "+551133334444", email_atendimento: "sac@elicibelts.com.br", cep: "01310100",
        logradouro: "Avenida Paulista", numero: "1000", complemento: null, bairro: "Bela Vista",
        cidade: "São Paulo", uf: "SP",
      },
    }); // prettier-ignore
    renderizarApp("/trocas-e-devolucoes");
    expect(await screen.findByText("Elicibelts Ltda")).toBeInTheDocument();
    expect(screen.getByText(/CNPJ 11\.222\.333\/0001-81/)).toBeInTheDocument();
    expect(screen.getByText(/sac@elicibelts\.com\.br/)).toBeInTheDocument();
  });
});
