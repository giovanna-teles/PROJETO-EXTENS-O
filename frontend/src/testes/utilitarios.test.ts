import { describe, expect, it } from "vitest";

import { destinoSeguro } from "../rotas/RotaProtegida";
import { descreverAcao } from "../paginas/admin/PaginaAuditoria";
import { formatarCnpj, formatarData, formatarTelefone } from "../utilitarios/formatacao";
import { mascararCep, mascararCnpj, mascararCpf, mascararTelefone } from "../utilitarios/mascaras";
import { problemasSenha, validarCnpj, validarCpf, validarTelefone } from "../utilitarios/validacao";

describe("validação (espelha o servidor)", () => {
  it("CPF", () => {
    expect(validarCpf("529.982.247-25")).toBe(true);
    expect(validarCpf("529.982.247-24")).toBe(false);
    expect(validarCpf("111.111.111-11")).toBe(false);
  });

  it("CNPJ numérico e alfanumérico", () => {
    expect(validarCnpj("11.222.333/0001-81")).toBe(true);
    expect(validarCnpj("12.ABC.345/01DE-35")).toBe(true);
    expect(validarCnpj("12abc34501de35")).toBe(true);
    expect(validarCnpj("12.ABC.345/01DE-36")).toBe(false);
    expect(validarCnpj("00000000000000")).toBe(false);
  });

  it("telefone", () => {
    expect(validarTelefone("(11) 98765-4321")).toBe(true);
    expect(validarTelefone("1133334444")).toBe(true);
    expect(validarTelefone("+55 11 98765-4321")).toBe(true);
    expect(validarTelefone("11 88765-4321")).toBe(false);
    expect(validarTelefone("123")).toBe(false);
  });

  it("senha", () => {
    expect(problemasSenha("CorreiaForte2026")).toEqual([]);
    expect(problemasSenha("curta1")).toHaveLength(1);
    expect(problemasSenha("somenteletras")).toEqual(["A senha deve conter letras e números."]);
  });
});

describe("máscaras", () => {
  it("formata enquanto digita", () => {
    expect(mascararCpf("5299822")).toBe("529.982.2");
    expect(mascararCpf("52998224725999")).toBe("529.982.247-25");
    expect(mascararCnpj("12abc345")).toBe("12.ABC.345");
    expect(mascararCnpj("12abc34501de35")).toBe("12.ABC.345/01DE-35");
    expect(mascararTelefone("11")).toBe("(11");
    expect(mascararTelefone("1133334444")).toBe("(11) 3333-4444");
    expect(mascararTelefone("11987654321")).toBe("(11) 98765-4321");
    expect(mascararTelefone("")).toBe("");
    expect(mascararCep("01310100")).toBe("01310-100");
  });

  it("formata dados vindos da API", () => {
    expect(formatarTelefone("+5511987654321")).toBe("(11) 98765-4321");
    expect(formatarTelefone("+551133334444")).toBe("(11) 3333-4444");
    expect(formatarCnpj("12ABC34501DE35")).toBe("12.ABC.345/01DE-35");
    expect(formatarData("1990-05-20")).toBe("20/05/1990");
    expect(formatarData(null)).toBe("—");
  });
});

describe("segurança de navegação", () => {
  it("só redireciona para caminhos internos compatíveis com o perfil", () => {
    expect(destinoSeguro("/minha-conta/enderecos", "CLIENTE")).toBe("/minha-conta/enderecos");
    expect(destinoSeguro("https://site-malicioso.com", "CLIENTE")).toBe("/minha-conta");
    expect(destinoSeguro("//site-malicioso.com", "CLIENTE")).toBe("/minha-conta");
    expect(destinoSeguro("/\\site-malicioso.com", "CLIENTE")).toBe("/minha-conta");
    expect(destinoSeguro("/admin/clientes", "CLIENTE")).toBe("/minha-conta");
    expect(destinoSeguro("/admin/clientes", "ADMIN")).toBe("/admin/clientes");
    expect(destinoSeguro(null, "ADMIN")).toBe("/admin");
  });

  it("descreve ações de auditoria em português legível", () => {
    expect(descreverAcao("CLIENTE_BLOQUEADO")).toBe("Cliente bloqueado");
  });
});
