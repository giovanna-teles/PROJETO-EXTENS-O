import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { CategoriaFinanceira, Dre, Lancamento } from "../servicos/financeiro";
import { ADMIN_LOGADO, corpoEnviado, renderizarApp, resposta, simularApi } from "./utilitarios";

/** Etapa 8 — telas do financeiro. */

const ADMIN = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/estoque/alertas": [],
};

const CATEGORIAS: CategoriaFinanceira[] = [
  { id: 1, nome: "Venda de produtos", tipo: "RECEITA", grupo_dre: "RECEITA_BRUTA",
    codigo_sistema: "VENDA_PRODUTOS", eh_ativo: true },
  { id: 9, nome: "Aluguel", tipo: "DESPESA", grupo_dre: "DESPESAS_OPERACIONAIS",
    codigo_sistema: null, eh_ativo: true },
]; // prettier-ignore

const ALUGUEL: Lancamento = {
  id: 5, tipo: "PAGAR", descricao: "Aluguel do galpão", categoria_id: 9,
  categoria_nome: "Aluguel", fornecedor_id: null, fornecedor_nome: null, pedido_id: null,
  pedido_numero: null, valor_centavos: 250000, competencia_em: "2026-11-05",
  vencimento_em: "2026-11-05", pago_em: null, valor_pago_centavos: null, status: "ABERTA",
  situacao: "VENCIDA", recorrencia: "MENSAL", recorrencia_ativa: true,
  lancamento_origem_id: null, eh_automatico: false, observacao: null,
  motivo_cancelamento: null, criado_em: "2026-11-01T12:00:00Z",
}; // prettier-ignore

const VENDA: Lancamento = {
  ...ALUGUEL, id: 6, tipo: "RECEBER", descricao: "Venda — pedido ELC-2026-000007",
  categoria_id: 1, categoria_nome: "Venda de produtos", pedido_id: 7,
  pedido_numero: "ELC-2026-000007", valor_centavos: 19000, situacao: "PAGA", status: "PAGA",
  pago_em: "2026-11-10", recorrencia: "NENHUMA", recorrencia_ativa: false, eh_automatico: true,
}; // prettier-ignore

const PAGINA = (itens: Lancamento[]) => ({
  itens, total: itens.length, pagina: 1, tamanho: 20, total_paginas: 1,
}); // prettier-ignore

const BASE = {
  ...ADMIN,
  "GET /admin/financeiro/resumo": {
    receber_a_vencer_centavos: 0, receber_vencido_centavos: 0,
    pagar_a_vencer_centavos: 0, pagar_vencido_centavos: 250000,
  },
  "GET /admin/financeiro/categorias": CATEGORIAS,
  "GET /admin/financeiro/fornecedores": [],
}; // prettier-ignore

