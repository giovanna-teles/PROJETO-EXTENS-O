import { describe, expect, it, vi } from "vitest";

import { ErroApi, requisitar } from "../servicos/api";
import { formatarCep, formatarCnpj, formatarCpf, formatarMoeda } from "../utilitarios/formatacao";
import { simularFetch } from "./utilitarios";

describe("formatação", () => {
  it("formata centavos em reais", () => {
    expect(formatarMoeda(12345)).toBe("R$ 123,45");
    expect(formatarMoeda(0)).toBe("R$ 0,00");
  });

  it("recusa valores monetários não inteiros (ADR-08)", () => {
    expect(() => formatarMoeda(10.5)).toThrow(TypeError);
  });

  it("formata documentos e CEP", () => {
    expect(formatarCpf("12345678901")).toBe("123.456.789-01");
    expect(formatarCnpj("12345678000199")).toBe("12.345.678/0001-99");
    expect(formatarCep("01310100")).toBe("01310-100");
    expect(formatarCep("123")).toBe("123");
  });
});

describe("cliente da API", () => {
  it("retorna o JSON em caso de sucesso", async () => {
    const fetch = simularFetch(200, { ok: true });
    await expect(requisitar("/x")).resolves.toEqual({ ok: true });
    expect(fetch).toHaveBeenCalledWith(
      "/api/v1/x",
      expect.objectContaining({ credentials: "same-origin" }),
    );
  });

  it("converte o erro padronizado do back-end em ErroApi", async () => {
    simularFetch(422, {
      erro: {
        codigo: "ESTOQUE_INSUFICIENTE",
        mensagem: "Estoque insuficiente.",
        id_correlacao: "abc",
        detalhes: [{ campo: "quantidade", mensagem: "inválido" }],
      },
    });
    const erro = await requisitar("/x").catch((e: unknown) => e);
    expect(erro).toBeInstanceOf(ErroApi);
    expect(erro).toMatchObject({
      status: 422,
      codigo: "ESTOQUE_INSUFICIENTE",
      message: "Estoque insuficiente.",
      idCorrelacao: "abc",
    });
  });

  it("usa mensagem genérica quando a resposta não é JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("falha", { status: 502 })));
    const erro = (await requisitar("/x").catch((e: unknown) => e)) as ErroApi;
    expect(erro.codigo).toBe("ERRO_DESCONHECIDO");
    expect(erro.message).toMatch(/tente novamente/i);
  });

  it("retorna undefined para 204", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(requisitar("/x", { method: "DELETE" })).resolves.toBeUndefined();
  });
});
