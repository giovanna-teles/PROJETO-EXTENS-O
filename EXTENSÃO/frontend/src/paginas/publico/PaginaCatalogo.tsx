import type { FormEvent } from "react";
import { useSearchParams } from "react-router";

import { GradeProdutos } from "../../componentes/catalogo/CartaoProduto";
import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { catalogo } from "../../servicos/catalogo";
import type { FiltroCatalogo, Ordenacao } from "../../servicos/catalogo";
import { reaisParaCentavos } from "../../utilitarios/dinheiro";

const ORDENACOES: { valor: Ordenacao; texto: string }[] = [
  { valor: "relevancia", texto: "Mais relevantes" },
  { valor: "menor_preco", texto: "Menor preço" },
  { valor: "maior_preco", texto: "Maior preço" },
  { valor: "nome", texto: "Nome (A–Z)" },
  { valor: "novidades", texto: "Novidades" },
];
const CAMPOS_FILTRO = [
  "busca", "categoria", "marca", "perfil", "comprimento_min", "comprimento_max",
  "preco_min", "preco_max", "disponivel", "ordenar",
] as const; // prettier-ignore
const TAMANHO_PAGINA = 12;

/** Filtros ficam na URL: o cliente pode voltar, recarregar ou compartilhar a busca. */
function lerFiltro(parametros: URLSearchParams): FiltroCatalogo {
  const texto = (chave: string) => parametros.get(chave) || undefined;
  const reais = (chave: string) => {
    const valor = parametros.get(chave);
    return valor ? (reaisParaCentavos(valor) ?? undefined) : undefined;
  };
  return {
    busca: texto("busca"),
    categoria: texto("categoria"),
    marca: texto("marca"),
    perfil: texto("perfil"),
    comprimento_min: texto("comprimento_min"),
    comprimento_max: texto("comprimento_max"),
    preco_min: reais("preco_min"),
    preco_max: reais("preco_max"),
    disponivel: parametros.get("disponivel") === "1",
    ordenar: (parametros.get("ordenar") as Ordenacao | null) ?? "relevancia",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
    tamanho: TAMANHO_PAGINA,
  };
}

