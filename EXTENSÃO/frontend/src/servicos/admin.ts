import { api, montarQuery } from "./api";
import type { ClienteDetalhe, ClienteResumo, Pagina, RegistroAuditoria } from "./tipos";

export interface FiltroClientes {
  busca?: string;
  tipo_pessoa?: string;
  situacao?: string;
  pagina?: number;
}

export interface FiltroAuditoria {
  acao?: string;
  usuario_id?: string;
  pagina?: number;
}

export const admin = {
  listarClientes: (filtro: FiltroClientes, signal?: AbortSignal) =>
    api.get<Pagina<ClienteResumo>>(`/admin/clientes${montarQuery({ ...filtro })}`, signal),
  obterCliente: (id: number, signal?: AbortSignal) =>
    api.get<ClienteDetalhe>(`/admin/clientes/${id}`, signal),
  bloquearCliente: (id: number, motivo: string) =>
    api.post<ClienteDetalhe>(`/admin/clientes/${id}/bloquear`, { motivo }),
  desbloquearCliente: (id: number) => api.post<ClienteDetalhe>(`/admin/clientes/${id}/desbloquear`),
  listarAuditoria: (filtro: FiltroAuditoria, signal?: AbortSignal) =>
    api.get<Pagina<RegistroAuditoria>>(`/admin/auditoria${montarQuery({ ...filtro })}`, signal),
  listarAcoesAuditoria: (signal?: AbortSignal) =>
    api.get<string[]>("/admin/auditoria/acoes", signal),
};
