import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { CarrosselCategorias } from "../../componentes/catalogo/CarrosselCategorias";
import { GradeProdutos } from "../../componentes/catalogo/CartaoProduto";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { catalogo } from "../../servicos/catalogo";
import type { Vitrine } from "../../servicos/tiposCatalogo";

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
      className="mt-10 flex max-w-xl gap-2 rounded-xl bg-white p-1.5 shadow-lg ring-1 ring-white/10"
    >
      <label htmlFor="busca-home" className="sr-only">
        Buscar por perfil, medida ou código
      </label>
      <input
        id="busca-home"
        name="busca"
        type="search"
        placeholder="Ex.: A32, SPZ 1000, 6PK1200"
        className="min-w-0 flex-1 rounded-lg border-0 bg-transparent px-4 py-3 text-slate-900 placeholder:text-slate-500 focus:ring-0 focus:outline-none"
      />
      <button
        type="submit"
        className="rounded-lg bg-primaria-600 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-primaria-700"
      >
        Buscar
      </button>
    </form>
  );
}

function SecaoVitrine({ dados }: { dados: Vitrine }) {
  return (
    <>
      {dados.promocoes.length > 0 && (
        <section aria-labelledby="titulo-promocoes" className="py-6">
          <h2 id="titulo-promocoes" className="text-xl font-semibold tracking-tight text-slate-900">
            Promoções
          </h2>
          <div className="mt-4">
            <GradeProdutos produtos={dados.promocoes} />
          </div>
        </section>
      )}
      {dados.destaques.length > 0 && (
        <section aria-labelledby="titulo-destaques" className="py-6">
          <h2 id="titulo-destaques" className="text-xl font-semibold tracking-tight text-slate-900">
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
  const { dados, erro, carregando } = useCarregar(catalogo.vitrine, []);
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
        className="relative isolate overflow-hidden bg-primaria-950 text-white"
      >
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_80%_60%_at_70%_0%,rgba(31,61,122,0.9),transparent_70%)]"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 [mask-image:linear-gradient(to_bottom,black,transparent)] bg-[linear-gradient(to_right,rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.05)_1px,transparent_1px)] bg-[size:48px_48px]"
        />
        <div className="mx-auto max-w-7xl px-4 pt-16 pb-12 sm:px-6 md:pt-24 md:pb-14">
          <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,1fr)_380px]">
            <div>
              <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium tracking-wider text-secundaria-400 uppercase">
                <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-secundaria-400" />
                Transmissão de potência
              </p>
              <h1
                id="titulo-destaque"
                className="max-w-3xl text-4xl leading-[1.1] font-semibold tracking-tight text-balance md:text-6xl"
              >
                Correias para maquinário, com a medida certa para o seu equipamento
              </h1>
              <p className="mt-6 max-w-2xl text-lg leading-relaxed text-slate-300">
                Encontre sua correia pelo perfil, comprimento ou código do fabricante.
              </p>
              <BuscaRapida />
              <Link
                to="/catalogo"
                className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-white underline decoration-white/40 underline-offset-4 hover:decoration-white"
              >
                Ver catálogo
              </Link>
            </div>
            <img
              src="/ilustracoes/atendente-correia.svg"
              alt=""
              width={380}
              height={432}
              className="hidden w-full select-none [mask-image:linear-gradient(to_bottom,black_78%,transparent)] lg:block"
              draggable={false}
            />
          </div>

          {dados && dados.categorias.length > 0 && (
            <section
              aria-labelledby="titulo-categorias"
              className="mt-14 border-t border-white/10 pt-8 md:mt-16"
            >
              <div className="mb-5 flex items-end justify-between gap-4">
                <div>
                  <p className="text-xs font-medium tracking-[0.14em] text-secundaria-400 uppercase">
                    Navegue por tipo
                  </p>
                  <h2 id="titulo-categorias" className="mt-1 text-xl font-semibold text-white">
                    Categorias
                  </h2>
                </div>
                <Link
                  to="/catalogo"
                  className="text-sm font-medium text-slate-300 underline decoration-white/30 underline-offset-4 hover:text-white hover:decoration-white"
                >
                  Ver todas
                </Link>
              </div>
              <CarrosselCategorias categorias={dados.categorias} />
            </section>
          )}
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        {carregando && <Carregando texto="Carregando produtos…" />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && <SecaoVitrine dados={dados} />}
      </div>

      <section
        aria-labelledby="titulo-diferenciais"
        className="mx-auto max-w-7xl px-4 py-12 sm:px-6"
      >
        <h2
          id="titulo-diferenciais"
          className="text-xl font-semibold tracking-tight text-slate-900"
        >
          Por que comprar na Elicibelts
        </h2>
        <ul className="mt-6 grid gap-px overflow-hidden rounded-2xl border border-slate-200/80 bg-slate-200/80 md:grid-cols-3">
          {DIFERENCIAIS.map((item) => (
            <li key={item.titulo} className="bg-white p-8">
              <span
                aria-hidden="true"
                className="mb-5 block h-1 w-8 rounded-full bg-secundaria-400"
              />
              <h3 className="text-base font-semibold text-slate-900">{item.titulo}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.texto}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
