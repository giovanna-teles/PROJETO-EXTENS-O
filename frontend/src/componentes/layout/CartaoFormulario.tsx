import type { ReactNode } from "react";

/** Moldura centralizada das telas de login, cadastro e senha. */
export function CartaoFormulario({
  titulo,
  subtitulo,
  largura = "max-w-md",
  children,
}: {
  titulo: string;
  subtitulo?: ReactNode;
  largura?: string;
  children: ReactNode;
}) {
  return (
    <section className={`mx-auto w-full ${largura} px-4 py-12 sm:py-16`}>
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-lg sm:p-10">
        <div aria-hidden="true" className="mb-5 h-1 w-10 rounded-full bg-secundaria-400" />
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{titulo}</h1>
        {subtitulo && <p className="mt-2 text-slate-600">{subtitulo}</p>}
        <div className="mt-8">{children}</div>
      </div>
    </section>
  );
}
