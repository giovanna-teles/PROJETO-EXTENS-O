import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";

import type { ResumoCarrinho, ResumoCheckout } from "../servicos/carrinho";
import type { ProdutoDetalhe } from "../servicos/tiposCatalogo";
import {
  ADMIN_LOGADO,
  CLIENTE_LOGADO,
  contarChamadas,
  corpoEnviado,
  renderizarApp,
  resposta,
  simularApi,
} from "./utilitarios";

const ITEM = {
  produto_id: 7,
  slug: "correia-a32",
  sku: "ELC-A32",
  nome: "Correia A32",
  imagem: null,
  quantidade_solicitada: 2,
  quantidade: 2,
  estoque_disponivel: 5,
  preco_venda_centavos: 3000,
  preco_unitario_centavos: 3000,
  em_promocao: false,
  percentual_desconto_quantidade: 0,
  preco_final_unitario_centavos: 3000,
  total_centavos: 6000,
  aviso: null,
};

function resumo(sobrescrever: Partial<ResumoCarrinho> = {}): ResumoCarrinho {
  return {
    itens: [ITEM],
    quantidade_total: 2,
    subtotal_bruto_centavos: 6000,
    desconto_quantidade_centavos: 0,
    subtotal_centavos: 6000,
    cupom: null,
    cupom_erro: null,
    valor_produtos_centavos: 6000,
    peso_total_gramas: 300,
    frete_gratis_a_partir_centavos: 10000,
    falta_para_frete_gratis_centavos: 4000,
    valor_minimo_pedido_centavos: 0,
    possui_ajustes: false,
    ...sobrescrever,
  };
}

const PRODUTO = {
  id: 7, slug: "correia-a32", sku: "ELC-A32", nome: "Correia A32", marca: "Gates",
  categoria: "Clássicas", categoria_slug: "classicas", perfil: "A", comprimento_mm: 813,
  preco_venda_centavos: 3000, preco_atual_centavos: 3000, em_promocao: false,
  estoque_disponivel: 5, imagem: null, descricao: null, codigo_fabricante: null,
  referencias_cruzadas: null, aplicacao: "INDUSTRIAL", tipo_medida_comprimento: null,
  largura_mm: null, altura_mm: null, passo_mm: null, numero_dentes: null, numero_nervuras: null,
  numero_bandas: null, material: null, material_cordonel: null, temperatura_min_c: null,
  temperatura_max_c: null, velocidade_max_ms: null, resistente_oleo: false,
  resistente_calor: false, antiestatica: false, norma_tecnica: null, especificacoes_extras: null,
  unidade_comercial: "UN", peso_gramas: 150, promocao_fim_em: null, imagens: [],
  faixas_desconto: [{ quantidade_minima: 10, percentual_desconto: 5 }],
} satisfies ProdutoDetalhe; // prettier-ignore

afterEach(() => localStorage.clear());

