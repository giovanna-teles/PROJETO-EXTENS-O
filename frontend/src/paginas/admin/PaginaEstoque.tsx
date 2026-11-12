import { Link, useSearchParams } from "react-router";

import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminCatalogo } from "../../servicos/catalogo";
import { NOMES_MOVIMENTACAO } from "../../servicos/tiposCatalogo";
import type { TipoMovimentacao } from "../../servicos/tiposCatalogo";
import { formatarDataHora } from "../../utilitarios/formatacao";

/** RF-ADM-06: alertas de estoque mínimo e histórico de todas as movimentações. */
export function PaginaEstoque() {
  useTituloPagina("Estoque");
  const [parametros, setParametros] = useSearchParams();
  const tipo = parametros.get("tipo") ?? "";
  const pagina = Number(parametros.get("pagina") ?? "1") || 1;
  const alertas = useCarregar(adminCatalogo.alertasEstoque, []);
  const movimentacoes = useCarregar(
    (s) => adminCatalogo.movimentacoes({ tipo: tipo || undefined, pagina }, s),
    [tipo, pagina],
  );

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Estoque
      </h1>

      <section aria-labelledby="titulo-alertas" className="rounded-xl bg-white p-5 shadow-sm">
        <h2 id="titulo-alertas" className="text-lg font-semibold text-slate-900">
          Abaixo do estoque mínimo
        </h2>
        {alertas.carregando && <Carregando />}
        {alertas.erro && <Alerta tipo="erro">{alertas.erro}</Alerta>}
        {alertas.dados &&
          (alertas.dados.length === 0 ? (
            <p className="mt-2 text-sucesso-700">Nenhum produto abaixo do mínimo.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-200">
              {alertas.dados.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <Link
                    to={`/admin/produtos/${p.id}`}
                    className="font-semibold text-primaria-700 underline"
                  >
                    {p.nome} <span className="text-slate-600">({p.sku})</span>
                  </Link>
                  <span className="font-semibold text-perigo-700">
                    {p.estoque_disponivel} disponível(is) · mínimo {p.estoque_minimo}
                  </span>
                </li>
              ))}
            </ul>
          ))}
      </section>

      <section aria-labelledby="titulo-movimentacoes" className="rounded-xl bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 id="titulo-movimentacoes" className="text-lg font-semibold text-slate-900">
            Movimentações
          </h2>
          <CampoSelecao
            rotulo="Tipo de movimentação"
            value={tipo}
            onChange={(e) => setParametros(e.target.value ? { tipo: e.target.value } : {})}
            opcoes={[
              { valor: "", texto: "Todas" },
              ...(Object.keys(NOMES_MOVIMENTACAO) as TipoMovimentacao[]).map((t) => ({
                valor: t,
                texto: NOMES_MOVIMENTACAO[t],
              })),
            ]}
          />
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Para registrar entradas, ajustes ou perdas, abra o produto em{" "}
          <Link to="/admin/produtos" className="underline">
            Produtos
          </Link>
          .
        </p>
        {movimentacoes.carregando && <Carregando />}
        {movimentacoes.erro && <Alerta tipo="erro">{movimentacoes.erro}</Alerta>}
        {movimentacoes.dados && !movimentacoes.carregando && (
          <>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Histórico de movimentações de estoque</caption>
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th scope="col" className="px-3 py-2">
                      Data
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Produto
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Tipo
                    </th>
                    <th scope="col" className="px-3 py-2 text-right">
                      Qtd.
                    </th>
                    <th scope="col" className="px-3 py-2 text-right">
                      Físico
                    </th>
                    <th scope="col" className="px-3 py-2 text-right">
                      Reservado
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Motivo / documento
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {movimentacoes.dados.itens.map((m) => (
                    <tr key={m.id} className="border-t border-slate-200">
                      <td className="px-3 py-2 whitespace-nowrap">
                        {formatarDataHora(m.criado_em)}
                      </td>
                      <td className="px-3 py-2">
                        <Link
                          to={`/admin/produtos/${m.produto_id}`}
                          className="text-primaria-700 underline"
                        >
                          {m.produto_sku}
                        </Link>
                      </td>
                      <td className="px-3 py-2">{NOMES_MOVIMENTACAO[m.tipo]}</td>
                      <td className="px-3 py-2 text-right">{m.quantidade}</td>
                      <td className="px-3 py-2 text-right whitespace-nowrap">
                        {m.fisico_antes} → {m.fisico_depois}
                      </td>
                      <td className="px-3 py-2 text-right whitespace-nowrap">
                        {m.reservado_antes} → {m.reservado_depois}
                      </td>
                      <td className="px-3 py-2">{m.motivo ?? m.documento_referencia ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacao
              pagina={movimentacoes.dados.pagina}
              totalPaginas={movimentacoes.dados.total_paginas}
              total={movimentacoes.dados.total}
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
