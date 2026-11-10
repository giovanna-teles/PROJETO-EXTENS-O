/**
 * Cliente HTTP da API Elicibelts.
 *
 * - Usa a mesma origem (cookies de sessão httpOnly são enviados automaticamente).
 * - Converte o formato padronizado de erro do back-end em `ErroApi`.
 */

export const PREFIXO_API = "/api/v1";

export interface DetalheErro {
  campo: string;
  mensagem: string;
}

interface CorpoErro {
  erro?: {
    codigo?: string;
    mensagem?: string;
    id_correlacao?: string | null;
    detalhes?: DetalheErro[];
  };
}

export class ErroApi extends Error {
  readonly status: number;
  readonly codigo: string;
  readonly idCorrelacao: string | null;
  readonly detalhes: DetalheErro[];

  constructor(status: number, corpo: CorpoErro) {
    super(corpo.erro?.mensagem ?? "Não foi possível concluir a operação. Tente novamente.");
    this.name = "ErroApi";
    this.status = status;
    this.codigo = corpo.erro?.codigo ?? "ERRO_DESCONHECIDO";
    this.idCorrelacao = corpo.erro?.id_correlacao ?? null;
    this.detalhes = corpo.erro?.detalhes ?? [];
  }
}

export async function requisitar<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const resposta = await fetch(`${PREFIXO_API}${caminho}`, {
    credentials: "same-origin",
    ...opcoes,
    headers: {
      Accept: "application/json",
      ...(opcoes.body ? { "Content-Type": "application/json" } : {}),
      ...opcoes.headers,
    },
  });

  if (!resposta.ok) {
    let corpo: CorpoErro = {};
    try {
      corpo = (await resposta.json()) as CorpoErro;
    } catch {
      // Resposta sem JSON (ex.: servidor fora do ar) — usa a mensagem genérica.
    }
    throw new ErroApi(resposta.status, corpo);
  }

  if (resposta.status === 204) return undefined as T;
  return (await resposta.json()) as T;
}
