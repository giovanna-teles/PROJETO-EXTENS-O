import { useState } from "react";
import type { FormEvent } from "react";

import { carrinhoApi } from "../../servicos/carrinho";
import type { ItemPedido, OpcaoFrete } from "../../servicos/carrinho";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarMoeda } from "../../utilitarios/formatacao";
import { mascararCep } from "../../utilitarios/mascaras";
import { Campo } from "../formulario/Campo";
import { Alerta } from "../ui/Alerta";
import { Botao } from "../ui/Botao";

export function prazoTexto(dias: number): string {
  return `${dias} dia${dias > 1 ? "s" : ""} úte${dias > 1 ? "is" : "il"}`;
}

export function PrecoFrete({ opcao }: { opcao: OpcaoFrete }) {
  if (opcao.gratis) {
    return (
      <span className="font-bold text-sucesso-700">
        Grátis{" "}
        <s className="ml-1 text-sm font-normal text-slate-600">
          {formatarMoeda(opcao.preco_original_centavos)}
        </s>
      </span>
    );
  }
  return <span className="font-bold">{formatarMoeda(opcao.preco_centavos)}</span>;
}

/** RF-CLI-08: simulação de frete pelo CEP (página do produto e carrinho). */
export function SimuladorFrete({ itens }: { itens: ItemPedido[] }) {
  const [cep, setCep] = useState("");
  const [opcoes, setOpcoes] = useState<OpcaoFrete[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [calculando, setCalculando] = useState(false);

  const calcular = async (evento: FormEvent) => {
    evento.preventDefault();
    if (cep.replace(/\D/g, "").length !== 8) {
      setErro("Informe um CEP com 8 dígitos.");
      return;
    }
    setCalculando(true);
    setErro(null);
    setOpcoes(null);
    try {
      setOpcoes(await carrinhoApi.cotarFrete(cep, itens));
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setCalculando(false);
    }
  };

  return (
    <section aria-labelledby="titulo-frete" className="rounded-xl bg-white p-4 shadow-sm">
      <h2 id="titulo-frete" className="font-bold text-primaria-900">
        Calcular frete e prazo
      </h2>
      <form onSubmit={calcular} className="mt-2 flex items-end gap-2">
        <Campo
          rotulo="CEP de entrega"
          inputMode="numeric"
          autoComplete="postal-code"
          value={cep}
          onChange={(e) => setCep(mascararCep(e.target.value))}
          className="flex-1"
        />
        <Botao type="submit" variante="fantasma" carregando={calculando}>
          Calcular
        </Botao>
      </form>
      <div aria-live="polite">
        {erro && (
          <div className="mt-3">
            <Alerta tipo="erro">{erro}</Alerta>
          </div>
        )}
        {opcoes && (
          <ul className="mt-3 divide-y divide-slate-200" aria-label="Opções de entrega">
            {opcoes.map((opcao) => (
              <li key={opcao.codigo} className="flex flex-wrap justify-between gap-2 py-2">
                <span>
                  <strong>{opcao.servico}</strong>
                  {opcao.transportadora && (
                    <span className="text-slate-600"> · {opcao.transportadora}</span>
                  )}
                  <span className="block text-sm text-slate-700">
                    Entrega em até {prazoTexto(opcao.prazo_dias_uteis)}
                  </span>
                </span>
                <PrecoFrete opcao={opcao} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
