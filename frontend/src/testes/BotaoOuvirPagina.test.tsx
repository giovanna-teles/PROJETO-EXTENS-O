import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BotaoOuvirPagina } from "../componentes/acessibilidade/BotaoOuvirPagina";

describe("BotaoOuvirPagina (narração)", () => {
  const speak = vi.fn();
  const cancel = vi.fn();

  beforeEach(() => {
    speak.mockReset();
    cancel.mockReset();
    vi.stubGlobal("speechSynthesis", { speak, cancel });
    vi.stubGlobal(
      "SpeechSynthesisUtterance",
      class {
        lang = "";
        rate = 1;
        onend: (() => void) | null = null;
        onerror: (() => void) | null = null;
        constructor(public text: string) {}
      },
    );
  });

  it("lê o conteúdo principal em português e permite parar", async () => {
    render(
      <>
        <BotaoOuvirPagina />
        <main id="conteudo">Texto da página</main>
      </>,
    );
    // jsdom não implementa innerText: define para o teste.
    Object.defineProperty(document.getElementById("conteudo"), "innerText", {
      value: "Texto da página",
    });

    const botao = screen.getByRole("button", { name: "Ouvir página" });
    expect(botao).toHaveAttribute("aria-pressed", "false");

    await userEvent.click(botao);
    expect(speak).toHaveBeenCalledOnce();
    const fala = speak.mock.calls[0]?.[0] as { text: string; lang: string };
    expect(fala.text).toBe("Texto da página");
    expect(fala.lang).toBe("pt-BR");

    await userEvent.click(screen.getByRole("button", { name: "Parar leitura" }));
    expect(cancel).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Ouvir página" })).toBeInTheDocument();
  });

  it("não exibe o botão quando o navegador não suporta narração", () => {
    vi.unstubAllGlobals();
    const original = Object.getOwnPropertyDescriptor(window, "speechSynthesis");
    // @ts-expect-error — remove a API para simular navegador sem suporte
    delete window.speechSynthesis;
    render(<BotaoOuvirPagina />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    if (original) Object.defineProperty(window, "speechSynthesis", original);
  });
});
