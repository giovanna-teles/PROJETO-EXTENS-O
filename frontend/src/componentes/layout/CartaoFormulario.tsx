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
    <section className={`mx-auto w-full ${largura} px-4 py-10`}>
      <div className="rounded-2xl bg-white p-6 shadow-md sm:p-8">
        <h1 className="text-2xl font-bold text-primaria-900">{titulo}</h1>
        {subtitulo && <p className="mt-2 text-slate-700">{subtitulo}</p>}
        <div className="mt-6">{children}</div>
      </div>
    </section>
  );
}
