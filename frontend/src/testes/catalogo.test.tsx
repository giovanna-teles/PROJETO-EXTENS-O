import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { ProdutoDetalhe, ProdutoResumo } from "../servicos/tiposCatalogo";
import { centavosParaReais, reaisParaCentavos } from "../utilitarios/dinheiro";
import { renderizarApp, resposta, simularApi } from "./utilitarios";

const A32: ProdutoResumo = {
  id: 1,
  slug: "correia-a32-elc-a32",
  sku: "ELC-A32",
  nome: "Correia em V Clássica A32",
  marca: "Gates",
  categoria: "Correias em V Clássicas",
  categoria_slug: "correias-em-v-classicas",
  perfil: "A",
  comprimento_mm: 813,
  preco_venda_centavos: 3000,
  preco_atual_centavos: 2550,
  em_promocao: true,
  estoque_disponivel: 3,
  imagem: null,
};
const PAGINA = (itens: ProdutoResumo[]) => ({
  itens,
  total: itens.length,
  pagina: 1,
  tamanho: 12,
  total_paginas: 1,
});

describe("dinheiro", () => {
  it("converte reais digitados em centavos", () => {
    expect(reaisParaCentavos("28,90")).toBe(2890);
    expect(reaisParaCentavos("1.234,5")).toBe(123450);
    expect(reaisParaCentavos("R$ 10")).toBe(1000);
    expect(reaisParaCentavos("12.5")).toBeNull();
    expect(reaisParaCentavos("abc")).toBeNull();
    expect(centavosParaReais(123456)).toBe("1.234,56");
    expect(centavosParaReais(null)).toBe("");
  });
});

describe("Página inicial (vitrine)", () => {
  it("mostra categorias, promoções e destaques", async () => {
    simularApi({
      "GET /catalogo/vitrine": {
        destaques: [{ ...A32, id: 2, slug: "x", em_promocao: false, preco_atual_centavos: 3000 }],
        promocoes: [A32],
        categorias: [
          {
            nome: "Correias em V Clássicas",
            slug: "correias-em-v-classicas",
            descricao: null,
            quantidade_produtos: 9,
          },
        ],
      },
    });
    renderizarApp("/");
    const promocoes = await screen.findByRole("region", { name: "Promoções" });
    expect(within(promocoes).getByRole("link", { name: A32.nome })).toHaveAttribute(
      "href",
      `/produto/${A32.slug}`,
    );
    expect(within(promocoes).getByText("Últimas 3 unidades")).toBeInTheDocument();
    // Preço antigo riscado é anunciado como "De ... por ...".
    expect(within(promocoes).getByText("De")).toHaveClass("sr-only");
    expect(screen.getByRole("link", { name: /Correias em V Clássicas/ })).toHaveAttribute(
      "href",
      "/catalogo?categoria=correias-em-v-classicas",
    );
  });

  it("a busca rápida leva ao catálogo com o termo", async () => {
    simularApi({ "GET /catalogo/produtos": PAGINA([]) });
    renderizarApp("/");
    await userEvent.type(screen.getByLabelText(/Buscar por perfil/), "SPZ 1000");
    await userEvent.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByRole("heading", { name: "Catálogo", level: 1 })).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Buscar" })).toHaveValue("SPZ 1000");
  });
});

