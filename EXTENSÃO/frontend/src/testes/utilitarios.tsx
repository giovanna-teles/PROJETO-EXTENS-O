import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import type { Mock } from "vitest";

import { App } from "../App";
import { ProvedorCarrinho } from "../contexto/CarrinhoContexto";
import { ProvedorSessao } from "../contexto/SessaoContexto";
import type { UsuarioSessao } from "../servicos/tipos";

/** Renderiza dentro de um roteador em memória, na rota informada. */
export function renderizarComRota(elemento: ReactElement, rota = "/") {
  return render(
    <MemoryRouter initialEntries={[rota]}>
      <ProvedorSessao>
        <ProvedorCarrinho>{elemento}</ProvedorCarrinho>
      </ProvedorSessao>
    </MemoryRouter>,
  );
}

export function renderizarApp(rota = "/") {
  return renderizarComRota(<App />, rota);
}

export function resposta(status: number, corpo: unknown): Response {
  return new Response(status === 204 ? null : JSON.stringify(corpo), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** Substitui o fetch global por uma resposta fixa (para qualquer URL). */
export function simularFetch(status: number, corpo: unknown) {
  const simulado = vi.fn().mockImplementation(() => Promise.resolve(resposta(status, corpo)));
  vi.stubGlobal("fetch", simulado);
  return simulado;
}

type Responder = (init: RequestInit | undefined) => Response;

export const SAUDE_OK = { status: "ok", versao: "0.2.0", banco: "ok" };

/**
 * Simula a API por rota: chave = "MÉTODO /caminho" (sem /api/v1).
 * Rotas não mapeadas respondem 404. Saúde e sessão anônima já vêm configuradas.
 */
export function simularApi(rotas: Record<string, unknown>): Mock {
  const padrao: Record<string, unknown> = {
    "GET /saude": SAUDE_OK,
    "GET /auth/sessao": { usuario: null },
    "GET /catalogo/vitrine": { destaques: [], promocoes: [], categorias: [] },
    "GET /catalogo/filtros": { categorias: [], marcas: [], perfis: [] },
    ...rotas,
  };
  const simulado = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
    const metodo = (init?.method ?? "GET").toUpperCase();
    const caminho = url.replace("/api/v1", "").split("?")[0] ?? "";
    const alvo = padrao[`${metodo} ${caminho}`];
    if (alvo === undefined) return Promise.resolve(resposta(404, {}));
    if (typeof alvo === "function") return Promise.resolve((alvo as Responder)(init));
    return Promise.resolve(resposta(200, alvo));
  });
  vi.stubGlobal("fetch", simulado);
  return simulado;
}

export const CLIENTE_LOGADO: UsuarioSessao = {
  id: 1,
  nome: "Maria da Silva",
  email: "maria@exemplo.com.br",
  perfil: "CLIENTE",
  tipo_pessoa: "PF",
  email_confirmado: true,
};

export const ADMIN_LOGADO: UsuarioSessao = {
  id: 99,
  nome: "Administrador",
  email: "admin@elicibelts.com.br",
  perfil: "ADMIN",
  tipo_pessoa: null,
  email_confirmado: true,
};

/** Corpo enviado na última chamada (com corpo) para a rota informada. */
export function corpoEnviado(simulado: Mock, caminho: string): unknown {
  const chamadas = simulado.mock.calls as [string, RequestInit | undefined][];
  const chamada = chamadas.filter(([url, init]) => url.includes(caminho) && init?.body).pop();
  const init = chamada?.[1];
  return init?.body ? JSON.parse(String(init.body)) : undefined;
}

/** Quantas vezes a rota foi chamada. */
export function contarChamadas(simulado: Mock, caminho: string): number {
  const chamadas = simulado.mock.calls as [string, RequestInit | undefined][];
  return chamadas.filter(([url]) => url.includes(caminho)).length;
}
