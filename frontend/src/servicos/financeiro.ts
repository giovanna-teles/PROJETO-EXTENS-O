import { api, montarQuery } from "./api";
import type { Pagina } from "./tipos";

/** Etapa 8 — financeiro (RF-ADM-13..17). Valores sempre em centavos. */

export type TipoLancamento = "RECEBER" | "PAGAR";
export type SituacaoLancamento = "ABERTA" | "VENCIDA" | "PAGA" | "CANCELADA";
export type GrupoDre =
  | "RECEITA_BRUTA"
  | "DEDUCOES"
  | "CMV"
  | "DESPESAS_OPERACIONAIS"
  | "DESPESAS_FINANCEIRAS"
  | "OUTRAS_RECEITAS"
  | "FORA_DA_DRE";

export interface Lancamento {
  id: number;
  tipo: TipoLancamento;
  descricao: string;
  categoria_id: number;
  categoria_nome: string;
  fornecedor_id: number | null;
  fornecedor_nome: string | null;
  pedido_id: number | null;
  pedido_numero: string | null;
  valor_centavos: number;
  competencia_em: string;
  vencimento_em: string;
  pago_em: string | null;
  valor_pago_centavos: number | null;
  status: string;
  situacao: SituacaoLancamento;
  recorrencia: "NENHUMA" | "MENSAL";
  recorrencia_ativa: boolean;
  lancamento_origem_id: number | null;
  eh_automatico: boolean;
  observacao: string | null;
  motivo_cancelamento: string | null;
  criado_em: string;
}

export interface NovoLancamento {
  tipo: TipoLancamento;
  descricao: string;
  categoria_id: number;
  valor_centavos: number;
  vencimento_em: string;
  competencia_em: string | null;
  fornecedor_id: number | null;
  recorrencia: "NENHUMA" | "MENSAL";
  observacao: string | null;
}

export interface ResumoFinanceiro {
  receber_a_vencer_centavos: number;
  receber_vencido_centavos: number;
  pagar_a_vencer_centavos: number;
  pagar_vencido_centavos: number;
}

export interface CategoriaFinanceira {
  id: number;
  nome: string;
  tipo: "RECEITA" | "DESPESA";
  grupo_dre: GrupoDre;
  codigo_sistema: string | null;
  eh_ativo: boolean;
}

export interface Fornecedor {
  id: number;
  razao_social: string;
  cnpj_cpf: string | null;
  contato: string | null;
  email: string | null;
  telefone: string | null;
  eh_ativo: boolean;
}

export interface PeriodoFluxo {
  periodo: string;
  entradas_realizadas: number;
  saidas_realizadas: number;
  entradas_previstas: number;
  saidas_previstas: number;
  saldo_acumulado: number;
}

export interface FluxoCaixa {
  inicio: string;
  fim: string;
  agrupamento: "dia" | "mes";
  saldo_inicial: number;
  saldo_final: number;
  periodos: PeriodoFluxo[];
  receber_atrasado_centavos: number;
  pagar_atrasado_centavos: number;
}

export interface Dre {
  inicio: string;
  fim: string;
  receita_bruta: number;
  deducoes: number;
  receita_liquida: number;
  cmv: number;
  lucro_bruto: number;
  margem_bruta_bp: number | null;
  despesas_operacionais: number;
  despesas_financeiras: number;
  outras_receitas: number;
  resultado: number;
  detalhes: Partial<Record<GrupoDre, { categoria: string; valor_centavos: number }[]>>;
  impostos_estimados: boolean;
  impostos_lancados_fora_da_dre: number;
}

export interface ConfiguracoesFinanceiro {
  aliquota_imposto_estimada_bp: number;
  dias_alerta_contas: number;
  resumo_diario_ativo: boolean;
}

export const NOMES_SITUACAO: Record<SituacaoLancamento, string> = {
  ABERTA: "Em aberto",
  VENCIDA: "Vencida",
  PAGA: "Paga",
  CANCELADA: "Cancelada",
};

export const NOMES_GRUPO_DRE: Record<GrupoDre, string> = {
  RECEITA_BRUTA: "Receita bruta",
  DEDUCOES: "Deduções",
  CMV: "Custo das mercadorias vendidas (CMV)",
  DESPESAS_OPERACIONAIS: "Despesas operacionais",
  DESPESAS_FINANCEIRAS: "Despesas financeiras",
  OUTRAS_RECEITAS: "Outras receitas",
  FORA_DA_DRE: "Só no caixa (fora da DRE)",
};

export interface FiltroLancamentos {
  tipo?: string;
  situacao?: string;
  categoria_id?: string;
  busca?: string;
  pagina?: number;
}

const BASE = "/admin/financeiro";

export const financeiroApi = {
  resumo: (signal?: AbortSignal) => api.get<ResumoFinanceiro>(`${BASE}/resumo`, signal),
  listar: (filtro: FiltroLancamentos, signal?: AbortSignal) =>
    api.get<Pagina<Lancamento>>(
      `${BASE}/lancamentos${montarQuery({
        tipo: filtro.tipo,
        situacao: filtro.situacao,
        categoria_id: filtro.categoria_id,
        busca: filtro.busca,
        pagina: filtro.pagina,
      })}`,
      signal,
    ),
  criar: (dados: NovoLancamento) => api.post<Lancamento>(`${BASE}/lancamentos`, dados),
  baixar: (id: number, pagoEm: string, valorPago: number | null) =>
    api.post<Lancamento>(`${BASE}/lancamentos/${id}/baixar`, {
      pago_em: pagoEm,
      valor_pago_centavos: valorPago,
    }),
  cancelar: (id: number, motivo: string) =>
    api.post<Lancamento>(`${BASE}/lancamentos/${id}/cancelar`, { motivo }),
  encerrarRecorrencia: (id: number) =>
    api.post<Lancamento>(`${BASE}/lancamentos/${id}/encerrar-recorrencia`),
  fluxo: (inicio: string, fim: string, agrupar: "dia" | "mes", signal?: AbortSignal) =>
    api.get<FluxoCaixa>(`${BASE}/fluxo-caixa${montarQuery({ inicio, fim, agrupar })}`, signal),
  dreMensal: (ano: number, signal?: AbortSignal) =>
    api.get<Dre[]>(`${BASE}/dre/mensal${montarQuery({ ano })}`, signal),
  categorias: (signal?: AbortSignal) =>
    api.get<CategoriaFinanceira[]>(`${BASE}/categorias`, signal),
  criarCategoria: (dados: Omit<CategoriaFinanceira, "id" | "codigo_sistema">) =>
    api.post<CategoriaFinanceira>(`${BASE}/categorias`, dados),
  fornecedores: (signal?: AbortSignal) => api.get<Fornecedor[]>(`${BASE}/fornecedores`, signal),
  criarFornecedor: (dados: Omit<Fornecedor, "id">) =>
    api.post<Fornecedor>(`${BASE}/fornecedores`, dados),
  configuracoes: (signal?: AbortSignal) =>
    api.get<ConfiguracoesFinanceiro>(`${BASE}/configuracoes`, signal),
  salvarConfiguracoes: (dados: ConfiguracoesFinanceiro) =>
    api.put<ConfiguracoesFinanceiro>(`${BASE}/configuracoes`, dados),
};

/** Data de hoje no formato do campo <input type="date"> (horário local). */
export function hojeIso(deslocamentoDias = 0): string {
  const data = new Date();
  data.setDate(data.getDate() + deslocamentoDias);
  const local = new Date(data.getTime() - data.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}
