import { api, montarQuery } from "./api";
import type { PosVendaAdmin, PosVendaCliente } from "./posvenda";
import type { Pagina } from "./tipos";

export type StatusPedido =
  | "AGUARDANDO_PAGAMENTO"
  | "PAGO"
  | "EM_SEPARACAO"
  | "ENVIADO"
  | "ENTREGUE"
  | "CANCELADO"
  | "DEVOLVIDO";

export type StatusPagamento =
  "PENDENTE" | "EM_ANALISE" | "APROVADO" | "RECUSADO" | "CANCELADO" | "ESTORNADO";

export interface FormaPagamento {
  codigo: string;
  nome: string;
  descricao: string;
  percentual_desconto: number;
}

export interface ItemPedidoDetalhe {
  id: number;
  produto_id: number;
  sku: string;
  nome: string;
  quantidade: number;
  preco_unitario_centavos: number;
  percentual_desconto_quantidade: number;
  preco_unitario_final_centavos: number;
  desconto_cupom_centavos: number;
  total_centavos: number;
}

export interface EventoHistorico {
  status_anterior: string | null;
  status_novo: StatusPedido;
  observacao: string | null;
  criado_em: string;
}

export interface InstrucoesPagamento {
  pix_chave?: string | null;
  pix_titular?: string | null;
  transferencia?: string | null;
  pix_copia_e_cola?: string;
}

export interface PagamentoPedido {
  metodo: string;
  status: StatusPagamento;
  valor_centavos: number;
  instrucoes: InstrucoesPagamento | null;
  comprovante_enviado: boolean;
  comprovante_enviado_em: string | null;
  aprovado_em: string | null;
}

export interface Pedido {
  numero: string;
  status: StatusPedido;
  status_nome: string;
  criado_em: string;
  expira_em: string | null;
  pago_em: string | null;
  enviado_em: string | null;
  entregue_em: string | null;
  cancelado_em: string | null;
  motivo_cancelamento: string | null;
  itens: ItemPedidoDetalhe[];
  entrega: {
    destinatario: string;
    cep: string;
    logradouro: string;
    numero: string;
    complemento: string | null;
    bairro: string;
    cidade: string;
    uf: string;
  };
  frete_servico: string;
  frete_transportadora: string;
  prazo_entrega_dias_uteis: number;
  subtotal_bruto_centavos: number;
  desconto_quantidade_centavos: number;
  subtotal_centavos: number;
  cupom_codigo: string | null;
  desconto_cupom_centavos: number;
  desconto_pagamento_centavos: number;
  frete_centavos: number;
  total_centavos: number;
  forma_pagamento: string;
  pagamento: PagamentoPedido | null;
  historico: EventoHistorico[];
  pode_cancelar: boolean;
  pode_enviar_comprovante: boolean;
  posvenda: PosVendaCliente;
}

export interface PedidoResumo {
  numero: string;
  status: StatusPedido;
  status_nome: string;
  criado_em: string;
  total_centavos: number;
  quantidade_itens: number;
  forma_pagamento: string;
  pagamento_status: StatusPagamento | null;
}

export interface PedidoAdmin extends Pedido {
  id: number;
  cliente: {
    id: number;
    nome: string;
    tipo_pessoa: "PF" | "PJ" | null;
    documento: string | null;
    email: string;
    telefone: string;
  };
  observacao_interna: string | null;
  pagamento_id: number | null;
  proximos_status: StatusPedido[];
  simulacao_disponivel: boolean;
  posvenda_admin: PosVendaAdmin;
}

export interface PedidoAdminResumo extends PedidoResumo {
  id: number;
  cliente_nome: string;
  cliente_email: string;
}

export interface NovoPedido {
  endereco_id: number;
  opcao_frete: string;
  forma_pagamento: string;
  chave_idempotencia: string;
}

export interface ConfiguracoesPagamento {
  pix_manual_ativo: boolean;
  pix_chave: string | null;
  pix_titular: string | null;
  transferencia_ativa: boolean;
  transferencia_instrucoes: string | null;
  pix_automatico_ativo: boolean;
  desconto_pix_percentual: number;
  expiracao_pix_minutos: number;
  expiracao_transferencia_horas: number;
  gateway_disponivel?: boolean;
}

