import { useId } from "react";
import type { ComponentProps, ReactNode } from "react";

interface PropsCaixaSelecao extends Omit<ComponentProps<"input">, "type"> {
  children: ReactNode;
  erro?: string | undefined;
}

/** Caixa de seleção (checkbox) com texto clicável e erro acessível. */
export function CaixaSelecao({ children, erro, id, ...props }: PropsCaixaSelecao) {
  const idGerado = useId();
  const idCampo = id ?? idGerado;
  const idErro = erro ? `${idCampo}-erro` : undefined;
  return (
    <div>
      <div className="flex items-start gap-3">
        <input
          id={idCampo}
          type="checkbox"
          aria-invalid={erro ? true : undefined}
          aria-describedby={idErro}
          className="mt-0.5 h-4.5 w-4.5 rounded shrink-0 accent-primaria-600"
          {...props}
        />
        <label htmlFor={idCampo} className="text-sm text-slate-700">
          {children}
        </label>
      </div>
      {erro && (
        <p id={idErro} className="mt-1 text-sm font-semibold text-perigo-700">
          {erro}
        </p>
      )}
    </div>
  );
}
