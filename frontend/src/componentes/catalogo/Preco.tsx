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
  const tamanho = grande ? "text-3xl" : "text-lg";
  if (!emPromocao) {
    return (
      <p className={`${tamanho} font-semibold tracking-tight text-slate-900 tabular-nums`}>
        {formatarMoeda(precoAtual)}
      </p>
    );
  }
  return (
    <p className="flex flex-wrap items-baseline gap-x-2">
      <span className="sr-only">De</span>
      <s className="text-sm text-slate-600">{formatarMoeda(precoVenda)}</s>
      <span className="sr-only">por</span>
      <span className={`${tamanho} font-semibold tracking-tight text-sucesso-700 tabular-nums`}>
        {formatarMoeda(precoAtual)}
      </span>
    </p>
  );
}

export function SeloPromocao() {
  return (
    <span className="rounded-md bg-secundaria-400 px-2 py-0.5 text-[11px] font-bold tracking-wider text-slate-900 uppercase shadow-xs">
      Promoção
    </span>
  );
}
