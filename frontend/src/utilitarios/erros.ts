import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import { ErroApi } from "../servicos/api";

/**
 * Leva os erros por campo devolvidos pela API para o formulário.
 * Retorna a mensagem geral para exibir no topo (ou null se todos os erros eram de campos).
 */
export function aplicarErrosApi<T extends FieldValues>(
  erro: unknown,
  setError: UseFormSetError<T>,
  camposDoFormulario: readonly string[],
): string | null {
  if (!(erro instanceof ErroApi)) {
    return "Não foi possível concluir a operação. Tente novamente.";
  }
  let algumCampo = false;
  for (const detalhe of erro.detalhes) {
    const campo = detalhe.campo.split(".").pop() ?? "";
    if (camposDoFormulario.includes(campo)) {
      setError(campo as Path<T>, { type: "servidor", message: detalhe.mensagem });
      algumCampo = true;
    }
  }
  if (algumCampo && erro.status === 422) return null;
  return mensagemErro(erro);
}

export function mensagemErro(erro: unknown): string {
  if (erro instanceof ErroApi) {
    return erro.idCorrelacao && erro.status >= 500
      ? `${erro.message} (código: ${erro.idCorrelacao})`
      : erro.message;
  }
  return "Não foi possível concluir a operação. Tente novamente.";
}
