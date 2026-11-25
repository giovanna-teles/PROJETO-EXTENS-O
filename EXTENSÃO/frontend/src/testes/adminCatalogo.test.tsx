import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ADMIN_LOGADO, corpoEnviado, renderizarApp, resposta, simularApi } from "./utilitarios";

const CATEGORIAS = [
  { id: 1, nome: "Clássicas", slug: "classicas", descricao: null, ordem: 0, eh_ativo: true },
];
const MARCAS = [{ id: 2, nome: "Gates", eh_ativo: true }];
const BASE = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/categorias": CATEGORIAS,
  "GET /admin/marcas": MARCAS,
  "GET /admin/estoque/alertas": [],
};

describe("Cadastro de produto", () => {
  it("valida obrigatórios no navegador (inclusive dados de frete e NCM)", async () => {
    const api = simularApi(BASE);
    renderizarApp("/admin/produtos/novo");
    await userEvent.click(await screen.findByRole("button", { name: "Cadastrar produto" }));

    expect(await screen.findByText("Verifique os campos destacados.")).toBeInTheDocument();
    expect(screen.getByLabelText(/^NCM/)).toHaveAccessibleDescription(/NCM deve ter 8 dígitos/);
    expect(screen.getByLabelText(/^Peso/)).toHaveAccessibleDescription(/obrigatório para o frete/);
    expect(screen.getByLabelText(/^Categoria/)).toHaveAccessibleDescription(
      "Selecione a categoria.",
    );
    expect(api).not.toHaveBeenCalledWith("/api/v1/admin/produtos", expect.anything());
  });

  it("converte reais em centavos, datas em ISO e envia o corpo esperado", async () => {
    const api = simularApi({
      ...BASE,
      "POST /admin/produtos": () => resposta(201, { id: 77 }),
      "GET /admin/produtos/77": () => resposta(404, {}),
    });
    renderizarApp("/admin/produtos/novo");
    await userEvent.type(await screen.findByLabelText(/^SKU/), "elc-a32");
    await userEvent.type(screen.getByLabelText(/^Nome/), "Correia A32");
    await userEvent.selectOptions(screen.getByLabelText(/^Categoria/), "1");
    await userEvent.selectOptions(screen.getByLabelText(/^Marca/), "2");
    await userEvent.type(screen.getByLabelText(/^Comprimento/), "813");
    await userEvent.type(screen.getByLabelText(/^Largura \(mm\)/), "12,7");
    await userEvent.type(screen.getByLabelText(/^NCM/), "4010.32.00");
    await userEvent.type(screen.getByLabelText(/^Peso/), "150");
    await userEvent.type(screen.getByLabelText(/altura \(mm\)/), "50");
    await userEvent.type(screen.getByLabelText(/largura \(mm\)/), "200");
    await userEvent.type(screen.getByLabelText(/comprimento \(mm\)/), "200");
    await userEvent.type(screen.getByLabelText(/^Preço de custo/), "17,00");
    await userEvent.type(screen.getByLabelText(/^Preço de venda/), "1.028,90");
    await userEvent.type(
      screen.getByLabelText(/^Outras especificações/),
      "Cor: Preta{enter}Acabamento: Envelopada",
    );
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar produto" }));

    await waitFor(() => expect(corpoEnviado(api, "/admin/produtos")).toBeDefined());
    expect(corpoEnviado(api, "/admin/produtos")).toMatchObject({
      sku: "elc-a32",
      categoria_id: 1,
      marca_id: 2,
      comprimento_mm: 813,
      largura_mm: 12.7,
      peso_gramas: 150,
      preco_custo_centavos: 1700,
      preco_venda_centavos: 102890,
      preco_promocional_centavos: null,
      especificacoes_extras: { Cor: "Preta", Acabamento: "Envelopada" },
      perfil: null,
      eh_ativo: true,
    });
  });

  it("promoção maior que o preço é recusada antes do envio", async () => {
    simularApi(BASE);
    renderizarApp("/admin/produtos/novo");
    await userEvent.type(await screen.findByLabelText(/^Preço de venda/), "30,00");
    await userEvent.type(screen.getByLabelText(/^Preço promocional/), "35,00");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar produto" }));
    expect(await screen.findByLabelText(/^Preço promocional/)).toHaveAccessibleDescription(
      "Deve ser menor que o preço de venda.",
    );
  });

  it("erro de SKU duplicado vindo da API aparece no campo", async () => {
    simularApi({
      ...BASE,
      "POST /admin/produtos": () =>
        resposta(409, {
          erro: {
            codigo: "SKU_DUPLICADO",
            mensagem: "Já existe um produto com este SKU.",
            detalhes: [{ campo: "sku", mensagem: "Já existe um produto com este SKU." }],
          },
        }),
    });
    renderizarApp("/admin/produtos/novo");
    for (const [rotulo, valor] of [
      [/^SKU/, "X-1"],
      [/^Nome/, "Correia X"],
      [/^NCM/, "40103200"],
      [/^Peso/, "1"],
      [/altura \(mm\)/, "1"],
      [/largura \(mm\)/, "1"],
      [/comprimento \(mm\)/, "1"],
      [/^Preço de custo/, "1"],
      [/^Preço de venda/, "2"],
    ] as const) {
      await userEvent.type(await screen.findByLabelText(rotulo), valor);
    }
    await userEvent.selectOptions(screen.getByLabelText(/^Categoria/), "1");
    await userEvent.selectOptions(screen.getByLabelText(/^Marca/), "2");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar produto" }));
    expect(await screen.findByLabelText(/^SKU/)).toHaveAccessibleDescription(
      "Já existe um produto com este SKU.",
    );
  });
});

describe("Painel", () => {
  it("avisa sobre produtos abaixo do estoque mínimo", async () => {
    simularApi({
      ...BASE,
      "GET /admin/estoque/alertas": [{ id: 1 }, { id: 2 }],
    });
    renderizarApp("/admin");
    expect(await screen.findByText("2 produto(s)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver estoque" })).toHaveAttribute(
      "href",
      "/admin/estoque",
    );
  });
});