describe("Financeiro (admin)", () => {
  it("lista contas, mostra vencidas e registra o pagamento com juros", async () => {
    const api = simularApi({
      ...BASE,
      "GET /admin/financeiro/lancamentos": PAGINA([ALUGUEL, VENDA]),
      "POST /admin/financeiro/lancamentos/5/baixar": { ...ALUGUEL, situacao: "PAGA" },
    });
    renderizarApp("/admin/financeiro");
    const tabela = await screen.findByRole("table", { name: "Lançamentos financeiros" });
    expect(within(tabela).getByText("Vencida")).toBeInTheDocument();
    expect(within(tabela).getByText("Automático")).toBeInTheDocument();
    expect(within(tabela).getByRole("link", { name: "ELC-2026-000007" })).toHaveAttribute(
      "href",
      "/admin/pedidos/7",
    );
    expect(screen.getByText("A pagar vencido").nextSibling).toHaveTextContent("R$ 2.500,00");

    await userEvent.click(within(tabela).getByRole("button", { name: /^Pagar Aluguel/ }));
    await userEvent.type(screen.getByLabelText(/Valor pago/), "2.550,00");
    await userEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    expect(await screen.findByText(/“Aluguel do galpão” marcado como pago/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/baixar")).toMatchObject({ valor_pago_centavos: 255000 });
  });

  it("cria conta a pagar mensal com a categoria certa para o tipo", async () => {
    const api = simularApi({
      ...BASE,
      "GET /admin/financeiro/lancamentos": PAGINA([]),
      "POST /admin/financeiro/lancamentos": () => resposta(201, ALUGUEL),
    });
    renderizarApp("/admin/financeiro");
    await userEvent.click(await screen.findByRole("button", { name: "Novo lançamento" }));
    const formulario = screen.getByRole("form", { name: "Novo lançamento" });
    const categoria = within(formulario).getByLabelText(/^Categoria/);
    expect(
      within(categoria)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Aluguel"]);
    await userEvent.type(within(formulario).getByLabelText(/^Descrição/), "Aluguel do galpão");
    await userEvent.type(within(formulario).getByLabelText(/^Valor/), "2.500,00");
    await userEvent.click(within(formulario).getByLabelText(/Repetir todo mês/));
    await userEvent.click(within(formulario).getByRole("button", { name: "Salvar lançamento" }));
    expect(await screen.findByText("Lançamento criado.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/admin/financeiro/lancamentos")).toMatchObject({
      tipo: "PAGAR",
      categoria_id: 9,
      valor_centavos: 250000,
      recorrencia: "MENSAL",
    });

    await userEvent.click(screen.getByRole("button", { name: "Novo lançamento" }));
    await userEvent.click(screen.getByLabelText("Conta a receber"));
    const receber = within(screen.getByRole("form", { name: "Novo lançamento" }));
    expect(
      within(receber.getByLabelText(/^Categoria/))
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Venda de produtos"]);
  });

  it("mostra a DRE mês a mês com margem e o fluxo de caixa", async () => {
    const vazia: Dre = {
      inicio: "2026-01-01", fim: "2026-01-31", receita_bruta: 0, deducoes: 0,
      receita_liquida: 0, cmv: 0, lucro_bruto: 0, margem_bruta_bp: null,
      despesas_operacionais: 0, despesas_financeiras: 0, outras_receitas: 0, resultado: 0,
      detalhes: {}, impostos_estimados: true, impostos_lancados_fora_da_dre: 0,
    }; // prettier-ignore
    const novembro: Dre = {
      ...vazia, inicio: "2026-11-01", fim: "2026-11-30", receita_bruta: 20500,
      receita_liquida: 20500, cmv: 4000, lucro_bruto: 16500, despesas_operacionais: 1890,
      resultado: 14610,
    }; // prettier-ignore
    const meses = Array.from({ length: 12 }, (_, i) =>
      i === 10 ? novembro : { ...vazia, inicio: `2026-${String(i + 1).padStart(2, "0")}-01` },
    );
    simularApi({
      ...BASE,
      "GET /admin/financeiro/dre/mensal": meses,
      "GET /admin/financeiro/fluxo-caixa": {
        inicio: "2026-10-12", fim: "2027-01-09", agrupamento: "dia", saldo_inicial: 100000,
        saldo_final: 70000, receber_atrasado_centavos: 0, pagar_atrasado_centavos: 0,
        periodos: [{ periodo: "2026-11-16", entradas_realizadas: 0, saidas_realizadas: 0,
                     entradas_previstas: 0, saidas_previstas: 30000, saldo_acumulado: 70000 }],
      },
    }); // prettier-ignore
    renderizarApp("/admin/financeiro?aba=dre");
    const dre = await screen.findByRole("table", { name: /DRE gerencial/ });
    const resultado = within(dre).getByRole("rowheader", { name: /Resultado do período/ });
    expect(resultado.closest("tr")).toHaveTextContent("R$ 146,10");
    expect(within(dre).getByRole("rowheader", { name: "Margem bruta" }).closest("tr"))
      .toHaveTextContent("80,5%"); // prettier-ignore
    expect(screen.getByText(/alíquota estimada/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("link", { name: "Fluxo de caixa" }));
    const fluxo = await screen.findByRole("table", { name: "Fluxo de caixa por período" });
    expect(within(fluxo).getByText("R$ 700,00")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Fluxo de caixa" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("salva a alíquota estimada em pontos-base", async () => {
    const api = simularApi({
      ...BASE,
      "GET /admin/financeiro/configuracoes": {
        aliquota_imposto_estimada_bp: 0, dias_alerta_contas: 7, resumo_diario_ativo: true,
      },
      "PUT /admin/financeiro/configuracoes": {
        aliquota_imposto_estimada_bp: 650, dias_alerta_contas: 7, resumo_diario_ativo: true,
      },
    }); // prettier-ignore
    renderizarApp("/admin/financeiro?aba=cadastros");
    const formulario = await screen.findByRole("form", { name: "Configurações do financeiro" });
    const aliquota = within(formulario).getByLabelText(/Alíquota estimada/);
    await userEvent.clear(aliquota);
    await userEvent.type(aliquota, "6,5");
    await userEvent.click(within(formulario).getByRole("button", { name: "Salvar configurações" }));
    expect(await within(formulario).findByText(/salvas/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/admin/financeiro/configuracoes")).toEqual({
      aliquota_imposto_estimada_bp: 650,
      dias_alerta_contas: 7,
      resumo_diario_ativo: true,
    });
  });
});
