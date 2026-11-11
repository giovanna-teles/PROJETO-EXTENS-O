import { useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router";

import { useCarrinho } from "../../contexto/CarrinhoContexto";
import type { ProdutoDetalhe } from "../../servicos/tiposCatalogo";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarMoeda } from "../../utilitarios/formatacao";
import { Alerta } from "../ui/Alerta";
import { Botao } from "../ui/Botao";
import { SimuladorFrete } from "./SimuladorFrete";

/** Bloco de compra da página do produto (RF-CLI-08/09, RN-DES-03). */
export function CompraProduto({ produto }: { produto: ProdutoDetalhe }) {
  const { adicionar, resumo } = useCarrinho();
  // Texto livre enquanto o cliente digita; a quantidade é validada só ao adicionar.
  const [textoQuantidade, setTextoQuantidade] = useState("1");
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const [enviando, setEnviando] = useState(false);
  const noCarrinho = resumo?.itens.find((i) => i.produto_id === produto.id)?.quantidade ?? 0;
  const maximo = Math.max(produto.estoque_disponivel - noCarrinho, 0);
  const esgotado = produto.estoque_disponivel <= 0;
  const quantidade = Math.max(1, Math.trunc(Number(textoQuantidade)) || 1);

  const enviar = async (evento: FormEvent) => {
    evento.preventDefault();
    if (!/^\d+$/.test(textoQuantidade) || Number(textoQuantidade) < 1) {
      setMensagem({ tipo: "erro", texto: "Informe uma quantidade de 1 ou mais." });
      return;
    }
    if (quantidade > maximo) {
      setMensagem({ tipo: "erro", texto: `Você pode adicionar no máximo ${maximo} unidade(s).` });
      return;
    }
    setEnviando(true);
    setMensagem(null);
    try {
      await adicionar(produto.id, quantidade);
      setMensagem({
        tipo: "sucesso",
        texto: `${quantidade} unidade(s) adicionada(s) ao carrinho.`,
      });
      setTextoQuantidade("1");
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="space-y-4">
      {produto.faixas_desconto.length > 0 && (
        <section aria-labelledby="titulo-faixas" className="rounded-xl bg-sucesso-100 p-4">
          <h2 id="titulo-faixas" className="font-bold text-green-900">
            Compre mais, pague menos
          </h2>
          <ul className="mt-1 text-green-900">
            {produto.faixas_desconto.map((f) => (
              <li key={f.quantidade_minima}>
                A partir de {f.quantidade_minima} unidades:{" "}
                <strong>{f.percentual_desconto}% de desconto</strong> (
                {formatarMoeda(
                  produto.preco_atual_centavos -
                    Math.floor((produto.preco_atual_centavos * f.percentual_desconto + 50) / 100),
                )}{" "}
                cada)
              </li>
            ))}
          </ul>
        </section>
      )}

      {esgotado ? (
        <Alerta tipo="aviso">Produto indisponível no momento.</Alerta>
      ) : (
        <form
          noValidate
          onSubmit={enviar}
          aria-label="Comprar"
          className="flex flex-wrap items-end gap-3"
        >
          <div>
            <label htmlFor="quantidade-produto" className="mb-1 block font-semibold text-slate-800">
              Quantidade
            </label>
            <input
              id="quantidade-produto"
              type="number"
              min={1}
              max={Math.max(maximo, 1)}
              value={textoQuantidade}
              onChange={(e) => setTextoQuantidade(e.target.value)}
              aria-describedby="disponivel-produto"
              className="w-24 rounded-lg border border-slate-400 px-3 py-2"
            />
            <p id="disponivel-produto" className="mt-1 text-sm text-slate-600">
              {maximo > 0 ? `Até ${maximo} unidade(s)` : "Você já tem todo o estoque no carrinho"}
            </p>
          </div>
          <Botao type="submit" variante="secundario" carregando={enviando} disabled={maximo === 0}>
            Adicionar ao carrinho
          </Botao>
        </form>
      )}
      {mensagem && (
        <Alerta tipo={mensagem.tipo}>
          {mensagem.texto}{" "}
          {mensagem.tipo === "sucesso" && (
            <Link to="/carrinho" className="font-semibold underline">
              Ver carrinho
            </Link>
          )}
        </Alerta>
      )}
      {!esgotado && <SimuladorFrete itens={[{ produto_id: produto.id, quantidade }]} />}
    </div>
  );
}
