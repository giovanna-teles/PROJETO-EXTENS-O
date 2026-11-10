/**
 * Validações no navegador — apenas para dar retorno rápido ao usuário.
 * A fonte da verdade é SEMPRE o servidor (doc 06: regra de negócio não fica só no front).
 */

export const somenteDigitos = (valor: string) => valor.replace(/\D/g, "");

export function validarCpf(cpf: string): boolean {
  const d = somenteDigitos(cpf);
  if (d.length !== 11 || /^(\d)\1{10}$/.test(d)) return false;
  for (const posicao of [9, 10]) {
    let soma = 0;
    for (let i = 0; i < posicao; i++) soma += Number(d[i]) * (posicao + 1 - i);
    if (((soma * 10) % 11) % 10 !== Number(d[posicao])) return false;
  }
  return true;
}

/** Normaliza CNPJ (aceita o formato alfanumérico vigente desde 07/2026). */
export const normalizarCnpj = (cnpj: string) => cnpj.replace(/[.\-/\s]/g, "").toUpperCase();

export function validarCnpj(cnpj: string): boolean {
  const valor = normalizarCnpj(cnpj);
  if (!/^[A-Z0-9]{12}\d{2}$/.test(valor) || /^(.)\1{13}$/.test(valor)) return false;
  const valores = [...valor].map((c) => c.charCodeAt(0) - 48);
  const pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  for (const tamanho of [12, 13]) {
    const p = tamanho === 12 ? pesos : [6, ...pesos];
    const resto = valores.slice(0, tamanho).reduce((soma, v, i) => soma + v * (p[i] ?? 0), 0) % 11;
    const digito = resto < 2 ? 0 : 11 - resto;
    if (digito !== valores[tamanho]) return false;
  }
  return true;
}

export function validarTelefone(telefone: string): boolean {
  let d = somenteDigitos(telefone);
  if (d.startsWith("55") && (d.length === 12 || d.length === 13)) d = d.slice(2);
  if (d.length !== 10 && d.length !== 11) return false;
  if (Number(d.slice(0, 2)) < 11) return false;
  return d.length === 10 || d[2] === "9";
}

export const TAMANHO_MINIMO_SENHA = 10;

/** Espelha a política do servidor (RN-CLI-05) para avisar antes do envio. */
export function problemasSenha(senha: string): string[] {
  const problemas: string[] = [];
  if (senha.length < TAMANHO_MINIMO_SENHA)
    problemas.push(`A senha deve ter pelo menos ${TAMANHO_MINIMO_SENHA} caracteres.`);
  if (!/[A-Za-zÀ-ÿ]/.test(senha) || !/\d/.test(senha))
    problemas.push("A senha deve conter letras e números.");
  return problemas;
}
