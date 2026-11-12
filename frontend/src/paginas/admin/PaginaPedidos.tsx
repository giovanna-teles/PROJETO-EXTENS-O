import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { EtiquetaStatus } from "../../componentes/pedidos/ComponentesPedido";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import {
  NOMES_FORMA_PAGAMENTO,
  NOMES_STATUS_PAGAMENTO,
  NOMES_STATUS_PEDIDO,
  adminPedidos,
} from "../../servicos/pedidos";
import { formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

/** RF-ADM-08: lista de pedidos com filtros. */
export function PaginaPedidos() {
  useTituloPagina("Pedidos");
  const [parametros, setParametros] = useSearchParams();
  const filtro = {
    status: parametros.get("status") ?? "",
    busca: parametros.get("busca") ?? "",
    pagamento_em_analise: parametros.get("em_analise") === "1",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
  };
  const { dados, erro, carregando } = useCarregar(
    (signal) => adminPedidos.listar(filtro, signal),
    [filtro.status, filtro.busca, filtro.pagamento_em_analise, filtro.pagina],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const form = new FormData(evento.currentTarget);
    const novos: Record<string, string> = {};
    const busca = String(form.get("busca") ?? "").trim();
    const status = String(form.get("status") ?? "");
    if (busca) novos.busca = busca;
    if (status) novos.status = status;
    if (form.get("em_analise") === "on") novos.em_analise = "1";
    setParametros(novos);
  };

  const irParaPagina = (pagina: number) => {
    const novos = new URLSearchParams(parametros);
    novos.set("pagina", String(pagina));
    setParametros(novos);
  };

  return (
    <section aria-labelledby="titulo-pedidos">
      <h1
        id="titulo-pedidos"
        className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
      >
        Pedidos
      </h1>

      <form
        role="search"
        aria-label="Filtrar pedidos"
        onSubmit={filtrar}
        className="mt-4 grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-4 md:items-end"
      >
        <Campo
          rotulo="Buscar"
          name="busca"
          type="search"
          placeholder="Número, cliente ou e-mail"
          defaultValue={filtro.busca}
          className="md:col-span-2"
        />
        <CampoSelecao
          rotulo="Status"
          name="status"
          defaultValue={filtro.status}
          opcoes={[
            { valor: "", texto: "Todos" },
            ...Object.entries(NOMES_STATUS_PEDIDO).map(([valor, texto]) => ({ valor, texto })),
          ]}
        />
        <Botao type="submit">Filtrar</Botao>
        <div className="md:col-span-4">
          <CaixaSelecao name="em_analise" defaultChecked={filtro.pagamento_em_analise}>
            Somente com comprovante aguardando conferência
          </CaixaSelecao>
        </div>
      </form>

      <div className="mt-6">
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && (
          <>
            {dados.itens.length === 0 ? (
              <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
                Nenhum pedido encontrado.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left">
                  <caption className="sr-only">Lista de pedidos</caption>
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-3">
                        Pedido
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Cliente
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Pagamento
                      </th>
                      <th scope="col" className="px-4 py-3 text-right">
                        Total
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Status
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {dados.itens.map((p) => (
                      <tr key={p.id} className="border-t border-slate-200">
                        <td className="px-4 py-3 whitespace-nowrap">
                          <Link
                            to={`/admin/pedidos/${p.id}`}
                            className="font-semibold text-primaria-700 underline"
                          >
                            {p.numero}
                          </Link>
                          <span className="block text-sm text-slate-600">
                            {formatarDataHora(p.criado_em)}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {p.cliente_nome}
                          <span className="block text-sm break-all text-slate-600">
                            {p.cliente_email}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {NOMES_FORMA_PAGAMENTO[p.forma_pagamento] ?? p.forma_pagamento}
                          {p.pagamento_status && (
                            <span
                              className={`block text-sm ${p.pagamento_status === "EM_ANALISE" ? "font-bold text-perigo-700" : "text-slate-600"}`}
                            >
                              {NOMES_STATUS_PAGAMENTO[p.pagamento_status]}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          {formatarMoeda(p.total_centavos)}
                        </td>
                        <td className="px-4 py-3">
                          <EtiquetaStatus status={p.status} />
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
              aoMudar={irParaPagina}
            />
          </>
        )}
      </div>
    </section>
  );
}
