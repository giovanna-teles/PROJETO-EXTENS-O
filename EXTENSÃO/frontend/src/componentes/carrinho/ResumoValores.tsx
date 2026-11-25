import type { ReactNode } from "react";

import type { ResumoCarrinho } from "../../servicos/carrinho";
import { formatarMoeda } from "../../utilitarios/formatacao";

function Linha({
  rotulo,
  valor,
  destaque = false,
}: {
  rotulo: ReactNode;
  valor: string;
  destaque?: boolean;
}) {
  return (
    <div
      className={`flex justify-between gap-4 py-1 ${destaque ? "border-t border-slate-200 pt-3 text-base font-semibold text-slate-900" : ""}`}
    >
      <dt>{rotulo}</dt>
      <dd className="whitespace-nowrap">{valor}</dd>
    </div>
  );
}

/** Valores do pedido, na ordem de cálculo (RN-DES-06). */
export function ResumoValores({
  resumo,
  frete,
  total,
  descontoPagamento = 0,
}: {
  resumo: ResumoCarrinho;
  frete?: { rotulo: string; centavos: number } | null;
  total?: number;
  descontoPagamento?: number;
}) {
  return (
    <dl>
      <Linha rotulo="Produtos" valor={formatarMoeda(resumo.subtotal_bruto_centavos)} />
      {resumo.desconto_quantidade_centavos > 0 && (
        <Linha
          rotulo="Desconto por quantidade"
          valor={`− ${formatarMoeda(resumo.desconto_quantidade_centavos)}`}
        />
      )}
      {resumo.cupom && (
        <Linha
          rotulo={
            <>
              Cupom <strong>{resumo.cupom.codigo}</strong>
            </>
          }
          valor={`− ${formatarMoeda(resumo.cupom.desconto_centavos)}`}
        />
      )}
      {descontoPagamento > 0 && (
        <Linha
          rotulo="Desconto da forma de pagamento"
          valor={`− ${formatarMoeda(descontoPagamento)}`}
        />
      )}
      {frete !== undefined && (
        <Linha
          rotulo={frete ? `Frete (${frete.rotulo})` : "Frete"}
          valor={
            frete ? (frete.centavos === 0 ? "Grátis" : formatarMoeda(frete.centavos)) : "a calcular"
          }
        />
      )}
      <Linha
        destaque
        rotulo="Total"
        valor={formatarMoeda(total ?? resumo.valor_produtos_centavos)}
      />
    </dl>
  );
}