export const NOMES_FORMA_PAGAMENTO: Record<string, string> = {
  PIX: "Pix",
  PIX_MANUAL: "Pix (chave)",
  TRANSFERENCIA: "Transferência bancária",
};

export const NOMES_STATUS_PAGAMENTO: Record<StatusPagamento, string> = {
  PENDENTE: "Aguardando pagamento",
  EM_ANALISE: "Comprovante em análise",
  APROVADO: "Aprovado",
  RECUSADO: "Recusado",
  CANCELADO: "Cancelado",
  ESTORNADO: "Estornado",
};

export const NOMES_STATUS_PEDIDO: Record<StatusPedido, string> = {
  AGUARDANDO_PAGAMENTO: "Aguardando pagamento",
  PAGO: "Pago",
  EM_SEPARACAO: "Em separação",
  ENVIADO: "Enviado",
  ENTREGUE: "Entregue",
  CANCELADO: "Cancelado",
  DEVOLVIDO: "Devolvido",
};

/** Chave aleatória por tentativa de compra: o servidor não cria pedido duplicado. */
export function novaChaveIdempotencia(): string {
  return crypto.randomUUID();
}

export const pedidosApi = {
  criar: (dados: NovoPedido) => api.post<Pedido>("/pedidos", dados),
  listar: (pagina: number, signal?: AbortSignal) =>
    api.get<Pagina<PedidoResumo>>(`/pedidos${montarQuery({ pagina, tamanho: 10 })}`, signal),
  obter: (numero: string, signal?: AbortSignal) =>
    api.get<Pedido>(`/pedidos/${encodeURIComponent(numero)}`, signal),
  cancelar: (numero: string) => api.post<Pedido>(`/pedidos/${encodeURIComponent(numero)}/cancelar`),
  enviarComprovante: (numero: string, arquivo: File) => {
    const formulario = new FormData();
    formulario.append("arquivo", arquivo);
    return api.enviarFormulario<Pedido>(
      `/pedidos/${encodeURIComponent(numero)}/comprovante`,
      formulario,
    );
  },
};

export interface FiltroPedidosAdmin {
  status?: string;
  busca?: string;
  pagamento_em_analise?: boolean;
  pagina?: number;
}

export const adminPedidos = {
  listar: (filtro: FiltroPedidosAdmin, signal?: AbortSignal) =>
    api.get<Pagina<PedidoAdminResumo>>(
      `/admin/pedidos${montarQuery({
        status: filtro.status,
        busca: filtro.busca,
        pagamento_em_analise: filtro.pagamento_em_analise ? "true" : null,
        pagina: filtro.pagina,
      })}`,
      signal,
    ),
  obter: (id: number, signal?: AbortSignal) => api.get<PedidoAdmin>(`/admin/pedidos/${id}`, signal),
  confirmarPagamento: (id: number, observacao: string | null) =>
    api.post<PedidoAdmin>(`/admin/pedidos/${id}/confirmar-pagamento`, { observacao }),
  alterarStatus: (
    id: number,
    status: "EM_SEPARACAO" | "CANCELADO" | "ENVIADO" | "ENTREGUE",
    observacao: string | null,
  ) => api.post<PedidoAdmin>(`/admin/pedidos/${id}/status`, { status, observacao }),
  salvarObservacao: (id: number, texto: string | null) =>
    api.put<PedidoAdmin>(`/admin/pedidos/${id}/observacao`, { texto }),
  simularPagamento: (id: number, status: "APROVADO" | "RECUSADO") =>
    api.post<PedidoAdmin>(`/admin/pedidos/${id}/simular-pagamento`, { status }),
  urlComprovante: (id: number) => `/api/v1/admin/pedidos/${id}/comprovante`,

  configuracoes: (signal?: AbortSignal) =>
    api.get<ConfiguracoesPagamento>("/admin/configuracoes/pagamento", signal),
  salvarConfiguracoes: (dados: ConfiguracoesPagamento) =>
    api.put<ConfiguracoesPagamento>("/admin/configuracoes/pagamento", dados),
};
