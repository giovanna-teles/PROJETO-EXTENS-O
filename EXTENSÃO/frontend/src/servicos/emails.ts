import { api, montarQuery } from "./api";
import type { Pagina } from "./tipos";

/** Etapa 7 — fila de e-mails automáticos (EM-03..EM-12). */

export type StatusEmail = "PENDENTE" | "ENVIANDO" | "ENVIADO" | "FALHOU";

export interface EmailSaida {
  id: number;
  evento: string;
  destinatario: string;
  assunto: string;
  pedido_id: number | null;
  status: StatusEmail;
  tentativas: number;
  proxima_tentativa_em: string | null;
  ultimo_erro: string | null;
  enviado_em: string | null;
  criado_em: string;
}

export interface SituacaoEmails {
  provedor: string;
  envio_real: boolean;
  remetente: string;
  falhas: number;
}

export const NOMES_STATUS_EMAIL: Record<StatusEmail, string> = {
  PENDENTE: "Na fila",
  ENVIANDO: "Enviando",
  ENVIADO: "Enviado",
  FALHOU: "Falhou",
};

export const NOMES_EVENTO: Record<string, string> = {
  "EM-03": "Pedido recebido",
  "EM-04": "Pagamento aprovado",
  "EM-05": "Pedido enviado",
  "EM-06": "Pedido entregue",
  "EM-07": "Cancelamento / estorno",
  "EM-08": "Devolução",
  "EM-09": "Novo pedido (admin)",
  "EM-10": "Pagamento aprovado (admin)",
  "EM-11": "Estoque baixo (admin)",
  "EM-12": "Cancelamento/devolução (admin)",
  TESTE: "Teste",
};

export const adminEmails = {
  situacao: (signal?: AbortSignal) => api.get<SituacaoEmails>("/admin/emails/situacao", signal),
  listar: (status: string | undefined, pagina: number, signal?: AbortSignal) =>
    api.get<Pagina<EmailSaida>>(`/admin/emails${montarQuery({ status, pagina })}`, signal),
  reenviar: (id: number) => api.post<EmailSaida>(`/admin/emails/${id}/reenviar`),
  enviarTeste: () => api.post<{ mensagem: string }>("/admin/emails/teste"),
};
