import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ADMIN_LOGADO, CLIENTE_LOGADO, renderizarApp, resposta, simularApi } from "./utilitarios";

describe("Layout e navegação", () => {
  it("exibe a página inicial com título, link de pular conteúdo e menu", async () => {
    simularApi({});
    renderizarApp();

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      /correias para maquinário/i,
    );
    expect(screen.getByRole("link", { name: "Pular para o conteúdo" })).toHaveAttribute(
      "href",
      "#conteudo",
    );
    expect(screen.getByRole("navigation", { name: "Menu principal" })).toBeInTheDocument();
    expect(document.title).toBe("Elicibelts");
    await waitFor(() => expect(screen.getByTestId("status-sistema")).toHaveTextContent("Online"));
    expect(await screen.findByRole("link", { name: "Entrar" })).toBeInTheDocument();
  });

  it("mostra status instável quando o banco está indisponível", async () => {
    simularApi({ "GET /saude": { status: "degradado", versao: "x", banco: "indisponivel" } });
    renderizarApp();
    await waitFor(() => expect(screen.getByTestId("status-sistema")).toHaveTextContent("Instável"));
  });

  it("mostra fora do ar quando a API não responde", async () => {
    simularApi({ "GET /saude": () => resposta(500, {}) });
    renderizarApp();
    await waitFor(() =>
      expect(screen.getByTestId("status-sistema")).toHaveTextContent("Fora do ar"),
    );
  });

  it("exibe a página 404 para rotas inexistentes", async () => {
    simularApi({});
    renderizarApp("/rota-que-nao-existe");
    expect(screen.getByRole("heading", { name: "Página não encontrada" })).toBeInTheDocument();
    expect(document.title).toBe("Página não encontrada | Elicibelts");
    await waitFor(() => expect(screen.getByTestId("status-sistema")).toHaveTextContent("Online"));
  });

  it("navega para o catálogo e move o foco para o conteúdo principal", async () => {
    simularApi({});
    renderizarApp();
    await userEvent.click(screen.getByRole("link", { name: "Ver catálogo" }));
    expect(screen.getByRole("heading", { name: "Catálogo" })).toBeInTheDocument();
    expect(document.activeElement).toBe(document.getElementById("conteudo"));
  });

  it("abre e fecha o menu no celular informando o estado ao leitor de tela", async () => {
    simularApi({});
    renderizarApp();
    const botao = screen.getByRole("button", { name: "Abrir menu" });
    expect(botao).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(botao);
    expect(screen.getByRole("button", { name: "Fechar menu" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });
});

describe("Sessão no cabeçalho e rotas protegidas", () => {
  it("cliente logado vê 'Minha conta' e 'Sair'", async () => {
    simularApi({ "GET /auth/sessao": { usuario: CLIENTE_LOGADO } });
    renderizarApp();
    expect(await screen.findByRole("link", { name: "Minha conta" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sair" })).toBeInTheDocument();
  });

  it("sair encerra a sessão e volta a mostrar 'Entrar'", async () => {
    const api = simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "POST /auth/sair": { mensagem: "ok" },
    });
    renderizarApp();
    await userEvent.click(await screen.findByRole("button", { name: "Sair" }));
    expect(await screen.findByRole("link", { name: "Entrar" })).toBeInTheDocument();
    expect(api).toHaveBeenCalledWith("/api/v1/auth/sair", expect.anything());
  });

  it("visitante que abre /minha-conta é levado ao login", async () => {
    simularApi({});
    renderizarApp("/minha-conta");
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
  });

  it("cliente que tenta abrir /admin é levado para a própria conta", async () => {
    simularApi({
      "GET /auth/sessao": { usuario: CLIENTE_LOGADO },
      "GET /minha-conta": {
        ...CLIENTE_LOGADO,
        tipo_pessoa: "PF",
        email_confirmado_em: null,
        telefone: "+5511987654321",
        cpf: "52998224725",
        data_nascimento: "1990-05-20",
        cnpj: null,
        razao_social: null,
        nome_fantasia: null,
        inscricao_estadual: null,
        criado_em: "2026-11-10T12:00:00Z",
      },
    });
    renderizarApp("/admin/clientes");
    expect(await screen.findByRole("heading", { name: "Minha conta" })).toBeInTheDocument();
  });

  it("administrador vê o painel administrativo", async () => {
    simularApi({ "GET /auth/sessao": { usuario: ADMIN_LOGADO } });
    renderizarApp("/admin");
    expect(
      await screen.findByRole("heading", { name: "Painel administrativo" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Menu administrativo" })).toBeInTheDocument();
  });
});
