import { useEffect, useRef } from "react";
import { Outlet, useLocation } from "react-router";

import { Cabecalho } from "./Cabecalho";
import { Rodape } from "./Rodape";

/**
 * Estrutura comum das páginas públicas e do cliente.
 *
 * Acessibilidade:
 *  - "Pular para o conteúdo" é o primeiro item focável (WCAG 2.4.1).
 *  - Ao trocar de página, o foco vai para o <main>, para o leitor de tela anunciar a nova página
 *    (em uma SPA o navegador não faz isso sozinho).
 */
export function LayoutPrincipal() {
  const { pathname } = useLocation();
  const refConteudo = useRef<HTMLElement>(null);
  const primeiraRenderizacao = useRef(true);

  useEffect(() => {
    if (primeiraRenderizacao.current) {
      primeiraRenderizacao.current = false;
      return;
    }
    refConteudo.current?.focus();
  }, [pathname]);

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#conteudo"
        className="sr-only z-50 rounded-md bg-secundaria-400 px-4 py-2 font-semibold text-slate-900 focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        Pular para o conteúdo
      </a>
      <Cabecalho />
      <main id="conteudo" ref={refConteudo} tabIndex={-1} className="flex-1 focus:outline-none">
        <Outlet />
      </main>
      <Rodape />
    </div>
  );
}