describe("Catálogo", () => {
  it("aplica filtros pela URL e envia para a API (preço em centavos)", async () => {
    const api = simularApi({
      "GET /catalogo/filtros": {
        categorias: [
          {
            nome: "Clássicas",
            slug: "classicas",
            descricao: "Perfis A e B",
            quantidade_produtos: 1,
          },
        ],
        marcas: [{ id: 3, nome: "Gates" }],
        perfis: ["A", "B"],
      },
      "GET /catalogo/produtos": PAGINA([A32]),
    });
    renderizarApp("/catalogo");
    expect(await screen.findByText("1 produto(s) encontrado(s).")).toBeInTheDocument();

    await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Marca" }), "3");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Perfil" }), "A");
    await userEvent.type(screen.getByLabelText("Até"), "50,00");
    await userEvent.click(screen.getByLabelText("Somente com estoque"));
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Ordenar por" }),
      "menor_preco",
    );
    await userEvent.click(screen.getByRole("button", { name: "Aplicar filtros" }));

    await waitFor(() => {
      const urls = api.mock.calls
        .map(([url]) => String(url))
        .filter((u) => u.includes("/catalogo/produtos?"));
      const ultima = new URL(urls.at(-1) ?? "", "http://x").searchParams;
      expect(ultima.get("marca")).toBe("3");
      expect(ultima.get("perfil")).toBe("A");
      expect(ultima.get("preco_max")).toBe("5000");
      expect(ultima.get("disponivel")).toBe("true");
      expect(ultima.get("ordenar")).toBe("menor_preco");
    });
  });

  it("mostra a categoria escolhida como título e avisa quando não há resultados", async () => {
    simularApi({
      "GET /catalogo/filtros": {
        categorias: [
          {
            nome: "Clássicas",
            slug: "classicas",
            descricao: "Perfis A e B",
            quantidade_produtos: 0,
          },
        ],
        marcas: [],
        perfis: [],
      },
      "GET /catalogo/produtos": PAGINA([]),
    });
    renderizarApp("/catalogo?categoria=classicas");
    expect(await screen.findByRole("heading", { name: "Clássicas", level: 1 })).toBeInTheDocument();
    expect(
      await screen.findByText("Nenhum produto encontrado com esses filtros."),
    ).toBeInTheDocument();
  });
});

describe("Página do produto", () => {
  const DETALHE: ProdutoDetalhe = {
    ...A32,
    descricao: "Correia para transmissão.",
    codigo_fabricante: "A32",
    referencias_cruzadas: "4L340",
    aplicacao: "INDUSTRIAL",
    tipo_medida_comprimento: "INTERNO",
    largura_mm: 13,
    altura_mm: 8,
    passo_mm: null,
    numero_dentes: null,
    numero_nervuras: null,
    numero_bandas: null,
    material: "Borracha EPDM",
    material_cordonel: null,
    temperatura_min_c: -30,
    temperatura_max_c: 80,
    velocidade_max_ms: null,
    resistente_oleo: true,
    resistente_calor: false,
    antiestatica: false,
    norma_tecnica: null,
    especificacoes_extras: { Cor: "Preta" },
    unidade_comercial: "UN",
    peso_gramas: 150,
    promocao_fim_em: "2026-12-10T15:00:00Z",
    faixas_desconto: [],
    imagens: [
      { url: "/imagens/produtos/a.webp", texto_alternativo: "Correia de frente" },
      { url: "/imagens/produtos/b.webp", texto_alternativo: "Correia de lado" },
    ],
  };

  it("exibe preço, disponibilidade, galeria e somente os campos preenchidos da ficha", async () => {
    simularApi({ [`GET /catalogo/produtos/${A32.slug}`]: DETALHE });
    renderizarApp(`/produto/${A32.slug}`);
    expect(await screen.findByRole("heading", { name: A32.nome, level: 1 })).toBeInTheDocument();
    expect(document.title).toBe(`${A32.nome} | Elicibelts`);

    const ficha = screen.getByRole("table", { name: /Especificações/ });
    expect(
      within(ficha).getByRole("rowheader", { name: "Comprimento" }).nextSibling,
    ).toHaveTextContent("813 mm — interno (Li)");
    expect(within(ficha).getByRole("rowheader", { name: "Cor" })).toBeInTheDocument();
    expect(within(ficha).getByRole("rowheader", { name: "Resistente a óleo" })).toBeInTheDocument();
    expect(within(ficha).queryByRole("rowheader", { name: "Passo" })).not.toBeInTheDocument();
    expect(
      within(ficha).queryByRole("rowheader", { name: "Antiestática" }),
    ).not.toBeInTheDocument();

    expect(screen.getByRole("img", { name: "Correia de frente" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ver foto: Correia de lado" }));
    expect(screen.getByRole("button", { name: "Ver foto: Correia de lado" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("produto inexistente mostra mensagem e link de volta", async () => {
    simularApi({
      "GET /catalogo/produtos/nao-existe": () =>
        resposta(404, { erro: { codigo: "NAO_ENCONTRADO", mensagem: "Produto não encontrado." } }),
    });
    renderizarApp("/produto/nao-existe");
    expect(await screen.findByText("Produto não encontrado.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Voltar ao catálogo" })).toBeInTheDocument();
  });
});
