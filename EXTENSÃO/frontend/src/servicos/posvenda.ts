import { api, montarQuery, PREFIXO_API } from "./api";
import type { Pedido, PedidoAdmin } from "./pedidos";
import type { Pagina } from "./tipos";

/** Etapa 6 — NF-e, envio, estornos e devoluções. */

export type StatusDevolucao =
  "SOLICITADA" | "APROVADA" | "PRODUTO_RECEBIDO" | "ESTORNADA" | "RECUSADA";

export interface NotaFiscal {
  id: number;
  tipo: "SAIDA" | "DEVOLUCAO";
  numero: number | null;
  serie: number | null;
  chave_acesso: string | null;
  status: "PROCESSANDO" | "AUTORIZADA" | "REJEITADA" | "CANCELADA";
  autorizada_em: string | null;
  tem_xml: boolean;
  tem_danfe: boolean;
}

export interface NotaFiscalAdmin extends NotaFiscal {
  provedor: "SIMULADO" | "MANUAL" | string;
  mensagem: string | null;
  cancelada_em: string | null;
  justificativa_cancelamento: string | null;
  cancelavel_ate: string | null;
}

export interface EventoRastreio {
  data?: string;
  descricao: string;
}

export interface Envio {
  transportadora: string;
  servico: string;
  codigo_rastreio: string | null;
  url_rastreio: string | null;
  status: "AGUARDANDO_POSTAGEM" | "POSTADO" | "ENTREGUE";
  eventos_rastreio: EventoRastreio[];
  postado_em: string | null;
  entregue_em: string | null;
}

export interface EnvioAdmin extends Envio {
  provedor: "MANUAL" | "SIMULADO" | "MELHOR_ENVIO" | string;
  custo_real_centavos: number | null;
  tem_etiqueta: boolean;
  etiqueta_url: string | null;
  rastreio_atualizado_em: string | null;
}

export interface Estorno {
  id: number;
  devolucao_id: number | null;
  valor_centavos: number;
  metodo: "PIX_MANUAL" | "GATEWAY";
  status: "PENDENTE" | "CONCLUIDO";
  concluido_em: string | null;
  aguardando_chave_pix: boolean;
  tem_comprovante: boolean;
}

export interface EstornoAdmin extends Estorno {
  motivo: string;
  chave_pix: string | null;
}

export interface ItemDevolucao {
  id: number;
  item_pedido_id: number;
  sku: string;
  nome: string;
  quantidade: number;
  destino: "VENDAVEL" | "AVARIADO" | null;
}

export interface Devolucao {
  id: number;
  tipo: "ARREPENDIMENTO" | "DEFEITO";
  status: StatusDevolucao;
  status_nome: string;
  motivo: string;
  data_constatacao: string | null;
  itens: ItemDevolucao[];
  instrucoes_envio: string | null;
  justificativa_recusa: string | null;
  valor_estorno_centavos: number | null;
  criado_em: string;
  aprovada_em: string | null;
  recebido_em: string | null;
  estornado_em: string | null;
}

export interface DevolucaoAdmin extends Devolucao {
  valor_sugerido_centavos: number | null;
}

export interface PosVendaCliente {
  envio: Envio | null;
  notas_fiscais: NotaFiscal[];
  estornos: Estorno[];
  devolucoes: Devolucao[];
  cancelamento_exige_chave_pix: boolean;
  pode_solicitar_devolucao: boolean;
  arrependimento_ate: string | null;
  itens_devolviveis: { item_pedido_id: number; quantidade: number }[];
  devolucao_exige_chave_pix: boolean;
}

export interface AcoesAdmin {
  emissor_nfe: string | null;
  pode_emitir_nfe: boolean;
  pode_anexar_nfe_venda: boolean;
  pode_anexar_nfe_devolucao: boolean;
  emissor_etiquetas: string | null;
  pode_gerar_etiqueta: boolean;
  pode_informar_rastreio: boolean;
  pode_atualizar_rastreio: boolean;
}

