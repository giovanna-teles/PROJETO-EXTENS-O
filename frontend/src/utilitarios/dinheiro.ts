/**
 * Conversão de valores digitados em reais ("1.234,56") para centavos (123456) e vice-versa.
 * A API trabalha sempre com centavos inteiros (ADR-08).
 */

/** Retorna null se o texto não for um valor válido. */
export function reaisParaCentavos(texto: string): number | null {
  const limpo = texto.replace(/[R$\s]/g, "");
  if (!/^\d{1,3}(\.\d{3})*(,\d{1,2})?$|^\d+(,\d{1,2})?$/.test(limpo)) return null;
  const [inteiro = "0", decimal = ""] = limpo.replace(/\./g, "").split(",");
  return Number(inteiro) * 100 + Number(decimal.padEnd(2, "0"));
}

/** 123456 -> "1.234,56" (sem o símbolo, para campos de formulário). */
export function centavosParaReais(centavos: number | null | undefined): string {
  if (centavos === null || centavos === undefined) return "";
  return (centavos / 100).toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}
