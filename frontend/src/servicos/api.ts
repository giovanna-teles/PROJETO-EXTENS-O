/**
 * Cliente HTTP da API Elicibelts.
 *
 * - Mesma origem: o cookie de sessão (httpOnly) é enviado automaticamente.
 * - Proteção CSRF: em requisições que alteram dados, envia no cabeçalho X-CSRF-Token o valor
 *   do cookie "elicibelts_csrf" (doc 05).
 * - Converte o formato padronizado de erro do back-end em `ErroApi`.
 */

export const PREFIXO_API = "/api/v1";
const COOKIE_CSRF = "elicibelts_csrf";
const METODOS_SEGUROS = new Set(["GET", "HEAD", "OPTIONS"]);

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

export function lerCookie(nome: string): string | null {
  const par = document.cookie.split("; ").find((item) => item.startsWith(`${nome}=`));
  return par ? decodeURIComponent(par.slice(nome.length + 1)) : null;
}

export async function requisitar<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const metodo = (opcoes.method ?? "GET").toUpperCase();
  const csrf = METODOS_SEGUROS.has(metodo) ? null : lerCookie(COOKIE_CSRF);

  let resposta: Response;
  try {
    resposta = await fetch(`${PREFIXO_API}${caminho}`, {
      credentials: "same-origin",
      ...opcoes,
      headers: {
        Accept: "application/json",
        // FormData (envio de arquivos) define o próprio Content-Type com o "boundary".
        ...(typeof opcoes.body === "string" ? { "Content-Type": "application/json" } : {}),
        ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        ...opcoes.headers,
      },
    });
  } catch (erro) {
    if (erro instanceof DOMException && erro.name === "AbortError") throw erro;
    throw new ErroApi(0, {
      erro: {
        codigo: "SEM_CONEXAO",
        mensagem: "Sem conexão com o servidor. Verifique sua internet e tente novamente.",
      },
    });
  }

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

export const api = {
  get: <T>(caminho: string, signal?: AbortSignal) => requisitar<T>(caminho, { signal }),
  post: <T>(caminho: string, corpo?: unknown) =>
    requisitar<T>(caminho, {
      method: "POST",
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    }),
  put: <T>(caminho: string, corpo: unknown) =>
    requisitar<T>(caminho, { method: "PUT", body: JSON.stringify(corpo) }),
  patch: <T>(caminho: string, corpo: unknown) =>
    requisitar<T>(caminho, { method: "PATCH", body: JSON.stringify(corpo) }),
  delete: <T>(caminho: string) => requisitar<T>(caminho, { method: "DELETE" }),
  enviarFormulario: <T>(caminho: string, formulario: FormData) =>
    requisitar<T>(caminho, { method: "POST", body: formulario }),
};

/** Monta a query string ignorando valores vazios. */
export function montarQuery(parametros: Record<string, string | number | null | undefined>) {
  const busca = new URLSearchParams();
  for (const [chave, valor] of Object.entries(parametros)) {
    if (valor !== null && valor !== undefined && valor !== "") busca.set(chave, String(valor));
  }
  const texto = busca.toString();
  return texto ? `?${texto}` : "";
}