export interface PosVendaAdmin {
  envio: EnvioAdmin | null;
  notas_fiscais: NotaFiscalAdmin[];
  estornos: EstornoAdmin[];
  devolucoes: DevolucaoAdmin[];
  acoes: AcoesAdmin;
  alertas: string[];
}

export interface SolicitacaoDevolucao {
  tipo: "ARREPENDIMENTO" | "DEFEITO";
  motivo: string;
  data_constatacao: string | null;
  itens: { item_pedido_id: number; quantidade: number }[];
  chave_pix: string | null;
}

export interface RastreioManual {
  transportadora: string;
  servico: string;
  codigo_rastreio: string;
  url_rastreio: string | null;
  custo_real_centavos: number | null;
}

export interface DevolucaoResumo {
  id: number;
  pedido_id: number;
  pedido_numero: string;
  cliente_nome: string;
  tipo: "ARREPENDIMENTO" | "DEFEITO";
  status: StatusDevolucao;
  status_nome: string;
  quantidade_itens: number;
  criado_em: string;
}

export interface EstornoPendente {
  id: number;
  pedido_id: number;
  pedido_numero: string;
  cliente_nome: string;
  valor_centavos: number;
  metodo: "PIX_MANUAL" | "GATEWAY";
  motivo: string;
  aguardando_chave_pix: boolean;
  criado_em: string;
}

export interface PendenciasPosVenda {
  devolucoes_solicitadas: number;
  estornos_pendentes: number;
}

export interface DadosEmpresa {
  razao_social: string | null;
  nome_fantasia: string | null;
  cnpj: string | null;
  inscricao_estadual: string | null;
  regime_tributario: "SIMPLES_NACIONAL" | "SIMPLES_EXCESSO_SUBLIMITE" | "REGIME_NORMAL" | null;
  telefone: string | null;
  email_atendimento: string | null;
  cep: string | null;
  logradouro: string | null;
  numero: string | null;
  complemento: string | null;
  bairro: string | null;
  cidade: string | null;
  uf: string | null;
  nfe_serie: number;
  dados_completos?: boolean;
  provedor_nfe?: string;
}

export type EmpresaPublica = Omit<
  DadosEmpresa,
  "inscricao_estadual" | "regime_tributario" | "nfe_serie" | "dados_completos" | "provedor_nfe"
>;

export const NOMES_TIPO_DEVOLUCAO = {
  ARREPENDIMENTO: "Arrependimento (7 dias)",
  DEFEITO: "Defeito",
} as const;

export const NOMES_STATUS_ENVIO: Record<Envio["status"], string> = {
  AGUARDANDO_POSTAGEM: "Aguardando postagem",
  POSTADO: "Em trânsito",
  ENTREGUE: "Entregue",
};

export const NOMES_STATUS_DEVOLUCAO: Record<StatusDevolucao, string> = {
  SOLICITADA: "Solicitada",
  APROVADA: "Aprovada",
  PRODUTO_RECEBIDO: "Produto recebido",
  ESTORNADA: "Estornada",
  RECUSADA: "Recusada",
};

const cli = (numero: string) => `/pedidos/${encodeURIComponent(numero)}`;

export const posVendaApi = {
  cancelar: (numero: string, chavePix: string | null) =>
    api.post<Pedido>(`${cli(numero)}/cancelar`, chavePix ? { chave_pix: chavePix } : undefined),
  informarChavePix: (numero: string, estornoId: number, chavePix: string) =>
    api.post<Pedido>(`${cli(numero)}/estornos/${estornoId}/chave-pix`, { chave_pix: chavePix }),
  solicitarDevolucao: (numero: string, dados: SolicitacaoDevolucao) =>
    api.post<Pedido>(`${cli(numero)}/devolucoes`, dados),
  urlNota: (numero: string, notaId: number, formato: "xml" | "danfe") =>
    `${PREFIXO_API}${cli(numero)}/notas/${notaId}/${formato}`,
  urlComprovanteEstorno: (numero: string, estornoId: number) =>
    `${PREFIXO_API}${cli(numero)}/estornos/${estornoId}/comprovante`,
  empresa: (signal?: AbortSignal) => api.get<EmpresaPublica>("/configuracoes/empresa", signal),
};

