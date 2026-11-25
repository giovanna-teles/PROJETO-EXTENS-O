import { api, montarQuery } from "./api";
import type { Pagina } from "./tipos";
import type {
  Categoria,
  Marca,
  Movimentacao,
  OpcoesFiltro,
  ProdutoAdmin,
  ProdutoAdminResumo,
  ProdutoDetalhe,
  ProdutoEntrada,
  ProdutoResumo,
  Vitrine,
} from "./tiposCatalogo";

export type Ordenacao = "relevancia" | "menor_preco" | "maior_preco" | "nome" | "novidades";

export interface FiltroCatalogo {
  busca?: string;
  categoria?: string;
  marca?: string;
  perfil?: string;
  comprimento_min?: string;
  comprimento_max?: string;
  preco_min?: number;
  preco_max?: number;
  disponivel?: boolean;
  ordenar?: Ordenacao;
  pagina?: number;
  tamanho?: number;
}

/** Loja (público). */
export const catalogo = {
  vitrine: (signal?: AbortSignal) => api.get<Vitrine>("/catalogo/vitrine", signal),
  filtros: (signal?: AbortSignal) => api.get<OpcoesFiltro>("/catalogo/filtros", signal),
  listar: (filtro: FiltroCatalogo, signal?: AbortSignal) =>
    api.get<Pagina<ProdutoResumo>>(
      `/catalogo/produtos${montarQuery({ ...filtro, disponivel: filtro.disponivel ? "true" : undefined })}`,
      signal,
    ),
  produto: (slug: string, signal?: AbortSignal) =>
    api.get<ProdutoDetalhe>(`/catalogo/produtos/${encodeURIComponent(slug)}`, signal),
};

export interface FiltroProdutosAdmin {
  busca?: string;
  categoria_id?: string;
  marca_id?: string;
  situacao?: string;
  estoque_baixo?: string;
  pagina?: number;
}

/** Administração. */
export const adminCatalogo = {
  categorias: (signal?: AbortSignal) => api.get<Categoria[]>("/admin/categorias", signal),
  criarCategoria: (dados: Omit<Categoria, "id" | "slug">) =>
    api.post<Categoria>("/admin/categorias", dados),
  atualizarCategoria: (id: number, dados: Omit<Categoria, "id" | "slug">) =>
    api.put<Categoria>(`/admin/categorias/${id}`, dados),
  removerCategoria: (id: number) => api.delete<undefined>(`/admin/categorias/${id}`),

  marcas: (signal?: AbortSignal) => api.get<Marca[]>("/admin/marcas", signal),
  criarMarca: (dados: Omit<Marca, "id">) => api.post<Marca>("/admin/marcas", dados),
  atualizarMarca: (id: number, dados: Omit<Marca, "id">) =>
    api.put<Marca>(`/admin/marcas/${id}`, dados),
  removerMarca: (id: number) => api.delete<undefined>(`/admin/marcas/${id}`),

  produtos: (filtro: FiltroProdutosAdmin, signal?: AbortSignal) =>
    api.get<Pagina<ProdutoAdminResumo>>(`/admin/produtos${montarQuery({ ...filtro })}`, signal),
  produto: (id: number, signal?: AbortSignal) =>
    api.get<ProdutoAdmin>(`/admin/produtos/${id}`, signal),
  criarProduto: (dados: ProdutoEntrada) => api.post<ProdutoAdmin>("/admin/produtos", dados),
  atualizarProduto: (id: number, dados: ProdutoEntrada) =>
    api.put<ProdutoAdmin>(`/admin/produtos/${id}`, dados),
  ativar: (id: number) => api.post<ProdutoAdmin>(`/admin/produtos/${id}/ativar`),
  inativar: (id: number) => api.post<ProdutoAdmin>(`/admin/produtos/${id}/inativar`),
  removerProduto: (id: number) => api.delete<undefined>(`/admin/produtos/${id}`),

  enviarImagem: (id: number, arquivo: File, textoAlternativo: string) => {
    const formulario = new FormData();
    formulario.append("arquivo", arquivo);
    formulario.append("texto_alternativo", textoAlternativo);
    return api.enviarFormulario<ProdutoAdmin>(`/admin/produtos/${id}/imagens`, formulario);
  },
  removerImagem: (id: number, imagemId: number) =>
    api.delete<ProdutoAdmin>(`/admin/produtos/${id}/imagens/${imagemId}`),
  imagemPrincipal: (id: number, imagemId: number) =>
    api.post<ProdutoAdmin>(`/admin/produtos/${id}/imagens/${imagemId}/principal`),

  movimentacoes: (
    filtro: { produto_id?: number; tipo?: string; pagina?: number; tamanho?: number },
    signal?: AbortSignal,
  ) => api.get<Pagina<Movimentacao>>(`/admin/estoque/movimentacoes${montarQuery(filtro)}`, signal),
  movimentar: (dados: {
    produto_id: number;
    tipo: string;
    quantidade: number;
    motivo: string | null;
    custo_unitario_centavos: number | null;
    documento_referencia: string | null;
    gerar_conta_pagar?: boolean;
    fornecedor_id?: number | null;
    vencimento_em?: string | null;
  }) => api.post<Movimentacao>("/admin/estoque/movimentacoes", dados),
  alertasEstoque: (signal?: AbortSignal) =>
    api.get<ProdutoAdminResumo[]>("/admin/estoque/alertas", signal),
};
