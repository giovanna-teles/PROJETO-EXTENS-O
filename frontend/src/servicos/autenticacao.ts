import { api } from "./api";
import type { Mensagem, RespostaLogin, UsuarioSessao } from "./tipos";

export interface DadosCadastroBase {
  nome: string;
  email: string;
  senha: string;
  telefone: string;
  aceite_termos: boolean;
}

export interface DadosCadastroPF extends DadosCadastroBase {
  tipo_pessoa: "PF";
  cpf: string;
  data_nascimento: string;
}

export interface DadosCadastroPJ extends DadosCadastroBase {
  tipo_pessoa: "PJ";
  cnpj: string;
  razao_social: string;
  nome_fantasia?: string;
  inscricao_estadual: string;
}

export const autenticacao = {
  obterSessao: (signal?: AbortSignal) =>
    api.get<{ usuario: UsuarioSessao | null }>("/auth/sessao", signal),
  cadastrar: (dados: DadosCadastroPF | DadosCadastroPJ) =>
    api.post<RespostaLogin>("/auth/cadastro", dados),
  entrar: (dados: { email: string; senha: string; codigo_2fa?: string }) =>
    api.post<RespostaLogin>("/auth/entrar", dados),
  sair: () => api.post<Mensagem>("/auth/sair"),
  /** Ambiente de teste local: o servidor informa se o gerador de código 2FA está ligado. */
  gerador2faDisponivel: () => api.get<{ disponivel: boolean }>("/auth/gerador-2fa-teste"),
  gerarCodigo2faTeste: (dados: { email: string; senha: string }) =>
    api.post<{ codigo: string; valido_por_segundos: number }>("/auth/gerador-2fa-teste", dados),
  confirmarEmail: (token: string) => api.post<Mensagem>("/auth/confirmar-email", { token }),
  reenviarConfirmacao: () => api.post<Mensagem>("/auth/reenviar-confirmacao"),
  esqueciSenha: (email: string) => api.post<Mensagem>("/auth/esqueci-senha", { email }),
  redefinirSenha: (token: string, nova_senha: string) =>
    api.post<Mensagem>("/auth/redefinir-senha", { token, nova_senha }),
  trocarSenha: (senha_atual: string, nova_senha: string) =>
    api.post<Mensagem>("/auth/trocar-senha", { senha_atual, nova_senha }),
};
