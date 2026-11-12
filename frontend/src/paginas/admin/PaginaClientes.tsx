import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { admin } from "../../servicos/admin";
import { formatarCnpj, formatarCpf, formatarDataHora } from "../../utilitarios/formatacao";

export function Situacao({ bloqueado }: { bloqueado: boolean }) {
  return bloqueado ? (
    <span className="rounded-full bg-red-100 px-3 py-1 text-sm font-semibold text-perigo-700">
      Bloqueado
    </span>
  ) : (
    <span className="rounded-full bg-sucesso-100 px-3 py-1 text-sm font-semibold text-sucesso-700">
      Ativo
    </span>
  );
}

export function PaginaClientes() {
  useTituloPagina("Clientes");
  // Filtros ficam na URL: dá para voltar, recarregar e compartilhar a busca.
  const [parametros, setParametros] = useSearchParams();
  const filtro = {
    busca: parametros.get("busca") ?? "",
    tipo_pessoa: parametros.get("tipo_pessoa") ?? "",
    situacao: parametros.get("situacao") ?? "todos",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
  };
  const { dados, erro, carregando } = useCarregar(
    (signal) => admin.listarClientes(filtro, signal),
    [filtro.busca, filtro.tipo_pessoa, filtro.situacao, filtro.pagina],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const form = new FormData(evento.currentTarget);
    const novos: Record<string, string> = {};
    for (const chave of ["busca", "tipo_pessoa", "situacao"]) {
      const valor = String(form.get(chave) ?? "").trim();
      if (valor && valor !== "todos") novos[chave] = valor;
    }
    setParametros(novos);
  };

  const irParaPagina = (pagina: number) => {
    const novos = new URLSearchParams(parametros);
    novos.set("pagina", String(pagina));
    setParametros(novos);
  };

  return (
    <section aria-labelledby="titulo-clientes">
      <h1
        id="titulo-clientes"
        className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
      >
        Clientes
      </h1>

      <form
        role="search"
        aria-label="Filtrar clientes"
        onSubmit={filtrar}
        className="mt-4 grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-4 md:items-end"
      >
        <Campo
          rotulo="Buscar"
          name="busca"
          type="search"
          placeholder="Nome, e-mail, CPF ou CNPJ"
          defaultValue={filtro.busca}
          className="md:col-span-2"
        />
        <CampoSelecao
          rotulo="Tipo"
          name="tipo_pessoa"
          defaultValue={filtro.tipo_pessoa}
          opcoes={[
            { valor: "", texto: "Todos" },
            { valor: "PF", texto: "Pessoa física" },
            { valor: "PJ", texto: "Pessoa jurídica" },
          ]}
        />
        <CampoSelecao
          rotulo="Situação"
          name="situacao"
          defaultValue={filtro.situacao}
          opcoes={[
            { valor: "todos", texto: "Todas" },
            { valor: "ativos", texto: "Ativos" },
            { valor: "bloqueados", texto: "Bloqueados" },
          ]}
        />
        <Botao type="submit" className="md:col-start-4">
          Filtrar
        </Botao>
      </form>

      <div className="mt-6">
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && (
          <>
            {dados.itens.length === 0 ? (
              <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
                Nenhum cliente encontrado.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left">
                  <caption className="sr-only">Lista de clientes</caption>
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-3">
                        Cliente
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Documento
                      </th>
                      <th scope="col" className="px-4 py-3">
                        E-mail
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Cadastro
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Situação
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {dados.itens.map((cliente) => (
                      <tr key={cliente.id} className="border-t border-slate-200">
                        <td className="px-4 py-3">
                          <Link
                            to={`/admin/clientes/${cliente.id}`}
                            className="font-semibold text-primaria-700 underline"
                          >
                            {cliente.razao_social ?? cliente.nome}
                          </Link>
                          <span className="block text-sm text-slate-600">
                            {cliente.tipo_pessoa === "PJ" ? `PJ · ${cliente.nome}` : "PF"}
                          </span>
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          {cliente.cpf
                            ? formatarCpf(cliente.cpf)
                            : formatarCnpj(cliente.cnpj ?? "")}
                        </td>
                        <td className="px-4 py-3 break-all">{cliente.email}</td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          {formatarDataHora(cliente.criado_em)}
                        </td>
                        <td className="px-4 py-3">
                          <Situacao bloqueado={cliente.eh_bloqueado} />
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
