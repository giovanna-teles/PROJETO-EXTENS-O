import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Dashboard, Relatorio } from "../servicos/relatorios";
import { ADMIN_LOGADO, contarChamadas, renderizarApp, simularApi } from "./utilitarios";

/** Etapa 9 — dashboard, relatórios e planilha de produtos. */

const ADMIN = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/estoque/alertas": [],
  "GET /admin/pedidos": { itens: [], total: 0, pagina: 1, tamanho: 20, total_paginas: 1 },
};

const meses = Array.from({ length: 12 }, (_, i) => ({
  periodo: `2026-${String(i + 1).padStart(2, "0")}`,
  valor_centavos: i === 10 ? 1_234_500 : i * 10_000,
}));

const DASHBOARD: Dashboard = {
  hoje: { pedidos: 2, faturamento_centavos: 41000, ticket_medio_centavos: 20500 },
  mes: { pedidos: 10, faturamento_centavos: 1_234_500, ticket_medio_centavos: 123_450 },
  pedidos_por_status: [
    { status: "AGUARDANDO_PAGAMENTO", quantidade: 3 },
    { status: "PAGO", quantidade: 1 },
    { status: "EM_SEPARACAO", quantidade: 2 },
    { status: "ENVIADO", quantidade: 0 },
  ],
  pagamentos_em_analise: 0, estoque_baixo: 0,
  contas_pagar_vencidas: { quantidade: 1, valor_centavos: 10000 },
  contas_pagar_proximos_dias: { quantidade: 1, valor_centavos: 25000 },
  contas_receber_vencidas: { quantidade: 0, valor_centavos: 0 },
  dias_contas: 7, devolucoes_solicitadas: 0, estornos_pendentes: 0, emails_com_falha: 0,
  faturamento_mensal: meses,
  faturamento_diario: Array.from({ length: 30 }, (_, i) => ({
    periodo: `2026-11-${String(i + 1).padStart(2, "0")}`, valor_centavos: 1000,
  })),
}; // prettier-ignore

const REL01: Relatorio = {
  codigo: "REL-01", titulo: "Vendas por período", periodo: "01/11/2026 a 11/11/2026",
  colunas: [
    { chave: "periodo", titulo: "Período", tipo: "texto" },
    { chave: "pedidos", titulo: "Pedidos", tipo: "inteiro" },
    { chave: "total", titulo: "Faturamento", tipo: "moeda" },
  ],
  linhas: [{ periodo: "11/11/2026", pedidos: 1, total: 20500 }],
  totais: { periodo: "Total", pedidos: 1, total: 20500 },
  observacoes: ["Vendas = pedidos pagos no período."],
}; // prettier-ignore

const CATALOGO = [
  { codigo: "REL-01", titulo: "Vendas por período", descricao: "Totais.", usa_periodo: true,
    nome_opcao: "agrupar", opcoes: [{ valor: "dia", rotulo: "Dia" }, { valor: "mes", rotulo: "Mês" }] },
  { codigo: "REL-05", titulo: "Posição de estoque", descricao: "Posição atual.",
    usa_periodo: false, nome_opcao: null, opcoes: [] },
]; // prettier-ignore

describe("Dashboard", () => {
  it("mostra indicadores, gráfico com descrição acessível e a tabela equivalente", async () => {
    simularApi({ ...ADMIN, "GET /admin/dashboard": DASHBOARD });
    renderizarApp("/admin");
    expect(await screen.findByText("Vendas hoje")).toBeInTheDocument();
    expect(screen.getByText("R$ 12.345,00", { selector: "dd" })).toBeInTheDocument();
    expect(screen.getByText("1 vencida(s)")).toBeInTheDocument();
    const grafico = screen.getByRole("img", { name: /Faturamento por mês/ });
    expect(grafico).toHaveAccessibleDescription(/Maior valor: novembro de 2026, R\$\s12\.345,00/);
    expect(screen.getByRole("link", { name: "Em separação" })).toHaveAttribute(
      "href",
      "/admin/pedidos?status=EM_SEPARACAO",
    );

    await userEvent.click(screen.getByRole("button", { name: "Ver como tabela" }));
    const tabela = screen.getByRole("table", { name: /Faturamento por mês/ });
    expect(within(tabela).getAllByRole("row")).toHaveLength(13);
    await userEvent.click(screen.getByLabelText("30 dias"));
    expect(screen.getByRole("img", { name: /Faturamento por dia/ })).toBeInTheDocument();
  });
});

