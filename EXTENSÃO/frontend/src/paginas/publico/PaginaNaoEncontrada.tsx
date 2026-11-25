import { Link } from "react-router";

import { useTituloPagina } from "../../hooks/useTituloPagina";

export function PaginaNaoEncontrada() {
  useTituloPagina("Página não encontrada");
  return (
    <section className="mx-auto max-w-3xl px-4 py-16 text-center">
      <p className="font-titulo text-6xl font-bold text-primaria-600" aria-hidden="true">
        404
      </p>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Página não encontrada
      </h1>
      <p className="mt-4 text-slate-700">O endereço acessado não existe ou foi removido.</p>
      <Link to="/" className="mt-6 inline-block font-semibold text-primaria-600 underline">
        Voltar para o início
      </Link>
    </section>
  );
}
