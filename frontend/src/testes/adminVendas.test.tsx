import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ADMIN_LOGADO, corpoEnviado, renderizarApp, resposta, simularApi } from "./utilitarios";

const BASE = {
  "GET /auth/sessao": { usuario: ADMIN_LOGADO },
  "GET /admin/categorias": [
    { id: 1, nome: "Clássicas", slug: "c", descricao: null, ordem: 0, eh_ativo: true },
  ],
  "GET /admin/estoque/alertas": [],
};

describe("Cupons", () => {
  it("cria cupom em reais para SKUs específicos", async () => {
    const api = simularApi({
      ...BASE,
      "GET /admin/cupons": [],
      "POST /admin/cupons": () => resposta(201, {}),
    });
    renderizarApp("/admin/cupons");
    await userEvent.click(await screen.findByRole("button", { name: "Novo cupom" }));
    await userEvent.type(screen.getByLabelText(/^Código/), "frete15");
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "VALOR_FIXO");
    await userEvent.type(screen.getByLabelText(/^Desconto \(R\$\)/), "15,00");
    await userEvent.type(screen.getByLabelText(/^Pedido mínimo/), "100,00");
    await userEvent.type(screen.getByLabelText(/^Limite por cliente/), "1");
    await userEvent.selectOptions(screen.getByLabelText("Vale para"), "PRODUTOS");
    await userEvent.type(screen.getByLabelText(/^SKUs/), "ELC-A32, ELC-B50");
    await userEvent.click(screen.getByRole("button", { name: "Salvar cupom" }));

    await waitFor(() => expect(corpoEnviado(api, "/admin/cupons")).toBeDefined());
    expect(corpoEnviado(api, "/admin/cupons")).toMatchObject({
      codigo: "frete15",
      tipo: "VALOR_FIXO",
      valor: 1500,
      valor_minimo_pedido_centavos: 10000,
      limite_usos_total: null,
      limite_usos_por_cliente: 1,
      escopo: "PRODUTOS",
      skus: ["ELC-A32", "ELC-B50"],
      eh_ativo: true,
    });
    expect(await screen.findByText("Cupom FRETE15 salvo.")).toBeInTheDocument();
  });
});

describe("Configurações", () => {
  it("salva frete grátis e CEP de origem em centavos/dígitos", async () => {
    const api = simularApi({
      ...BASE,
      "GET /admin/configuracoes/loja": {
        cep_origem: null, frete_gratis_ativo: false, frete_gratis_valor_minimo_centavos: 0,
        valor_minimo_pedido_centavos: 0, provedor_frete: "tabela", melhor_envio_configurado: false,
        melhor_envio_ambiente: "sandbox",
      },
      "GET /admin/frete/tabela": [],
      "GET /admin/configuracoes/pagamento": {
        pix_manual_ativo: false, pix_chave: null, pix_titular: null, transferencia_ativa: false,
        transferencia_instrucoes: null, pix_automatico_ativo: false, desconto_pix_percentual: 0,
        expiracao_pix_minutos: 30, expiracao_transferencia_horas: 72, gateway_disponivel: false,
      },
      "PUT /admin/configuracoes/loja": () => resposta(200, {}),
    }); // prettier-ignore
    renderizarApp("/admin/configuracoes");
    expect(await screen.findByText("sem token")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(/^CEP de origem/), "01310100");
    await userEvent.click(screen.getByLabelText("Oferecer frete grátis"));
    const valor = screen.getByLabelText(/^Frete grátis a partir de/);
    await userEvent.clear(valor);
    await userEvent.type(valor, "300,00");
    await userEvent.click(screen.getByRole("button", { name: "Salvar configurações" }));
    expect(await screen.findByText("Configurações salvas.")).toBeInTheDocument();
    expect(corpoEnviado(api, "/admin/configuracoes/loja")).toEqual({
      cep_origem: "01310100",
      frete_gratis_ativo: true,
      frete_gratis_valor_minimo_centavos: 30000,
      valor_minimo_pedido_centavos: 0,
      provedor_frete: "tabela",
    });
  });
});
