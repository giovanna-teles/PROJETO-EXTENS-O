import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { ReactNode } from "react";

import { carrinhoApi } from "../servicos/carrinho";
import type { ItemPedido, ResumoCarrinho } from "../servicos/carrinho";
import { useSessao } from "./SessaoContexto";

/**
 * Carrinho da loja.
 *  - Cliente logado: salvo no servidor (acompanha a conta em qualquer aparelho).
 *  - Visitante: guardado neste navegador; ao entrar na conta, é unido ao carrinho salvo.
 * Os VALORES vêm sempre do servidor — o navegador guarda apenas produto e quantidade.
 */

const CHAVE_LOCAL = "elicibelts_carrinho";

function lerLocal(): ItemPedido[] {
  try {
    const dados = JSON.parse(localStorage.getItem(CHAVE_LOCAL) ?? "[]") as unknown;
    return Array.isArray(dados)
      ? dados.filter(
          (i): i is ItemPedido =>
            typeof i?.produto_id === "number" &&
            typeof i?.quantidade === "number" &&
            i.quantidade > 0,
        )
      : [];
  } catch {
    return [];
  }
}

function gravarLocal(itens: ItemPedido[]) {
  try {
    if (itens.length) localStorage.setItem(CHAVE_LOCAL, JSON.stringify(itens));
    else localStorage.removeItem(CHAVE_LOCAL);
  } catch {
    // Armazenamento indisponível (ex.: navegação privada) — o carrinho dura só esta visita.
  }
}

interface ValorCarrinho {
  resumo: ResumoCarrinho | null;
  carregando: boolean;
  quantidadeItens: number;
  adicionar: (produtoId: number, quantidade: number) => Promise<void>;
  definirQuantidade: (produtoId: number, quantidade: number) => Promise<void>;
  aplicarCupom: (codigo: string) => Promise<void>;
  removerCupom: () => Promise<void>;
  recarregar: () => Promise<void>;
}

const CarrinhoContexto = createContext<ValorCarrinho | null>(null);

export function ProvedorCarrinho({ children }: { children: ReactNode }) {
  const { usuario, carregando: carregandoSessao } = useSessao();
  const [resumo, setResumo] = useState<ResumoCarrinho | null>(null);
  const [carregando, setCarregando] = useState(true);
  const logado = Boolean(usuario);
  const usuarioAnterior = useRef<number | null>(null);

  const carregarVisitante = useCallback(async (itens: ItemPedido[]) => {
    setResumo(itens.length ? await carrinhoApi.simular(itens) : null);
  }, []);

  const recarregar = useCallback(async () => {
    setCarregando(true);
    try {
      if (logado) setResumo(await carrinhoApi.obter());
      else await carregarVisitante(lerLocal());
    } catch {
      setResumo(null);
    } finally {
      setCarregando(false);
    }
  }, [logado, carregarVisitante]);

  // Ao entrar na conta: une o carrinho deste navegador ao carrinho salvo.
  useEffect(() => {
    if (carregandoSessao) return;
    const idAtual = usuario?.id ?? null;
    const acabouDeEntrar = idAtual !== null && usuarioAnterior.current !== idAtual;
    usuarioAnterior.current = idAtual;
    const locais = lerLocal();
    if (acabouDeEntrar && locais.length) {
      setCarregando(true);
      carrinhoApi
        .mesclar(locais)
        .then((novo) => {
          gravarLocal([]);
          setResumo(novo);
        })
        .catch(() => void recarregar())
        .finally(() => setCarregando(false));
      return;
    }
    void recarregar();
  }, [usuario?.id, carregandoSessao, recarregar]);

  const definirQuantidade = useCallback(
    async (produtoId: number, quantidade: number) => {
      if (logado) {
        setResumo(await carrinhoApi.definir(produtoId, quantidade));
        return;
      }
      const itens = lerLocal().filter((i) => i.produto_id !== produtoId);
      if (quantidade > 0) itens.push({ produto_id: produtoId, quantidade });
      const novo = itens.length ? await carrinhoApi.simular(itens) : null;
      // Guarda a quantidade que o servidor confirmou (limitada ao estoque).
      const confirmada = novo?.itens.find((i) => i.produto_id === produtoId)?.quantidade ?? 0;
      gravarLocal(
        itens
          .map((i) => (i.produto_id === produtoId ? { ...i, quantidade: confirmada } : i))
          .filter((i) => i.quantidade > 0),
      );
      setResumo(novo);
    },
    [logado],
  );

  const adicionar = useCallback(
    async (produtoId: number, quantidade: number) => {
      const atual = resumo?.itens.find((i) => i.produto_id === produtoId)?.quantidade ?? 0;
      await definirQuantidade(produtoId, atual + quantidade);
    },
    [resumo, definirQuantidade],
  );

  const aplicarCupom = useCallback(async (codigo: string) => {
    setResumo(await carrinhoApi.aplicarCupom(codigo));
  }, []);

  const removerCupom = useCallback(async () => {
    setResumo(await carrinhoApi.removerCupom());
  }, []);

  const valor = useMemo(
    () => ({
      resumo,
      carregando,
      quantidadeItens: resumo?.quantidade_total ?? 0,
      adicionar,
      definirQuantidade,
      aplicarCupom,
      removerCupom,
      recarregar,
    }),
    [resumo, carregando, adicionar, definirQuantidade, aplicarCupom, removerCupom, recarregar],
  );
  return <CarrinhoContexto.Provider value={valor}>{children}</CarrinhoContexto.Provider>;
}

export function useCarrinho(): ValorCarrinho {
  const valor = useContext(CarrinhoContexto);
  if (!valor) throw new Error("useCarrinho precisa estar dentro de <ProvedorCarrinho>.");
  return valor;
}
