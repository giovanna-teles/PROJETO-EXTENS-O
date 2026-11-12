import { useId } from "react";
import type { ComponentProps, ReactNode } from "react";

interface PropsCampo extends ComponentProps<"input"> {
  rotulo: string;
  erro?: string | undefined;
  dica?: ReactNode;
  obrigatorio?: boolean;
}

export const CLASSE_ENTRADA =
  "w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-[15px] text-slate-900 shadow-xs " +
  "transition-colors placeholder:text-slate-500 hover:border-slate-400 " +
  "focus:border-primaria-600 focus:ring-4 focus:ring-primaria-100 focus:outline-none " +
  "aria-[invalid=true]:border-perigo-700 disabled:bg-slate-100 read-only:bg-slate-100";

/**
 * Campo de texto acessível (WCAG 1.3.1, 3.3.1, 3.3.2):
 * rótulo visível ligado ao campo, dica e erro anunciados pelo leitor de tela via
 * aria-describedby, e aria-invalid quando há erro.
 */
export function Campo({ rotulo, erro, dica, obrigatorio, id, className, ...props }: PropsCampo) {
  const idGerado = useId();
  const idCampo = id ?? idGerado;
  const idDica = dica ? `${idCampo}-dica` : undefined;
  const idErro = erro ? `${idCampo}-erro` : undefined;
  const descricao = [idDica, idErro].filter(Boolean).join(" ") || undefined;

  return (
    <div className={className}>
      <label htmlFor={idCampo} className="mb-1.5 block text-sm font-medium text-slate-700">
        {rotulo}
        {obrigatorio && (
          <span className="text-perigo-700" aria-hidden="true">
            {" "}
            *
          </span>
        )}
      </label>
      <input
        id={idCampo}
        aria-invalid={erro ? true : undefined}
        aria-describedby={descricao}
        aria-required={obrigatorio || undefined}
        className={CLASSE_ENTRADA}
        {...props}
      />
      {dica && (
        <p id={idDica} className="mt-1 text-sm text-slate-600">
          {dica}
        </p>
      )}
      {erro && (
        <p id={idErro} className="mt-1 text-sm font-semibold text-perigo-700">
          {erro}
        </p>
      )}
    </div>
  );
}