describe("Carrinho do visitante", () => {
  it("adiciona pela página do produto, guarda no navegador e mostra no cabeçalho", async () => {
    const api = simularApi({
      [`GET /catalogo/produtos/${PRODUTO.slug}`]: PRODUTO,
      "POST /carrinho/simular": () => resposta(200, resumo()),
    });
    renderizarApp(`/produto/${PRODUTO.slug}`);

    expect(await screen.findByText(/A partir de 10 unidades/)).toHaveTextContent("R$ 28,50 cada");
    const quantidade = screen.getByLabelText("Quantidade");
    await userEvent.clear(quantidade);
    await userEvent.type(quantidade, "2");
    await userEvent.click(screen.getByRole("button", { name: "Adicionar ao carrinho" }));

    expect(await screen.findByText(/adicionada\(s\) ao carrinho/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/carrinho/simular")).toEqual({
      itens: [{ produto_id: 7, quantidade: 2 }],
    });
    expect(JSON.parse(localStorage.getItem("elicibelts_carrinho") ?? "[]")).toEqual([
      { produto_id: 7, quantidade: 2 },
    ]);
    expect(screen.getByRole("link", { name: /Carrinho 2 itens/ })).toBeInTheDocument();
  });

  it("no carrinho, cupom exige login e o checkout leva ao login", async () => {
    localStorage.setItem("elicibelts_carrinho", JSON.stringify([{ produto_id: 7, quantidade: 2 }]));
    simularApi({ "POST /carrinho/simular": () => resposta(200, resumo()) });
    renderizarApp("/carrinho");

    expect(await screen.findByRole("link", { name: "Correia A32" })).toBeInTheDocument();
    expect(screen.getByText(/Faltam/)).toHaveTextContent(
      "Faltam R$ 40,00 para ganhar frete grátis",
    );
    expect(screen.getByRole("link", { name: "Entre na sua conta" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Continuar para a entrega" }));
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
  });
});

describe("Carrinho do cliente logado", () => {
  it("une o carrinho do navegador ao da conta ao entrar", async () => {
    localStorage.setItem("elicibelts_carrinho", JSON.stringify([{ produto_id: 7, quantidade: 1 }]));
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "POST /carrinho/mesclar": () => resposta(200, resumo()),
    });
    renderizarApp("/");
    await waitFor(() => expect(contarChamadas(api, "/carrinho/mesclar")).toBe(1));
    expect(corpoEnviado(api, "/carrinho/mesclar")).toEqual({
      itens: [{ produto_id: 7, quantidade: 1 }],
    });
    expect(localStorage.getItem("elicibelts_carrinho")).toBeNull();
  });

  it("altera quantidade, aplica cupom e mostra o desconto", async () => {
    let atual = resumo();
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /carrinho": () => resposta(200, atual),
      "PUT /carrinho/itens/7": () => {
        atual = resumo({
          itens: [{ ...ITEM, quantidade: 3, quantidade_solicitada: 3, total_centavos: 9000 }],
        });
        return resposta(200, atual);
      },
      "POST /carrinho/cupom": () => {
        atual = resumo({
          cupom: { codigo: "BEMVINDO", descricao: "10% de desconto", desconto_centavos: 600 },
          valor_produtos_centavos: 5400,
        });
        return resposta(200, atual);
      },
    });
    renderizarApp("/carrinho");

    const grupo = await screen.findByRole("group", { name: "Quantidade de Correia A32" });
    await userEvent.click(within(grupo).getByRole("button", { name: "Aumentar" }));
    await waitFor(() => expect(within(grupo).getByText("3")).toBeInTheDocument());
    expect(corpoEnviado(api, "/carrinho/itens/7")).toEqual({ quantidade: 3 });

    await userEvent.type(screen.getByLabelText("Cupom de desconto"), "bemvindo");
    await userEvent.click(screen.getByRole("button", { name: "Aplicar" }));
    expect(await screen.findByText(/Cupom/, { selector: "p" })).toHaveTextContent(
      "BEMVINDO aplicado",
    );
    expect(corpoEnviado(api, "/carrinho/cupom")).toEqual({ codigo: "BEMVINDO" });
  });

  it("mostra o erro do cupom recusado no campo", async () => {
    simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /carrinho": resumo(),
      "POST /carrinho/cupom": () =>
        resposta(422, { erro: { codigo: "CUPOM_INVALIDO", mensagem: "Este cupom expirou." } }),
    });
    renderizarApp("/carrinho");
    await userEvent.type(await screen.findByLabelText("Cupom de desconto"), "VELHO");
    await userEvent.click(screen.getByRole("button", { name: "Aplicar" }));
    expect(await screen.findByLabelText("Cupom de desconto")).toHaveAccessibleDescription(
      "Este cupom expirou.",
    );
  });
});

describe("Checkout", () => {
  const ENDERECO = {
    id: 3, apelido: "Fábrica", destinatario: "Maria", cep: "01310100", logradouro: "Av. Paulista",
    numero: "1000", complemento: null, bairro: "Bela Vista", cidade: "São Paulo", uf: "SP",
    codigo_ibge: null, eh_principal: true,
  }; // prettier-ignore
  const OPCAO = {
    codigo: "tabela:1",
    servico: "Econômico",
    transportadora: "Entrega Elicibelts",
    preco_centavos: 1500,
    preco_original_centavos: 1500,
    prazo_dias_uteis: 3,
    gratis: false,
  };

  it("lista pendências, escolhe a entrega e recalcula no servidor", async () => {
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /carrinho": resumo(),
      "POST /checkout/resumo": (init: RequestInit | undefined) => {
        const corpo = JSON.parse(String(init?.body)) as { opcao_frete: string | null };
        const escolhido = corpo.opcao_frete ? OPCAO : null;
        return resposta(200, {
          carrinho: resumo(), enderecos: [ENDERECO], endereco: ENDERECO, opcoes_frete: [OPCAO],
          frete: escolhido, total_centavos: 6000 + (escolhido ? 1500 : 0),
          pendencias: escolhido ? [] : ["Escolha a forma de entrega."], pode_finalizar: Boolean(escolhido),
        } satisfies ResumoCheckout); // prettier-ignore
      },
    });
    renderizarApp("/checkout");
    expect(await screen.findByText("Escolha a forma de entrega.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ir para o pagamento" })).toBeDisabled();

    await userEvent.click(screen.getByRole("radio", { name: /Econômico/ }));
    expect(await screen.findByText(/Tudo certo!/)).toBeInTheDocument();
    expect(screen.getByText("R$ 75,00")).toBeInTheDocument();
    expect(corpoEnviado(api, "/checkout/resumo")).toEqual({
      endereco_id: null,
      opcao_frete: "tabela:1",
    });
  });

  it("administrador é redirecionado (checkout é só de cliente)", async () => {
    simularApi({
      "GET /auth/sessao": { usuario: ADMIN_LOGADO },
      "GET /carrinho": resumo({ itens: [] }),
    });
    renderizarApp("/checkout");
    expect(
      await screen.findByRole("heading", { name: "Painel administrativo" }),
    ).toBeInTheDocument();
  });
});
