import {
  createContext,
  startTransition,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";

import { autenticacao } from "../servicos/autenticacao";
import type { UsuarioSessao } from "../servicos/tipos";

interface ValorSessao {
  usuario: UsuarioSessao | null;
  carregando: boolean;
  definirUsuario: (usuario: UsuarioSessao | null) => void;
  recarregar: () => Promise<void>;
  sair: (aoConcluir?: () => void) => Promise<void>;
}

const SessaoContexto = createContext<ValorSessao | null>(null);

/** Mantém o usuário logado disponível para toda a aplicação. */
export function ProvedorSessao({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<UsuarioSessao | null>(null);
  const [carregando, setCarregando] = useState(true);

  const recarregar = useCallback(async () => {
    try {
      const resposta = await autenticacao.obterSessao();
      setUsuario(resposta.usuario);
    } catch {
      setUsuario(null);
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void recarregar();
  }, [recarregar]);

  /**
   * Encerra a sessão. `aoConcluir` (ex.: navegar para a home) roda na MESMA transição que limpa
   * o usuário — assim as rotas protegidas não reagem antes da navegação.
   */
  const sair = useCallback(async (aoConcluir?: () => void) => {
    try {
      await autenticacao.sair();
    } catch {
      // Mesmo se a API falhar (ex.: sessão já expirada), o navegador deixa de considerar logado.
    }
    startTransition(() => {
      aoConcluir?.();
      setUsuario(null);
    });
  }, []);

  const valor = useMemo(
    () => ({ usuario, carregando, definirUsuario: setUsuario, recarregar, sair }),
    [usuario, carregando, recarregar, sair],
  );
  return <SessaoContexto.Provider value={valor}>{children}</SessaoContexto.Provider>;
}

export function useSessao(): ValorSessao {
  const valor = useContext(SessaoContexto);
  if (!valor) throw new Error("useSessao precisa estar dentro de <ProvedorSessao>.");
  return valor;
}
