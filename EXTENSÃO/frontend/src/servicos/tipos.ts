/** Tipos compartilhados com a API (espelham os esquemas Pydantic do back-end). */

export type Perfil = "ADMIN" | "CLIENTE";
export type TipoPessoa = "PF" | "PJ";

export interface UsuarioSessao {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  tipo_pessoa: TipoPessoa | null;
  email_confirmado: boolean;
}

export interface RespostaLogin {
  requer_2fa: boolean;
  usuario: UsuarioSessao | null;
}

export interface Mensagem {
  mensagem: string;
}

export interface Pagina<T> {
  itens: T[];
  total: number;
  pagina: number;
  tamanho: number;
  total_paginas: number;
}

export interface PerfilCompleto {
  id: number;
  tipo_pessoa: TipoPessoa | null;
  nome: string;
  email: string;
  email_confirmado_em: string | null;
  telefone: string;
  cpf: string | null;
  data_nascimento: string | null;
  cnpj: string | null;
  razao_social: string | null;
  nome_fantasia: string | null;
  inscricao_estadual: string | null;
  criado_em: string;
}

export interface Endereco {
  id: number;
  apelido: string | null;
  destinatario: string;
  cep: string;
  logradouro: string;
  numero: string;
  complemento: string | null;
  bairro: string;
  cidade: string;
  uf: string;
  codigo_ibge: string | null;
  eh_principal: boolean;
}

export type EnderecoEntrada = Omit<Endereco, "id" | "eh_principal">;

export interface EnderecoCep {
  cep: string;
  logradouro: string;
  bairro: string;
  cidade: string;
  uf: string;
  codigo_ibge: string | null;
}

export interface ClienteResumo {
  id: number;
  tipo_pessoa: TipoPessoa | null;
  nome: string;
  razao_social: string | null;
  email: string;
  cpf: string | null;
  cnpj: string | null;
  telefone: string;
  email_confirmado_em: string | null;
  eh_bloqueado: boolean;
  ultimo_login_em: string | null;
  criado_em: string;
}

export interface ClienteDetalhe extends ClienteResumo {
  data_nascimento: string | null;
  nome_fantasia: string | null;
  inscricao_estadual: string | null;
  motivo_bloqueio: string | null;
  tentativas_login_falhas: number;
  bloqueado_ate: string | null;
  enderecos: Endereco[];
}

export interface RegistroAuditoria {
  id: number;
  usuario_id: number | null;
  acao: string;
  entidade: string | null;
  entidade_id: string | null;
  dados_antes: Record<string, unknown> | null;
  dados_depois: Record<string, unknown> | null;
  ip: string | null;
  id_correlacao: string | null;
  criado_em: string;
}
