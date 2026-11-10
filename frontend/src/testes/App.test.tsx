import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { renderizarComRota, simularFetch } from "./utilitarios";

describe("Layout e navegação", () => {
  it("exibe a página inicial com título, link de pular conteúdo e menu", async () => {
    simularFetch(200, { status: "ok", versao: "0.1.0", banco: "ok" });
    renderizarComRota(<App />);

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      /correias para maquinário/i,
    );
    expect(screen.getByRole("link", { name: "Pular para o conteúdo" })).toHaveAttribute(
      "href",
      "#conteudo",
    );
    expect(screen.getByRole("navigation", { name: "Menu principal" })).toBeInTheDocument();
    expect(document.title).toBe("Elicibelts");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Online"));
  });

  it("mostra status instável quando o banco está indisponível", async () => {
    simularFetch(200, { status: "degradado", versao: "0.1.0", banco: "indisponivel" });
    renderizarComRota(<App />);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Instável"));
  });

  it("mostra fora do ar quando a API não responde", async () => {
    simularFetch(500, {});
    renderizarComRota(<App />);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Fora do ar"));
  });

  it("exibe a página 404 para rotas inexistentes", async () => {
    simularFetch(200, { status: "ok", versao: "0.1.0", banco: "ok" });
    renderizarComRota(<App />, "/rota-que-nao-existe");
    expect(screen.getByRole("heading", { name: "Página não encontrada" })).toBeInTheDocument();
    expect(document.title).toBe("Página não encontrada | Elicibelts");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Online"));
  });

  it("navega para o catálogo e move o foco para o conteúdo principal", async () => {
    simularFetch(200, { status: "ok", versao: "0.1.0", banco: "ok" });
    renderizarComRota(<App />);
    await userEvent.click(screen.getByRole("link", { name: "Ver catálogo" }));
    expect(screen.getByRole("heading", { name: "Catálogo" })).toBeInTheDocument();
    expect(document.activeElement).toBe(document.getElementById("conteudo"));
  });

  it("abre e fecha o menu no celular informando o estado ao leitor de tela", async () => {
    simularFetch(200, { status: "ok", versao: "0.1.0", banco: "ok" });
    renderizarComRota(<App />);
    const botao = screen.getByRole("button", { name: "Abrir menu" });
    expect(botao).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(botao);
    expect(screen.getByRole("button", { name: "Fechar menu" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });
});
