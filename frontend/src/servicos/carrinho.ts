import { api } from "./api";
import type { FormaPagamento } from "./pedidos";
import type { ImagemPublica } from "./tiposCatalogo";
import type { Endereco } from "./tipos";

export interface ItemPedido {
  produto_id: number;
  quantidade: number;
}

export interface ItemCarrinho {
  produto_id: number;
  slug: string;
  sku: string;
  nome: string;
  imagem: ImagemPublica | null;
  quantidade_solicitada: number;
  quantidade: number;
  estoque_disponivel: number;
  preco_venda_centavos: number;
  preco_unitario_centavos: number;
  em_promocao: boolean;
  percentual_desconto_quantidade: number;
  preco_final_unitario_centavos: number;
  total_centavos: number;
  aviso: string | null;
}

export interface ResumoCarrinho {
  itens: ItemCarrinho[];
  quantidade_total: number;
  subtotal_bruto_centavos: number;
  desconto_quantidade_centavos: number;
  subtotal_centavos: number;
  cupom: { codigo: string; descricao: string; desconto_centavos: number } | null;
  cupom_erro: string | null;
  valor_produtos_centavos: number;
  peso_total_gramas: number;
  frete_gratis_a_partir_centavos: number | null;
  falta_para_frete_gratis_centavos: number | null;
  valor_minimo_pedido_centavos: number;
  possui_ajustes: boolean;
}

export interface OpcaoFrete {
  codigo: string;
  servico: string;
  transportadora: string;
  preco_centavos: number;
  preco_original_centavos: number;
  prazo_dias_uteis: number;
  gratis: boolean;
}

export interface ResumoCheckout {
  carrinho: ResumoCarrinho;
  enderecos: Endereco[];
  endereco: Endereco | null;
  opcoes_frete: OpcaoFrete[];
  frete: OpcaoFrete | null;
  formas_pagamento: FormaPagamento[];
  forma_pagamento: FormaPagamento | null;
  desconto_pagamento_centavos: number;
  total_centavos: number;
  pendencias: string[];
  pode_finalizar: boolean;
}

export const carrinhoApi = {
  obter: () => api.get<ResumoCarrinho>("/carrinho"),
  definir: (produtoId: number, quantidade: number) =>
    api.put<ResumoCarrinho>(`/carrinho/itens/${produtoId}`, { quantidade }),
  mesclar: (itens: ItemPedido[]) => api.post<ResumoCarrinho>("/carrinho/mesclar", { itens }),
  simular: (itens: ItemPedido[]) => api.post<ResumoCarrinho>("/carrinho/simular", { itens }),
  aplicarCupom: (codigo: string) => api.post<ResumoCarrinho>("/carrinho/cupom", { codigo }),
  removerCupom: () => api.delete<ResumoCarrinho>("/carrinho/cupom"),
  cotarFrete: (cep: string, itens: ItemPedido[]) =>
    api.post<OpcaoFrete[]>("/frete/cotar", { cep, itens }),
  checkout: (
    enderecoId: number | null,
    opcaoFrete: string | null,
    formaPagamento: string | null = null,
  ) =>
    api.post<ResumoCheckout>("/checkout/resumo", {
      endereco_id: enderecoId,
      opcao_frete: opcaoFrete,
      forma_pagamento: formaPagamento,
    }),
};
