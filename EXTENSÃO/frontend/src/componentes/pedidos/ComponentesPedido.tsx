import { useState } from "react";

import { NOMES_STATUS_PEDIDO } from "../../servicos/pedidos";
import type { EventoHistorico, Pedido, StatusPedido } from "../../servicos/pedidos";
import { formatarCep, formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

const CORES_STATUS: Record<StatusPedido, string> = {
  AGUARDANDO_PAGAMENTO: "bg-amber-50 text-amber-900 ring-amber-200",
  PAGO: "bg-green-50 text-green-800 ring-green-200",
  EM_SEPARACAO: "bg-primaria-50 text-primaria-800 ring-primaria-200",
  ENVIADO: "bg-sky-50 text-sky-900 ring-sky-200",
  ENTREGUE: "bg-green-50 text-green-800 ring-green-200",
  CANCELADO: "bg-red-50 text-red-800 ring-red-200",
  DEVOLVIDO: "bg-slate-100 text-slate-700 ring-slate-300",
};

/** Etiqueta de status — o texto sempre acompanha a cor (não depende só da cor). */
export function EtiquetaStatus({ status }: { status: StatusPedido }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ring-1 ring-inset ${CORES_STATUS[status]}`}
    >
      {NOMES_STATUS_PEDIDO[status]}
    </span>
  );
}

/** RN-PED-06: linha do tempo, do mais antigo ao mais recente. */
export function LinhaDoTempo({ historico }: { historico: EventoHistorico[] }) {
  return (
    <ol className="space-y-3 border-l-2 border-primaria-100 pl-4">
      {historico.map((evento, i) => (
        <li key={i} className="relative">
          <span
            aria-hidden="true"
            className="absolute top-1.5 -left-[1.4rem] h-3 w-3 rounded-full bg-primaria-600"
          />
          <p className="font-semibold">{NOMES_STATUS_PEDIDO[evento.status_novo]}</p>
          <p className="text-sm text-slate-600">{formatarDataHora(evento.criado_em)}</p>
          {evento.observacao && <p className="text-sm text-slate-800">{evento.observacao}</p>}
        </li>
      ))}
    </ol>
  );
}

function Linha({
  rotulo,
  valor,
  destaque = false,
}: {
  rotulo: string;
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

export function ValoresPedido({ pedido }: { pedido: Pedido }) {
  const menos = (c: number) => `− ${formatarMoeda(c)}`;
  return (
    <dl>
      <Linha rotulo="Produtos" valor={formatarMoeda(pedido.subtotal_bruto_centavos)} />
      {pedido.desconto_quantidade_centavos > 0 && (
        <Linha
          rotulo="Desconto por quantidade"
          valor={menos(pedido.desconto_quantidade_centavos)}
        />
      )}
      {pedido.cupom_codigo && (
        <Linha
          rotulo={`Cupom ${pedido.cupom_codigo}`}
          valor={menos(pedido.desconto_cupom_centavos)}
        />
      )}
      {pedido.desconto_pagamento_centavos > 0 && (
        <Linha
          rotulo="Desconto da forma de pagamento"
          valor={menos(pedido.desconto_pagamento_centavos)}
        />
      )}
      <Linha
        rotulo={`Frete (${pedido.frete_servico})`}
        valor={pedido.frete_centavos === 0 ? "Grátis" : formatarMoeda(pedido.frete_centavos)}
      />
      <Linha destaque rotulo="Total" valor={formatarMoeda(pedido.total_centavos)} />
    </dl>
  );
}

export function ItensPedido({ pedido }: { pedido: Pedido }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <caption className="sr-only">Itens do pedido</caption>
        <thead className="bg-slate-50 text-slate-600">
          <tr>
            <th scope="col" className="px-3 py-2">
              Produto
            </th>
            <th scope="col" className="px-3 py-2 text-right">
              Qtd.
            </th>
            <th scope="col" className="px-3 py-2 text-right">
              Unitário
            </th>
            <th scope="col" className="px-3 py-2 text-right">
              Total
            </th>
          </tr>
        </thead>
        <tbody>
          {pedido.itens.map((item) => (
            <tr key={item.produto_id} className="border-t border-slate-200">
              <td className="px-3 py-2">
                {item.nome}
                <span className="block text-sm text-slate-600">SKU {item.sku}</span>
              </td>
              <td className="px-3 py-2 text-right">{item.quantidade}</td>
              <td className="px-3 py-2 text-right whitespace-nowrap">
                {formatarMoeda(item.preco_unitario_final_centavos)}
                {item.percentual_desconto_quantidade > 0 && (
                  <span className="block text-sm text-sucesso-700">
                    −{item.percentual_desconto_quantidade}% por quantidade
                  </span>
                )}
              </td>
              <td className="px-3 py-2 text-right whitespace-nowrap">
                {formatarMoeda(item.total_centavos)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function EnderecoEntrega({ pedido }: { pedido: Pedido }) {
  const e = pedido.entrega;
  return (
    <address className="not-italic">
      <strong>{e.destinatario}</strong>
      <br />
      {e.logradouro}, {e.numero}
      {e.complemento ? ` — ${e.complemento}` : ""}
      <br />
      {e.bairro} · {e.cidade}/{e.uf} · CEP {formatarCep(e.cep)}
      <br />
      <span className="text-slate-700">
        {pedido.frete_servico} ({pedido.frete_transportadora}) · até{" "}
        {pedido.prazo_entrega_dias_uteis} dia(s) útil(eis) após o envio
      </span>
    </address>
  );
}

/** Botão "Copiar" com aviso acessível do resultado. */
export function BotaoCopiar({ texto, rotulo }: { texto: string; rotulo: string }) {
  const [copiado, setCopiado] = useState<boolean | null>(null);
  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiado(true);
    } catch {
      setCopiado(false);
    }
  };
  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button"
        onClick={copiar}
        className="rounded-lg border border-primaria-600 px-3 py-1 text-sm font-semibold text-primaria-700 hover:bg-primaria-50"
      >
        {rotulo}
      </button>
      <span role="status" className="text-sm text-slate-700">
        {copiado === true && "Copiado!"}
        {copiado === false && "Não foi possível copiar. Selecione o texto e copie manualmente."}
      </span>
    </span>
  );
}
