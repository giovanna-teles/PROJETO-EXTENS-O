import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Endereco } from "../servicos/tipos";
import { CLIENTE_LOGADO, corpoEnviado, renderizarApp, resposta, simularApi } from "./utilitarios";

const ENDERECO: Endereco = {
  id: 7,
  apelido: "Fábrica",
  destinatario: "Maria da Silva",
  cep: "01310100",
  logradouro: "Avenida Paulista",
  numero: "1000",
  complemento: null,
  bairro: "Bela Vista",
  cidade: "São Paulo",
  uf: "SP",
  codigo_ibge: "3550308",
  eh_principal: true,
};

describe("Endereços", () => {
  it("preenche o endereço pelo CEP e salva", async () => {
    let lista: Endereco[] = [];
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /minha-conta/enderecos": () => resposta(200, lista),
      "GET /cep/01310100": {
        cep: "01310100",
        logradouro: "Avenida Paulista",
        bairro: "Bela Vista",
        cidade: "São Paulo",
        uf: "SP",
        codigo_ibge: "3550308",
      },
      "POST /minha-conta/enderecos": () => {
        lista = [ENDERECO];
        return resposta(201, ENDERECO);
      },
    });
    renderizarApp("/minha-conta/enderecos");

    expect(await screen.findByText("Você ainda não cadastrou endereços.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Novo endereço" }));
    const formulario = screen.getByRole("form", { name: "Novo endereço" });

    await userEvent.type(within(formulario).getByLabelText(/^CEP/), "01310100");
    await waitFor(() =>
      expect(within(formulario).getByLabelText(/Rua/)).toHaveValue("Avenida Paulista"),
    );
    expect(within(formulario).getByLabelText(/^UF/)).toHaveValue("SP");
    expect(within(formulario).getByLabelText(/^Número/)).toHaveFocus();

    await userEvent.type(within(formulario).getByLabelText(/^Número/), "1000");
    await userEvent.type(within(formulario).getByLabelText(/Destinatário/), "Maria da Silva");
    await userEvent.click(within(formulario).getByRole("button", { name: "Salvar endereço" }));

    expect(await screen.findByText("Endereço cadastrado.")).toBeInTheDocument();
    expect(await screen.findByText("Principal")).toBeInTheDocument();
    expect(corpoEnviado(api, "/minha-conta/enderecos")).toMatchObject({
      cep: "01310-100",
      numero: "1000",
      codigo_ibge: "3550308",
      complemento: null,
    });
  });

  it("CEP não encontrado permite preencher manualmente", async () => {
    simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /minha-conta/enderecos": [],
    });
    renderizarApp("/minha-conta/enderecos");
    await userEvent.click(await screen.findByRole("button", { name: "Novo endereço" }));
    await userEvent.type(screen.getByLabelText(/^CEP/), "99999999");
    expect(await screen.findByText(/CEP não encontrado/)).toBeInTheDocument();
  });

  it("remoção pede confirmação", async () => {
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /minha-conta/enderecos": [ENDERECO],
      "DELETE /minha-conta/enderecos/7": () => resposta(204, null),
    });
    renderizarApp("/minha-conta/enderecos");
    await userEvent.click(await screen.findByRole("button", { name: "Remover Fábrica" }));
    expect(api).not.toHaveBeenCalledWith("/api/v1/minha-conta/enderecos/7", expect.anything());
    await userEvent.click(screen.getByRole("button", { name: "Confirmar remoção" }));
    expect(await screen.findByText("Endereço removido.")).toBeInTheDocument();
  });
});

describe("Aviso de e-mail não confirmado", () => {
  it("permite reenviar o link", async () => {
    simularApi({
      "GET /auth/sessao": { usuario: { ...CLIENTE_LOGADO, email_confirmado: false } },
      "GET /minha-conta/enderecos": [],
      "POST /auth/reenviar-confirmacao": { mensagem: "Enviamos um novo link." },
    });
    renderizarApp("/minha-conta/enderecos");
    await userEvent.click(
      await screen.findByRole("button", { name: "Reenviar link de confirmação" }),
    );
    expect(await screen.findByText("Enviamos um novo link.")).toBeInTheDocument();
  });
});

describe("Privacidade", () => {
  it("exige senha e confirmação para excluir a conta", async () => {
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "POST /minha-conta/excluir": { mensagem: "ok" },
    });
    renderizarApp("/minha-conta/privacidade");
    expect(await screen.findByRole("link", { name: "Baixar meus dados" })).toHaveAttribute(
      "href",
      "/api/v1/minha-conta/exportar",
    );

    await userEvent.click(screen.getByRole("button", { name: "Excluir minha conta" }));
    expect(await screen.findByText(/Informe sua senha/)).toBeInTheDocument();
    expect(screen.getByText(/exclusão é definitiva/, { selector: "p" })).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText(/Sua senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByLabelText(/Entendo que a exclusão/));
    await userEvent.click(screen.getByRole("button", { name: "Excluir minha conta" }));

    expect(await screen.findByRole("link", { name: "Entrar" })).toBeInTheDocument();
    expect(corpoEnviado(api, "/minha-conta/excluir")).toEqual({ senha: "CorreiaForte2026" });
  });
});
