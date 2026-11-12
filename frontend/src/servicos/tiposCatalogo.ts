/** Tipos do catálogo e do estoque (espelham os esquemas do back-end). */

export interface ImagemPublica {
  url: string;
  texto_alternativo: string;
}

export interface ProdutoResumo {
  id: number;
  slug: string;
  sku: string;
  nome: string;
  marca: string;
  categoria: string;
  categoria_slug: string;
  perfil: string | null;
  comprimento_mm: number | null;
  preco_venda_centavos: number;
  preco_atual_centavos: number;
  em_promocao: boolean;
  estoque_disponivel: number;
  imagem: ImagemPublica | null;
}

export interface ProdutoDetalhe extends ProdutoResumo {
  descricao: string | null;
  codigo_fabricante: string | null;
  referencias_cruzadas: string | null;
  aplicacao: string;
  tipo_medida_comprimento: string | null;
  largura_mm: number | null;
  altura_mm: number | null;
  passo_mm: number | null;
  numero_dentes: number | null;
  numero_nervuras: number | null;
  numero_bandas: number | null;
  material: string | null;
  material_cordonel: string | null;
  temperatura_min_c: number | null;
  temperatura_max_c: number | null;
  velocidade_max_ms: number | null;
  resistente_oleo: boolean;
  resistente_calor: boolean;
  antiestatica: boolean;
  norma_tecnica: string | null;
  especificacoes_extras: Record<string, string> | null;
  unidade_comercial: string;
  peso_gramas: number;
  promocao_fim_em: string | null;
  imagens: ImagemPublica[];
  faixas_desconto: { quantidade_minima: number; percentual_desconto: number }[];
}

export interface CategoriaVitrine {
  nome: string;
  slug: string;
  descricao: string | null;
  quantidade_produtos: number;
  /** Foto de um produto da categoria (só na vitrine). */
  imagem?: ImagemPublica | null;
}

export interface Vitrine {
  destaques: ProdutoResumo[];
  promocoes: ProdutoResumo[];
  categorias: CategoriaVitrine[];
}

export interface Referencia {
  id: number;
  nome: string;
}

export interface OpcoesFiltro {
  categorias: CategoriaVitrine[];
  marcas: Referencia[];
  perfis: string[];
}

// ------------------------------------------------------------------------------ administração

export interface Categoria {
  id: number;
  nome: string;
  slug: string;
  descricao: string | null;
  ordem: number;
  eh_ativo: boolean;
}

export interface Marca {
  id: number;
  nome: string;
  eh_ativo: boolean;
}

export interface ImagemAdmin {
  id: number;
  url: string;
  texto_alternativo: string;
  eh_principal: boolean;
}

/** Campos editáveis do produto (corpo de POST/PUT). */
export interface ProdutoEntrada {
  sku: string;
  nome: string;
  descricao: string | null;
  categoria_id: number;
  marca_id: number;
  codigo_fabricante: string | null;
  referencias_cruzadas: string | null;
  gtin_ean: string | null;
  aplicacao: string;
  perfil: string | null;
  comprimento_mm: number | null;
  tipo_medida_comprimento: string | null;
  largura_mm: number | null;
  altura_mm: number | null;
  passo_mm: number | null;
  numero_dentes: number | null;
  numero_nervuras: number | null;
  numero_bandas: number | null;
  material: string | null;
  material_cordonel: string | null;
  temperatura_min_c: number | null;
  temperatura_max_c: number | null;
  velocidade_max_ms: number | null;
  resistente_oleo: boolean;
  resistente_calor: boolean;
  antiestatica: boolean;
  norma_tecnica: string | null;
  especificacoes_extras: Record<string, string> | null;
  ncm: string;
  cest: string | null;
  origem_mercadoria: number;
  unidade_comercial: string;
  peso_gramas: number;
  embalagem_altura_mm: number;
  embalagem_largura_mm: number;
  embalagem_comprimento_mm: number;
  preco_custo_centavos: number;
  preco_venda_centavos: number;
  preco_promocional_centavos: number | null;
  promocao_inicio_em: string | null;
  promocao_fim_em: string | null;
  estoque_minimo: number;
  localizacao_estoque: string | null;
  eh_ativo: boolean;
  eh_destaque: boolean;
}

export interface ProdutoAdmin extends Omit<ProdutoEntrada, "categoria_id" | "marca_id"> {
  id: number;
  slug: string;
  categoria: Referencia;
  marca: Referencia;
  estoque_fisico: number;
  estoque_reservado: number;
  estoque_disponivel: number;
  abaixo_do_minimo: boolean;
  imagens: ImagemAdmin[];
  criado_em: string;
  atualizado_em: string;
}

export interface ProdutoAdminResumo {
  id: number;
  sku: string;
  nome: string;
  categoria: Referencia;
  marca: Referencia;
  preco_venda_centavos: number;
  estoque_disponivel: number;
  estoque_minimo: number;
  abaixo_do_minimo: boolean;
  eh_ativo: boolean;
  eh_destaque: boolean;
}

export type TipoMovimentacao =
  | "ENTRADA"
  | "RESERVA"
  | "LIBERACAO_RESERVA"
  | "SAIDA"
  | "DEVOLUCAO"
  | "AJUSTE_POSITIVO"
  | "AJUSTE_NEGATIVO"
  | "PERDA";

export interface Movimentacao {
  id: number;
  produto_id: number;
  produto_sku: string;
  produto_nome: string;
  tipo: TipoMovimentacao;
  quantidade: number;
  fisico_antes: number;
  fisico_depois: number;
  reservado_antes: number;
  reservado_depois: number;
  custo_unitario_centavos: number | null;
  pedido_id: number | null;
  documento_referencia: string | null;
  motivo: string | null;
  usuario_id: number | null;
  criado_em: string;
}

export const NOMES_MOVIMENTACAO: Record<TipoMovimentacao, string> = {
  ENTRADA: "Entrada",
  RESERVA: "Reserva (pedido)",
  LIBERACAO_RESERVA: "Liberação de reserva",
  SAIDA: "Saída (venda)",
  DEVOLUCAO: "Devolução",
  AJUSTE_POSITIVO: "Ajuste positivo",
  AJUSTE_NEGATIVO: "Ajuste negativo",
  PERDA: "Perda / avaria",
};
