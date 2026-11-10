import { Link } from "react-router";

import { useTituloPagina } from "../../hooks/useTituloPagina";

/** Placeholder das telas que serão entregues nas próximas etapas. */
export function PaginaEmConstrucao({ titulo }: { titulo: string }) {
  useTituloPagina(titulo);
  return (
    <section className="mx-auto max-w-3xl px-4 py-16 text-center">
      <h1 className="text-3xl font-bold text-primaria-900">{titulo}</h1>
      <p className="mt-4 text-slate-700">Esta página está em construção e chega em breve.</p>
      <Link to="/" className="mt-6 inline-block font-semibold text-primaria-600 underline">
        Voltar para o início
      </Link>
    </section>
  );
}
