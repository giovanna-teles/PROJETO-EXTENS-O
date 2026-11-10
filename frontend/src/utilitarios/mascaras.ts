/** Máscaras aplicadas enquanto o usuário digita. */

import { somenteDigitos } from "./validacao";

export function mascararCpf(valor: string): string {
  const d = somenteDigitos(valor).slice(0, 11);
  return d
    .replace(/^(\d{3})(\d)/, "$1.$2")
    .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d{1,2})$/, ".$1-$2");
}

/** CNPJ numérico ou alfanumérico: XX.XXX.XXX/XXXX-99 */
export function mascararCnpj(valor: string): string {
  const v = valor
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "")
    .slice(0, 14);
  let resultado = v.slice(0, 2);
  if (v.length > 2) resultado += `.${v.slice(2, 5)}`;
  if (v.length > 5) resultado += `.${v.slice(5, 8)}`;
  if (v.length > 8) resultado += `/${v.slice(8, 12)}`;
  if (v.length > 12) resultado += `-${v.slice(12, 14)}`;
  return resultado;
}

export function mascararTelefone(valor: string): string {
  const d = somenteDigitos(valor).slice(0, 11);
  if (d.length <= 2) return d.length ? `(${d}` : "";
  const ddd = `(${d.slice(0, 2)}) `;
  const numero = d.slice(2);
  if (d.length <= 6) return ddd + numero;
  const corte = d.length === 11 ? 5 : 4;
  return `${ddd}${numero.slice(0, corte)}-${numero.slice(corte)}`;
}

export function mascararCep(valor: string): string {
  const d = somenteDigitos(valor).slice(0, 8);
  return d.length > 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d;
}