describe("Relatórios", () => {
  it("gera o relatório, mostra totais e oferece os três formatos", async () => {
    const api = simularApi({
      ...ADMIN,
      "GET /admin/relatorios": CATALOGO,
      "GET /admin/relatorios/REL-01": REL01,
    });
    renderizarApp("/admin/relatorios?codigo=REL-01&inicio=2026-11-01&fim=2026-11-11");
    const tabela = await screen.findByRole("table", { name: "Vendas por período" });
    expect(within(tabela).getAllByText("R$ 205,00")).toHaveLength(2); // linha + total
    expect(screen.getByText("Vendas = pedidos pagos no período.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Baixar PDF" })).toHaveAttribute(
      "href",
      "/api/v1/admin/relatorios/REL-01?inicio=2026-11-01&fim=2026-11-11&formato=pdf",
    );
    await userEvent.selectOptions(screen.getByLabelText("Agrupar por"), "mes");
    await userEvent.click(screen.getByRole("button", { name: "Gerar relatório" }));
    await screen.findByRole("table", { name: "Vendas por período" });
    const urls = (api.mock.calls as [string][]).map(([url]) => url);
    expect(urls.some((u) => u.includes("REL-01") && u.includes("opcao=mes"))).toBe(true);
  });

  it("planilha: prévia com erros não permite gravar; prévia limpa libera a gravação", async () => {
    let chamada = 0;
    const api = simularApi({
      ...ADMIN,
      "GET /admin/relatorios": CATALOGO,
      "GET /admin/relatorios/REL-01": REL01,
      "POST /admin/planilhas/produtos": () => {
        chamada += 1;
        const corpo =
          chamada === 1
            ? { total_linhas: 2, novos: 1, atualizados: 0, aplicado: false,
                erros: [{ linha: 3, sku: "X-1", mensagens: ["Categoria “Y” não cadastrada."] }] }
            : chamada === 2
              ? { total_linhas: 1, novos: 1, atualizados: 0, aplicado: false, erros: [] }
              : { total_linhas: 1, novos: 1, atualizados: 0, aplicado: true, erros: [] };
        return new Response(JSON.stringify(corpo), {
          status: 200, headers: { "Content-Type": "application/json" },
        });
      },
    }); // prettier-ignore
    renderizarApp("/admin/relatorios");
    const arquivo = new File(["SKU;Nome"], "produtos.csv", { type: "text/csv" });
    await userEvent.upload(await screen.findByLabelText(/Planilha para importar/), arquivo);
    await userEvent.click(screen.getByRole("button", { name: "Conferir planilha (prévia)" }));
    expect(await screen.findByText(/1 linha\(s\) com erro/)).toBeInTheDocument();
    expect(screen.getByText(/Linha 3 \(SKU X-1\):/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Gravar/ })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Conferir planilha (prévia)" }));
    await userEvent.click(await screen.findByRole("button", { name: "Gravar 1 produto(s)" }));
    expect(await screen.findByText(/Importação concluída: 1 criado/)).toBeInTheDocument();
    expect(contarChamadas(api, "/admin/planilhas/produtos")).toBe(3);
  });
});

describe("Backup", () => {
  it("lista os backups e gera um novo", async () => {
    let gerado = false;
    simularApi({
      ...ADMIN,
      "GET /admin/backups": () =>
        new Response(
          JSON.stringify({
            pasta: "C:/loja/dados/backups",
            retencao_dias: 30,
            automatico: true,
            backups: gerado
              ? [{ nome: "elicibelts-20261111-090000.zip", tamanho_bytes: 2_500_000,
                   criado_em: "2026-11-11T12:00:00Z" }]
              : [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      "POST /admin/backups": () => {
        gerado = true;
        return new Response(
          JSON.stringify({ nome: "elicibelts-20261111-090000.zip", tamanho_bytes: 2_500_000,
                           criado_em: "2026-11-11T12:00:00Z" }),
          { status: 201, headers: { "Content-Type": "application/json" } },
        );
      },
    }); // prettier-ignore
    renderizarApp("/admin/backup");
    expect(await screen.findByText("Nenhum backup ainda.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Fazer backup agora" }));
    expect(
      await screen.findByText(/Backup gerado: elicibelts-20261111-090000.zip/),
    ).toBeInTheDocument();
    const tabela = await screen.findByRole("table", { name: "Backups existentes" });
    expect(within(tabela).getByText("2,4 MB")).toBeInTheDocument();
  });
});
