/**
 * Formatação para exibição. Valores monetários trafegam em CENTAVOS (inteiro) — ADR-08.
 */

const formatadorMoeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

/** 12345 -> "R$ 123,45" */
export function formatarMoeda(centavos: number): string {
  if (!Number.isInteger(centavos)) {
    throw new TypeError("Valor monetário deve ser um inteiro em centavos.");
  }
  return formatadorMoeda.format(centavos / 100);
}

/** "12345678901" -> "123.456.789-01" */
export function formatarCpf(cpf: string): string {
  const d = cpf.replace(/\D/g, "");
  return d.length === 11 ? d.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, "$1.$2.$3-$4") : cpf;
}

/** "12345678000199" -> "12.345.678/0001-99" */
export function formatarCnpj(cnpj: string): string {
  const d = cnpj.replace(/\D/g, "");
  return d.length === 14
    ? d.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, "$1.$2.$3/$4-$5")
    : cnpj;
}

/** "01310100" -> "01310-100" */
export function formatarCep(cep: string): string {
  const d = cep.replace(/\D/g, "");
  return d.length === 8 ? d.replace(/(\d{5})(\d{3})/, "$1-$2") : cep;
}
