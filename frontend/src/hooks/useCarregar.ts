import { useCallback, useEffect, useState } from "react";

import { mensagemErro } from "../utilitarios/erros";

interface Estado<T> {
  dados: T | null;
  erro: string | null;
  carregando: boolean;
}

/**
 * Carrega dados da API ao montar o componente (e quando `dependencias` mudam).
 * Cancela a requisição anterior se o componente sair da tela ou os filtros mudarem.
 */
export function useCarregar<T>(
  carregar: (signal: AbortSignal) => Promise<T>,
  dependencias: readonly unknown[],
) {
  const [estado, setEstado] = useState<Estado<T>>({ dados: null, erro: null, carregando: true });
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    const controle = new AbortController();
    setEstado((anterior) => ({ ...anterior, carregando: true, erro: null }));
    carregar(controle.signal)
      .then((dados) => setEstado({ dados, erro: null, carregando: false }))
      .catch((erro: unknown) => {
        if (erro instanceof DOMException && erro.name === "AbortError") return;
        setEstado({ dados: null, erro: mensagemErro(erro), carregando: false });
      });
    return () => controle.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- dependências explícitas do chamador
  }, [...dependencias, versao]);

  const recarregar = useCallback(() => setVersao((v) => v + 1), []);
  const definirDados = useCallback(
    (dados: T) => setEstado({ dados, erro: null, carregando: false }),
    [],
  );
  return { ...estado, recarregar, definirDados };
}
