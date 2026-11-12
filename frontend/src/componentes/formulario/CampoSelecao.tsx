import { useId } from "react";
import type { ComponentProps } from "react";

import { CLASSE_ENTRADA } from "./Campo";

interface PropsCampoSelecao extends ComponentProps<"select"> {
  rotulo: string;
  opcoes: readonly { valor: string; texto: string }[];
  erro?: string | undefined;
  obrigatorio?: boolean;
}

export function CampoSelecao({
  rotulo,
  opcoes,
  erro,
  obrigatorio,
  id,
  className,
  ...props
}: PropsCampoSelecao) {
  const idGerado = useId();
  const idCampo = id ?? idGerado;
  const idErro = erro ? `${idCampo}-erro` : undefined;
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
      <select
        id={idCampo}
        aria-invalid={erro ? true : undefined}
        aria-describedby={idErro}
        aria-required={obrigatorio || undefined}
        className={CLASSE_ENTRADA}
        {...props}
      >
        {opcoes.map((opcao) => (
          <option key={opcao.valor} value={opcao.valor}>
            {opcao.texto}
          </option>
        ))}
      </select>
      {erro && (
        <p id={idErro} className="mt-1 text-sm font-semibold text-perigo-700">
          {erro}
        </p>
      )}
    </div>
  );
}
