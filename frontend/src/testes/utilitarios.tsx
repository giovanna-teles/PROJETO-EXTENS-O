import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

/** Renderiza dentro de um roteador em memória, na rota informada. */
export function renderizarComRota(elemento: ReactElement, rota = "/") {
  return render(<MemoryRouter initialEntries={[rota]}>{elemento}</MemoryRouter>);
}

/** Substitui o fetch global por uma resposta fixa. */
export function simularFetch(status: number, corpo: unknown) {
  const simulado = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(corpo), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", simulado);
  return simulado;
}
