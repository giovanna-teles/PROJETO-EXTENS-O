import { formatarMoeda } from "../../utilitarios/formatacao";

/** Preço com destaque de promoção (o preço antigo aparece riscado e é lido como "de ... por"). */
export function Preco({
  precoVenda,
  precoAtual,
  emPromocao,
  grande = false,
}: {
  precoVenda: number;
  precoAtual: number;
  emPromocao: boolean;
  grande?: boolean;
}) {
  const tamanho = grande ? "text-3xl" : "text-xl";
  if (!emPromocao) {
    return <p className={`${tamanho} font-bold text-primaria-900`}>{formatarMoeda(precoAtual)}</p>;
  }
  return (
    <p className="flex flex-wrap items-baseline gap-x-2">
      <span className="sr-only">De</span>
      <s className="text-sm text-slate-600">{formatarMoeda(precoVenda)}</s>
      <span className="sr-only">por</span>
      <span className={`${tamanho} font-bold text-sucesso-700`}>{formatarMoeda(precoAtual)}</span>
    </p>
  );
}

export function SeloPromocao() {
  return (
    <span className="rounded-full bg-secundaria-400 px-3 py-1 text-xs font-bold text-slate-900 uppercase">
      Promoção
    </span>
  );
}
