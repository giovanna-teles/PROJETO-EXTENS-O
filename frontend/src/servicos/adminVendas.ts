import { api } from "./api";

export interface Cupom {
  id: number;
  codigo: string;
  descricao: string | null;
  tipo: "PERCENTUAL" | "VALOR_FIXO";
  valor: number;
  valido_de: string | null;
  valido_ate: string | null;
  valor_minimo_pedido_centavos: number;
  limite_usos_total: number | null;
  limite_usos_por_cliente: number | null;
  escopo: "TODOS" | "CATEGORIAS" | "PRODUTOS";
  categoria_ids: number[];
  skus: string[];
  eh_ativo: boolean;
  usos_realizados: number;
}
export type CupomEntrada = Omit<Cupom, "id" | "usos_realizados">;

export interface ConfiguracoesLoja {
  cep_origem: string | null;
  frete_gratis_ativo: boolean;
  frete_gratis_valor_minimo_centavos: number;
  valor_minimo_pedido_centavos: number;
  provedor_frete: "tabela" | "melhor_envio";
  melhor_envio_configurado?: boolean;
  melhor_envio_ambiente?: string;
}

export interface FaixaFrete {
  servico: string;
  uf: string;
  peso_maximo_gramas: number;
  preco_centavos: number;
  prazo_dias_uteis: number;
}

export interface FaixaDesconto {
  quantidade_minima: number;
  percentual_desconto: number;
}

export const adminVendas = {
  cupons: (signal?: AbortSignal) => api.get<Cupom[]>("/admin/cupons", signal),
  criarCupom: (dados: CupomEntrada) => api.post<Cupom>("/admin/cupons", dados),
  atualizarCupom: (id: number, dados: CupomEntrada) => api.put<Cupom>(`/admin/cupons/${id}`, dados),
  removerCupom: (id: number) => api.delete<undefined>(`/admin/cupons/${id}`),

  configuracoes: (signal?: AbortSignal) =>
    api.get<ConfiguracoesLoja>("/admin/configuracoes/loja", signal),
  salvarConfiguracoes: (dados: ConfiguracoesLoja) =>
    api.put<ConfiguracoesLoja>("/admin/configuracoes/loja", dados),
  tabelaFrete: (signal?: AbortSignal) => api.get<FaixaFrete[]>("/admin/frete/tabela", signal),
  salvarTabelaFrete: (faixas: FaixaFrete[]) =>
    api.put<FaixaFrete[]>("/admin/frete/tabela", { faixas }),

  faixasDesconto: (produtoId: number, signal?: AbortSignal) =>
    api.get<FaixaDesconto[]>(`/admin/produtos/${produtoId}/faixas-desconto`, signal),
  salvarFaixasDesconto: (produtoId: number, faixas: FaixaDesconto[]) =>
    api.put<FaixaDesconto[]>(`/admin/produtos/${produtoId}/faixas-desconto`, { faixas }),
};
