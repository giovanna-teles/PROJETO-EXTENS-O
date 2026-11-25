/**
 * Formatação para exibição. Valores monetários trafegam em CENTAVOS (inteiro) — ADR-08.
 * Datas chegam em UTC e são exibidas no horário de Brasília.
 */

const formatadorMoeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const formatadorDataHora = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});
const formatadorData = new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC" });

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

/** "12345678000199" ou "12ABC34501DE35" -> "12.345.678/0001-99" / "12.ABC.345/01DE-35" */
export function formatarCnpj(cnpj: string): string {
  const v = cnpj.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
  return v.length === 14
    ? `${v.slice(0, 2)}.${v.slice(2, 5)}.${v.slice(5, 8)}/${v.slice(8, 12)}-${v.slice(12)}`
    : cnpj;
}

/** "01310100" -> "01310-100" */
export function formatarCep(cep: string): string {
  const d = cep.replace(/\D/g, "");
  return d.length === 8 ? d.replace(/(\d{5})(\d{3})/, "$1-$2") : cep;
}

/** "+5511987654321" -> "(11) 98765-4321" */
export function formatarTelefone(telefone: string): string {
  let d = telefone.replace(/\D/g, "");
  if (d.startsWith("55") && d.length > 11) d = d.slice(2);
  if (d.length === 11) return d.replace(/(\d{2})(\d{5})(\d{4})/, "($1) $2-$3");
  if (d.length === 10) return d.replace(/(\d{2})(\d{4})(\d{4})/, "($1) $2-$3");
  return telefone;
}

export function formatarDataHora(iso: string | null): string {
  return iso ? formatadorDataHora.format(new Date(iso)) : "—";
}

/** "1990-05-20" -> "20/05/1990" (data sem horário). */
export function formatarData(iso: string | null): string {
  return iso ? formatadorData.format(new Date(`${iso}T00:00:00Z`)) : "—";
}
