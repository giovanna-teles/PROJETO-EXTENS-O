import { api, montarQuery, PREFIXO_API } from "./api";

/** Etapa 9 — dashboard, relatórios (REL-01..15) e planilha de produtos. */

export interface Totais {
  pedidos: number;
  faturamento_centavos: number;
  ticket_medio_centavos: number;
}

export interface PontoFaturamento {
  periodo: string;
  valor_centavos: number;
}

export interface ResumoContas {
  quantidade: number;
  valor_centavos: number;
}

export interface Dashboard {
  hoje: Totais;
  mes: Totais;
  pedidos_por_status: { status: string; quantidade: number }[];
  pagamentos_em_analise: number;
  estoque_baixo: number;
  contas_pagar_vencidas: ResumoContas;
  contas_pagar_proximos_dias: ResumoContas;
  contas_receber_vencidas: ResumoContas;
  dias_contas: number;
  devolucoes_solicitadas: number;
  estornos_pendentes: number;
  emails_com_falha: number;
  faturamento_mensal: PontoFaturamento[];
  faturamento_diario: PontoFaturamento[];
}

export interface DefinicaoRelatorio {
  codigo: string;
  titulo: string;
  descricao: string;
  usa_periodo: boolean;
  nome_opcao: "agrupar" | "visao" | null;
  opcoes: { valor: string; rotulo: string }[];
}

export type TipoColuna = "texto" | "inteiro" | "moeda" | "percentual" | "data";

export interface Relatorio {
  codigo: string;
  titulo: string;
  periodo: string;
  colunas: { chave: string; titulo: string; tipo: TipoColuna }[];
  linhas: Record<string, string | number | null>[];
  totais: Record<string, string | number | null> | null;
  observacoes: string[];
}

export interface FiltroRelatorio {
  inicio: string;
  fim: string;
  opcao?: string;
}

export interface ResultadoImportacao {
  total_linhas: number;
  novos: number;
  atualizados: number;
  erros: { linha: number; sku: string; mensagens: string[] }[];
  aplicado: boolean;
}

export type FormatoArquivo = "csv" | "xlsx" | "pdf";

const consulta = (f: FiltroRelatorio, formato?: string) =>
  montarQuery({ inicio: f.inicio, fim: f.fim, opcao: f.opcao || null, formato: formato ?? null });

export const relatoriosApi = {
  dashboard: (signal?: AbortSignal) => api.get<Dashboard>("/admin/dashboard", signal),
  catalogo: (signal?: AbortSignal) => api.get<DefinicaoRelatorio[]>("/admin/relatorios", signal),
  gerar: (codigo: string, filtro: FiltroRelatorio, signal?: AbortSignal) =>
    api.get<Relatorio>(`/admin/relatorios/${codigo}${consulta(filtro)}`, signal),
  /** Link de download (a sessão vai no cookie; o navegador baixa o arquivo). */
  urlArquivo: (codigo: string, filtro: FiltroRelatorio, formato: FormatoArquivo) =>
    `${PREFIXO_API}/admin/relatorios/${codigo}${consulta(filtro, formato)}`,
  urlExportarProdutos: (formato: "xlsx" | "csv") =>
    `${PREFIXO_API}/admin/planilhas/produtos${montarQuery({ formato })}`,
  importarProdutos: (arquivo: File, simular: boolean) => {
    const formulario = new FormData();
    formulario.append("arquivo", arquivo);
    formulario.append("simular", simular ? "true" : "false");
    return api.enviarFormulario<ResultadoImportacao>("/admin/planilhas/produtos", formulario);
  },
};