const adm = (id: number) => `/admin/pedidos/${id}`;

export const adminPosVenda = {
  alterarStatus: (
    id: number,
    status: "EM_SEPARACAO" | "CANCELADO" | "ENVIADO" | "ENTREGUE",
    observacao: string | null,
  ) => api.post<PedidoAdmin>(`${adm(id)}/status`, { status, observacao }),
  emitirNfe: (id: number) => api.post<PedidoAdmin>(`${adm(id)}/nfe/emitir`),
  anexarNfe: (id: number, tipo: "SAIDA" | "DEVOLUCAO", xml: File, danfe: File | null) => {
    const formulario = new FormData();
    formulario.append("tipo", tipo);
    formulario.append("xml", xml);
    if (danfe) formulario.append("danfe", danfe);
    return api.enviarFormulario<PedidoAdmin>(`${adm(id)}/nfe/anexar`, formulario);
  },
  cancelarNfe: (id: number, notaId: number, justificativa: string) =>
    api.post<PedidoAdmin>(`${adm(id)}/nfe/${notaId}/cancelar`, { justificativa }),
  urlNota: (id: number, notaId: number, formato: "xml" | "danfe") =>
    `${PREFIXO_API}${adm(id)}/notas/${notaId}/${formato}`,
  gerarEtiqueta: (id: number) => api.post<PedidoAdmin>(`${adm(id)}/envio/etiqueta`),
  urlEtiqueta: (id: number) => `${PREFIXO_API}${adm(id)}/envio/etiqueta`,
  informarRastreio: (id: number, dados: RastreioManual) =>
    api.put<PedidoAdmin>(`${adm(id)}/envio`, dados),
  atualizarRastreio: (id: number) => api.post<PedidoAdmin>(`${adm(id)}/envio/rastreio`),
  concluirEstorno: (id: number, estornoId: number, comprovante: File | null) => {
    const formulario = new FormData();
    if (comprovante) formulario.append("comprovante", comprovante);
    return api.enviarFormulario<PedidoAdmin>(
      `${adm(id)}/estornos/${estornoId}/concluir`,
      formulario,
    );
  },
  urlComprovanteEstorno: (id: number, estornoId: number) =>
    `${PREFIXO_API}${adm(id)}/estornos/${estornoId}/comprovante`,
  aprovarDevolucao: (id: number, devolucaoId: number, instrucoes: string, valor: number | null) =>
    api.post<PedidoAdmin>(`${adm(id)}/devolucoes/${devolucaoId}/aprovar`, {
      instrucoes_envio: instrucoes,
      valor_estorno_centavos: valor,
    }),
  recusarDevolucao: (id: number, devolucaoId: number, justificativa: string) =>
    api.post<PedidoAdmin>(`${adm(id)}/devolucoes/${devolucaoId}/recusar`, { justificativa }),
  receberDevolucao: (
    id: number,
    devolucaoId: number,
    itens: { item_id: number; destino: "VENDAVEL" | "AVARIADO" }[],
  ) => api.post<PedidoAdmin>(`${adm(id)}/devolucoes/${devolucaoId}/receber`, { itens }),

  listarDevolucoes: (status: string | undefined, pagina: number, signal?: AbortSignal) =>
    api.get<Pagina<DevolucaoResumo>>(`/admin/devolucoes${montarQuery({ status, pagina })}`, signal),
  estornosPendentes: (signal?: AbortSignal) =>
    api.get<EstornoPendente[]>("/admin/estornos/pendentes", signal),
  pendencias: (signal?: AbortSignal) =>
    api.get<PendenciasPosVenda>("/admin/posvenda/pendencias", signal),

  empresa: (signal?: AbortSignal) => api.get<DadosEmpresa>("/admin/configuracoes/empresa", signal),
  salvarEmpresa: (dados: DadosEmpresa) =>
    api.put<DadosEmpresa>("/admin/configuracoes/empresa", dados),
};
