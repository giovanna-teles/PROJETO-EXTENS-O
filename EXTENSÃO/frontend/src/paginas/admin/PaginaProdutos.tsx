import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminCatalogo } from "../../servicos/catalogo";
import { formatarMoeda } from "../../utilitarios/formatacao";

export function PaginaProdutos() {
  useTituloPagina("Produtos");
  const [parametros, setParametros] = useSearchParams();
  const filtro = {
    busca: parametros.get("busca") ?? "",
    categoria_id: parametros.get("categoria_id") ?? "",
    marca_id: parametros.get("marca_id") ?? "",
    situacao: parametros.get("situacao") ?? "todos",
    estoque_baixo: parametros.get("estoque_baixo") ?? "",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
  };
  const chave = parametros.toString();
  const categorias = useCarregar(adminCatalogo.categorias, []);
  const marcas = useCarregar(adminCatalogo.marcas, []);
  const { dados, erro, carregando } = useCarregar(
    (s) => adminCatalogo.produtos(filtro, s),
    [chave],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const novos: Record<string, string> = {};
    for (const campo of ["busca", "categoria_id", "marca_id", "situacao", "estoque_baixo"]) {
      const valor = String(f.get(campo) ?? "").trim();
      if (valor && valor !== "todos") novos[campo] = valor;
    }
    setParametros(novos);
  };

  return (
    <section aria-labelledby="titulo-produtos-admin">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1
          id="titulo-produtos-admin"
          className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
        >
          Produtos
        </h1>
        <Link
          to="/admin/produtos/novo"
          className="rounded-lg bg-primaria-600 px-5 py-2.5 font-semibold text-white hover:bg-primaria-700"
        >
          Novo produto
        </Link>
      </div>

      <form
        key={chave}
        role="search"
        aria-label="Filtrar produtos"
        onSubmit={filtrar}
        className="mt-4 grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-6 md:items-end"
      >
        <Campo
          rotulo="Buscar"
          name="busca"
          type="search"
          placeholder="Nome, SKU ou código"
          defaultValue={filtro.busca}
          className="md:col-span-2"
        />
        <CampoSelecao
          rotulo="Categoria"
          name="categoria_id"
          key={`c${categorias.dados?.length ?? 0}`}
          defaultValue={filtro.categoria_id}
          opcoes={[
            { valor: "", texto: "Todas" },
            ...(categorias.dados ?? []).map((c) => ({ valor: String(c.id), texto: c.nome })),
          ]}
        />
        <CampoSelecao
          rotulo="Marca"
          name="marca_id"
          key={`m${marcas.dados?.length ?? 0}`}
          defaultValue={filtro.marca_id}
          opcoes={[
            { valor: "", texto: "Todas" },
            ...(marcas.dados ?? []).map((m) => ({ valor: String(m.id), texto: m.nome })),
          ]}
        />
        <CampoSelecao
          rotulo="Situação"
          name="situacao"
          defaultValue={filtro.situacao}
          opcoes={[
            { valor: "todos", texto: "Todos" },
            { valor: "ativos", texto: "Ativos" },
            { valor: "inativos", texto: "Inativos" },
          ]}
        />
        <CaixaSelecao
          name="estoque_baixo"
          value="true"
          defaultChecked={filtro.estoque_baixo === "true"}
        >
          Só estoque baixo
        </CaixaSelecao>
        <Botao type="submit" className="md:col-start-6">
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
                Nenhum produto encontrado.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left text-sm">
                  <caption className="sr-only">Lista de produtos</caption>
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th scope="col" className="px-3 py-3">
                        Produto
                      </th>
                      <th scope="col" className="px-3 py-3">
                        Categoria / marca
                      </th>
                      <th scope="col" className="px-3 py-3 text-right">
                        Preço
                      </th>
                      <th scope="col" className="px-3 py-3 text-right">
                        Disponível / mínimo
                      </th>
                      <th scope="col" className="px-3 py-3">
                        Situação
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {dados.itens.map((p) => (
                      <tr key={p.id} className="border-t border-slate-200">
                        <td className="px-3 py-3">
                          <Link
                            to={`/admin/produtos/${p.id}`}
                            className="font-semibold text-primaria-700 underline"
                          >
                            {p.nome}
                          </Link>
                          <span className="block text-slate-600">
                            {p.sku}
                            {p.eh_destaque ? " · destaque" : ""}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          {p.categoria.nome}
                          <span className="block text-slate-600">{p.marca.nome}</span>
                        </td>
                        <td className="px-3 py-3 text-right whitespace-nowrap">
                          {formatarMoeda(p.preco_venda_centavos)}
                        </td>
                        <td className="px-3 py-3 text-right whitespace-nowrap">
                          <span className={p.abaixo_do_minimo ? "font-bold text-perigo-700" : ""}>
                            {p.estoque_disponivel}
                          </span>{" "}
                          / {p.estoque_minimo}
                          {p.abaixo_do_minimo && (
                            <span className="block text-xs font-semibold text-perigo-700">
                              Abaixo do mínimo
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-3">
                          {p.eh_ativo ? (
                            <span className="rounded-full bg-sucesso-100 px-3 py-1 font-semibold text-sucesso-700">
                              Ativo
                            </span>
                          ) : (
                            <span className="rounded-full bg-slate-200 px-3 py-1 font-semibold text-slate-700">
                              Inativo
                            </span>
                          )}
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
              aoMudar={(pagina) => {
                const novos = new URLSearchParams(parametros);
                novos.set("pagina", String(pagina));
                setParametros(novos);
              }}
            />
          </>
        )}
      </div>
    </section>
  );
}
