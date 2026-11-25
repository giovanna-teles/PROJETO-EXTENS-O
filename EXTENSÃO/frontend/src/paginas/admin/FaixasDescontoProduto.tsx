import { useState } from "react";

import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { CLASSE_ENTRADA } from "../../componentes/formulario/Campo";
import { useCarregar } from "../../hooks/useCarregar";
import { adminVendas } from "../../servicos/adminVendas";
import { mensagemErro } from "../../utilitarios/erros";

type Linha = { quantidade: string; percentual: string };

/** RN-DES-03: desconto progressivo por quantidade, cadastrado por produto. */
export function FaixasDescontoProduto({ produtoId }: { produtoId: number }) {
  const { dados } = useCarregar((s) => adminVendas.faixasDesconto(produtoId, s), [produtoId]);
  const [linhas, setLinhas] = useState<Linha[] | null>(null);
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const atuais =
    linhas ??
    (dados ?? []).map((f) => ({
      quantidade: String(f.quantidade_minima),
      percentual: String(f.percentual_desconto),
    }));

  const alterar = (i: number, campo: keyof Linha, valor: string) =>
    setLinhas(atuais.map((l, j) => (j === i ? { ...l, [campo]: valor } : l)));

  const salvar = async () => {
    try {
      const salvas = await adminVendas.salvarFaixasDesconto(
        produtoId,
        atuais.map((l) => ({
          quantidade_minima: Number(l.quantidade),
          percentual_desconto: Number(l.percentual),
        })),
      );
      setLinhas(
        salvas.map((f) => ({
          quantidade: String(f.quantidade_minima),
          percentual: String(f.percentual_desconto),
        })),
      );
      setMensagem({ tipo: "sucesso", texto: "Descontos por quantidade salvos." });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  return (
    <section aria-labelledby="titulo-faixas-admin" className="rounded-xl bg-white p-5 shadow-sm">
      <h2 id="titulo-faixas-admin" className="text-lg font-semibold text-slate-900">
        Desconto por quantidade
      </h2>
      <p className="text-sm text-slate-700">
        Ex.: a partir de 10 unidades, 5% de desconto. Vale a maior faixa atingida.
      </p>
      {mensagem && (
        <div className="mt-2">
          <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>
        </div>
      )}
      <ul className="mt-3 space-y-2">
        {atuais.map((l, i) => (
          <li key={i} className="flex flex-wrap items-center gap-2">
            <span>A partir de</span>
            <input
              aria-label={`Quantidade mínima da faixa ${i + 1}`}
              inputMode="numeric"
              className={`${CLASSE_ENTRADA} w-24`}
              value={l.quantidade}
              onChange={(e) => alterar(i, "quantidade", e.target.value)}
            />
            <span>unidades:</span>
            <input
              aria-label={`Percentual de desconto da faixa ${i + 1}`}
              inputMode="numeric"
              className={`${CLASSE_ENTRADA} w-20`}
              value={l.percentual}
              onChange={(e) => alterar(i, "percentual", e.target.value)}
            />
            <span>% de desconto</span>
            <button
              type="button"
              className="font-semibold text-perigo-700 underline"
              onClick={() => setLinhas(atuais.filter((_, j) => j !== i))}
            >
              Remover <span className="sr-only">faixa {i + 1}</span>
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap gap-2">
        <Botao
          variante="fantasma"
          onClick={() => setLinhas([...atuais, { quantidade: "", percentual: "" }])}
        >
          Adicionar faixa
        </Botao>
        <Botao onClick={salvar}>Salvar descontos</Botao>
      </div>
    </section>
  );
}
