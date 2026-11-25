import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import {
  NOMES_STATUS_DEVOLUCAO,
  NOMES_TIPO_DEVOLUCAO,
  adminPosVenda,
} from "../../servicos/posvenda";
import { formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

const CLASSE_LINK = "font-semibold text-primaria-700 underline";

function EstornosPendentes() {
  const { dados, erro, carregando } = useCarregar(
    (signal) => adminPosVenda.estornosPendentes(signal),
    [],
  );
  return (
    <section aria-labelledby="titulo-estornos" className="rounded-xl bg-white p-5 shadow-sm">
      <h2 id="titulo-estornos" className="mb-3 text-lg font-semibold text-slate-900">
        Estornos a fazer
      </h2>
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && dados.length === 0 && <p className="text-slate-700">Nenhum estorno pendente.</p>}
      {dados && dados.length > 0 && (
        <ul className="divide-y divide-slate-200">
          {dados.map((e) => (
            <li key={e.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                <Link to={`/admin/pedidos/${e.pedido_id}`} className={CLASSE_LINK}>
                  {e.pedido_numero}
                </Link>{" "}
                · {e.cliente_nome} · {e.motivo}
                {e.aguardando_chave_pix && (
                  <span className="block text-sm text-slate-700">
                    Aguardando o cliente informar a chave Pix.
                  </span>
                )}
              </span>
              <strong className="whitespace-nowrap">{formatarMoeda(e.valor_centavos)}</strong>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** RF-ADM-12: devoluções e estornos pendentes. As ações ficam na página de cada pedido. */
export function PaginaPosVenda() {
  useTituloPagina("Pós-venda");
  const [parametros, setParametros] = useSearchParams();
  const status = parametros.get("status") ?? "";
  const pagina = Number(parametros.get("pagina") ?? "1") || 1;
  const { dados, erro, carregando } = useCarregar(
    (signal) => adminPosVenda.listarDevolucoes(status || undefined, pagina, signal),
    [status, pagina],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const escolhido = String(new FormData(evento.currentTarget).get("status") ?? "");
    setParametros(escolhido ? { status: escolhido } : {});
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Pós-venda
      </h1>
      <EstornosPendentes />

      <section aria-labelledby="titulo-devolucoes" className="space-y-4">
        <h2 id="titulo-devolucoes" className="text-lg font-semibold text-slate-900">
          Devoluções
        </h2>
        <form
          role="search"
          aria-label="Filtrar devoluções"
          onSubmit={filtrar}
          className="flex flex-wrap items-end gap-4 rounded-xl bg-white p-5 shadow-sm"
        >
          <CampoSelecao
            rotulo="Situação"
            name="status"
            defaultValue={status}
            opcoes={[
              { valor: "", texto: "Todas" },
              ...Object.entries(NOMES_STATUS_DEVOLUCAO).map(([valor, texto]) => ({
                valor,
                texto,
              })),
            ]}
          />
          <Botao type="submit">Filtrar</Botao>
        </form>
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && (
          <>
            {dados.itens.length === 0 ? (
              <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
                Nenhuma devolução encontrada.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left">
                  <caption className="sr-only">Lista de devoluções</caption>
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-3">
                        Nº
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Pedido
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Tipo
                      </th>
                      <th scope="col" className="px-4 py-3 text-right">
                        Unidades
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Situação
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {dados.itens.map((d) => (
                      <tr key={d.id} className="border-t border-slate-200">
                        <td className="px-4 py-3">{d.id}</td>
                        <td className="px-4 py-3">
                          <Link to={`/admin/pedidos/${d.pedido_id}`} className={CLASSE_LINK}>
                            {d.pedido_numero}
                          </Link>
                          <span className="block text-sm text-slate-600">
                            {d.cliente_nome} · {formatarDataHora(d.criado_em)}
                          </span>
                        </td>
                        <td className="px-4 py-3">{NOMES_TIPO_DEVOLUCAO[d.tipo]}</td>
                        <td className="px-4 py-3 text-right">{d.quantidade_itens}</td>
                        <td
                          className={`px-4 py-3 ${d.status === "SOLICITADA" ? "font-bold text-perigo-700" : ""}`}
                        >
                          {d.status_nome}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Paginacao
              pagina={dados.pagina}
              totalPaginas={dados.total_paginas}
              total={dados.total}
              aoMudar={(nova) => {
                const novos = new URLSearchParams(parametros);
                novos.set("pagina", String(nova));
                setParametros(novos);
              }}
            />
          </>
        )}
      </section>
    </div>
  );
}
