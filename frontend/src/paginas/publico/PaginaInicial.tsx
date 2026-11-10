import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { GradeProdutos } from "../../componentes/catalogo/CartaoProduto";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { catalogo } from "../../servicos/catalogo";

const DIFERENCIAIS = [
  {
    titulo: "Correias para todo tipo de máquina",
    texto: "Em V, sincronizadoras, Poly-V, planas e mais — industriais, agrícolas e automotivas.",
  },
  {
    titulo: "Estoque real",
    texto: "Você só compra o que está disponível. Sem surpresas depois do pagamento.",
  },
  {
    titulo: "Envio para todo o Brasil",
    texto: "Calcule o frete pelo CEP e acompanhe seu pedido em cada etapa.",
  },
] as const;

function BuscaRapida() {
  const navegar = useNavigate();
  const buscar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const termo = String(new FormData(evento.currentTarget).get("busca") ?? "").trim();
    navegar(termo ? `/catalogo?busca=${encodeURIComponent(termo)}` : "/catalogo");
  };
  return (
    <form
      role="search"
      aria-label="Buscar correias"
      onSubmit={buscar}
      className="mt-8 flex max-w-xl gap-2"
    >
      <label htmlFor="busca-home" className="sr-only">
        Buscar por perfil, medida ou código
      </label>
      <input
        id="busca-home"
        name="busca"
        type="search"
        placeholder="Ex.: A32, SPZ 1000, 6PK1200"
        className="min-w-0 flex-1 rounded-lg border-0 px-4 py-3 text-slate-900"
      />
      <button
        type="submit"
        className="rounded-lg bg-secundaria-400 px-5 py-3 font-semibold text-slate-900 hover:bg-secundaria-500"
      >
        Buscar
      </button>
    </form>
  );
}

function SecaoVitrine() {
  const { dados, erro, carregando } = useCarregar(catalogo.vitrine, []);
  if (carregando) return <Carregando texto="Carregando produtos…" />;
  if (erro || !dados) return erro ? <Alerta tipo="erro">{erro}</Alerta> : null;

  return (
    <>
      {dados.categorias.length > 0 && (
        <section aria-labelledby="titulo-categorias" className="py-6">
          <h2 id="titulo-categorias" className="text-2xl font-bold text-primaria-900">
            Categorias
          </h2>
          <ul className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
            {dados.categorias.map((c) => (
              <li key={c.slug}>
                <Link
                  to={`/catalogo?categoria=${c.slug}`}
                  className="flex h-full flex-col rounded-xl border-l-4 border-primaria-600 bg-white p-4 shadow-sm hover:shadow-md"
                >
                  <span className="font-semibold text-primaria-900">{c.nome}</span>
                  <span className="text-sm text-slate-600">{c.quantidade_produtos} produto(s)</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      {dados.promocoes.length > 0 && (
        <section aria-labelledby="titulo-promocoes" className="py-6">
          <h2 id="titulo-promocoes" className="text-2xl font-bold text-primaria-900">
            Promoções
          </h2>
          <div className="mt-4">
            <GradeProdutos produtos={dados.promocoes} />
          </div>
        </section>
      )}
      {dados.destaques.length > 0 && (
        <section aria-labelledby="titulo-destaques" className="py-6">
          <h2 id="titulo-destaques" className="text-2xl font-bold text-primaria-900">
            Destaques
          </h2>
          <div className="mt-4">
            <GradeProdutos produtos={dados.destaques} />
          </div>
        </section>
      )}
    </>
  );
}

export function PaginaInicial() {
  useTituloPagina("");
  const local = useLocation();
  const contaExcluida = (local.state as { contaExcluida?: boolean } | null)?.contaExcluida;

  return (
    <>
      {contaExcluida && (
        <div className="mx-auto max-w-7xl px-4 pt-6">
          <Alerta tipo="sucesso">
            Sua conta foi excluída e seus dados pessoais foram anonimizados.
          </Alerta>
        </div>
      )}
      <section
        aria-labelledby="titulo-destaque"
        className="bg-gradient-to-br from-primaria-600 to-primaria-900 text-white"
      >
        <div className="mx-auto max-w-7xl px-4 py-16 md:py-20">
          <h1 id="titulo-destaque" className="max-w-3xl text-3xl font-bold md:text-5xl">
            Correias para maquinário, com a medida certa para o seu equipamento
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-primaria-100">
            Encontre sua correia pelo perfil, comprimento ou código do fabricante.
          </p>
          <BuscaRapida />
          <Link to="/catalogo" className="mt-4 inline-block font-semibold text-white underline">
            Ver catálogo
          </Link>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 py-6">
        <SecaoVitrine />
      </div>

      <section aria-labelledby="titulo-diferenciais" className="mx-auto max-w-7xl px-4 py-12">
        <h2 id="titulo-diferenciais" className="text-2xl font-bold text-primaria-900">
          Por que comprar na Elicibelts
        </h2>
        <ul className="mt-6 grid gap-6 md:grid-cols-3">
          {DIFERENCIAIS.map((item) => (
            <li
              key={item.titulo}
              className="rounded-xl border-t-4 border-sucesso-500 bg-white p-6 shadow-sm"
            >
              <h3 className="text-lg font-semibold text-primaria-700">{item.titulo}</h3>
              <p className="mt-2 text-slate-700">{item.texto}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