export function PaginaCatalogo() {
  useTituloPagina("Catálogo");
  const [parametros, setParametros] = useSearchParams();
  const filtro = lerFiltro(parametros);
  const chave = parametros.toString();
  const opcoes = useCarregar(catalogo.filtros, []);
  const { dados, erro, carregando } = useCarregar((s) => catalogo.listar(filtro, s), [chave]);

  const aplicar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = new FormData(evento.currentTarget);
    const novos = new URLSearchParams();
    for (const campo of CAMPOS_FILTRO) {
      const valor = String(formulario.get(campo) ?? "").trim();
      if (valor && !(campo === "ordenar" && valor === "relevancia")) novos.set(campo, valor);
    }
    setParametros(novos);
  };

  const irParaPagina = (pagina: number) => {
    const novos = new URLSearchParams(parametros);
    novos.set("pagina", String(pagina));
    setParametros(novos);
    document.getElementById("titulo-resultados")?.focus();
  };

  const categoriaAtual = opcoes.dados?.categorias.find((c) => c.slug === filtro.categoria);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        {categoriaAtual ? categoriaAtual.nome : "Catálogo"}
      </h1>
      {categoriaAtual?.descricao && (
        <p className="mt-1 text-slate-700">{categoriaAtual.descricao}</p>
      )}

      <div className="mt-6 flex flex-col gap-6 lg:flex-row">
        <details className="rounded-xl bg-white p-5 shadow-sm lg:w-72 lg:shrink-0" open>
          <summary className="cursor-pointer text-base font-semibold text-slate-900">
            Filtros
          </summary>
          {/* key: recria o formulário quando a URL muda (ex.: botão Voltar). */}
          <form
            key={chave}
            role="search"
            aria-label="Filtrar produtos"
            onSubmit={aplicar}
            className="mt-4 space-y-4"
          >
            <Campo
              rotulo="Buscar"
              name="busca"
              type="search"
              placeholder="Perfil, medida, código…"
              defaultValue={filtro.busca}
            />
            <CampoSelecao
              rotulo="Categoria"
              name="categoria"
              defaultValue={filtro.categoria ?? ""}
              key={`cat-${opcoes.dados?.categorias.length ?? 0}`}
              opcoes={[
                { valor: "", texto: "Todas" },
                ...(opcoes.dados?.categorias ?? []).map((c) => ({ valor: c.slug, texto: c.nome })),
              ]}
            />
            <CampoSelecao
              rotulo="Marca"
              name="marca"
              defaultValue={filtro.marca ?? ""}
              key={`marca-${opcoes.dados?.marcas.length ?? 0}`}
              opcoes={[
                { valor: "", texto: "Todas" },
                ...(opcoes.dados?.marcas ?? []).map((m) => ({
                  valor: String(m.id),
                  texto: m.nome,
                })),
              ]}
            />
            <CampoSelecao
              rotulo="Perfil"
              name="perfil"
              defaultValue={filtro.perfil ?? ""}
              key={`perfil-${opcoes.dados?.perfis.length ?? 0}`}
              opcoes={[
                { valor: "", texto: "Todos" },
                ...(opcoes.dados?.perfis ?? []).map((p) => ({ valor: p, texto: p })),
              ]}
            />
            <fieldset>
              <legend className="mb-1 font-semibold text-slate-800">Comprimento (mm)</legend>
              <div className="grid grid-cols-2 gap-2">
                <Campo
                  rotulo="Mínimo"
                  name="comprimento_min"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  defaultValue={filtro.comprimento_min}
                />
                <Campo
                  rotulo="Máximo"
                  name="comprimento_max"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  defaultValue={filtro.comprimento_max}
                />
              </div>
            </fieldset>
            <fieldset>
              <legend className="mb-1 font-semibold text-slate-800">Preço (R$)</legend>
              <div className="grid grid-cols-2 gap-2">
                <Campo
                  rotulo="De"
                  name="preco_min"
                  inputMode="decimal"
                  defaultValue={parametros.get("preco_min") ?? ""}
                />
                <Campo
                  rotulo="Até"
                  name="preco_max"
                  inputMode="decimal"
                  defaultValue={parametros.get("preco_max") ?? ""}
                />
              </div>
            </fieldset>
            <CaixaSelecao name="disponivel" value="1" defaultChecked={filtro.disponivel}>
              Somente com estoque
            </CaixaSelecao>
            <CampoSelecao
              rotulo="Ordenar por"
              name="ordenar"
              defaultValue={filtro.ordenar}
              opcoes={ORDENACOES.map((o) => ({ valor: o.valor, texto: o.texto }))}
            />
            <div className="flex flex-wrap gap-2">
              <Botao type="submit">Aplicar filtros</Botao>
              <Botao variante="fantasma" onClick={() => setParametros(new URLSearchParams())}>
                Limpar
              </Botao>
            </div>
          </form>
        </details>

        <section aria-labelledby="titulo-resultados" className="min-w-0 flex-1">
          <h2 id="titulo-resultados" tabIndex={-1} className="sr-only">
            Resultados
          </h2>
          {carregando && <Carregando texto="Buscando produtos…" />}
          {erro && <Alerta tipo="erro">{erro}</Alerta>}
          {dados && !carregando && (
            <>
              <p role="status" className="mb-4 text-slate-700">
                {dados.total === 0
                  ? "Nenhum produto encontrado com esses filtros."
                  : `${dados.total} produto(s) encontrado(s).`}
              </p>
              <GradeProdutos produtos={dados.itens} />
              {dados.total > 0 && (
                <Paginacao
                  pagina={dados.pagina}
                  totalPaginas={dados.total_paginas}
                  total={dados.total}
                  aoMudar={irParaPagina}
                />
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
