import { api, PREFIXO_API } from "./api";
import type { Endereco, EnderecoCep, EnderecoEntrada, Mensagem, PerfilCompleto } from "./tipos";

export const URL_EXPORTAR_DADOS = `${PREFIXO_API}/minha-conta/exportar`;

export const minhaConta = {
  obterPerfil: (signal?: AbortSignal) => api.get<PerfilCompleto>("/minha-conta", signal),
  atualizarPerfil: (dados: Partial<PerfilCompleto>) =>
    api.patch<PerfilCompleto>("/minha-conta", dados),
  listarEnderecos: (signal?: AbortSignal) => api.get<Endereco[]>("/minha-conta/enderecos", signal),
  criarEndereco: (dados: EnderecoEntrada) => api.post<Endereco>("/minha-conta/enderecos", dados),
  atualizarEndereco: (id: number, dados: EnderecoEntrada) =>
    api.put<Endereco>(`/minha-conta/enderecos/${id}`, dados),
  removerEndereco: (id: number) => api.delete<undefined>(`/minha-conta/enderecos/${id}`),
  definirPrincipal: (id: number) => api.post<Endereco>(`/minha-conta/enderecos/${id}/principal`),
  excluirConta: (senha: string) => api.post<Mensagem>("/minha-conta/excluir", { senha }),
};

export function buscarCep(cep: string, signal?: AbortSignal) {
  return api.get<EnderecoCep>(`/cep/${cep.replace(/\D/g, "")}`, signal);
}
