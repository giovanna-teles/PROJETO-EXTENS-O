import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

/**
 * Etapa 1 — Fundação: o sistema sobe de ponta a ponta (navegador → React → FastAPI → SQLite),
 * é navegável, seguro (cabeçalhos) e acessível (WCAG 2.1 AA via axe).
 */

test.describe("Fundação do sistema", () => {
  test("página inicial carrega e o sistema está online", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle("Elicibelts");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Correias para maquinário",
    );
    await expect(page.getByTestId("status-sistema")).toContainText("Online");
  });

  test("API de saúde responde com o banco OK", async ({ request }) => {
    const resposta = await request.get("/api/v1/saude");
    expect(resposta.ok()).toBeTruthy();
    expect(await resposta.json()).toMatchObject({ status: "ok", banco: "ok" });
  });

  test("respostas trazem cabeçalhos de segurança", async ({ page }) => {
    const resposta = await page.goto("/");
    const cabecalhos = resposta?.headers() ?? {};
    expect(cabecalhos["content-security-policy"]).toContain(
      "default-src 'self'",
    );
    expect(cabecalhos["x-frame-options"]).toBe("DENY");
    expect(cabecalhos["x-content-type-options"]).toBe("nosniff");
  });

  test("acesso direto a uma rota do front (recarregar a página) funciona", async ({
    page,
  }) => {
    await page.goto("/catalogo");
    await expect(page.getByRole("heading", { name: "Catálogo" })).toBeVisible();
    await expect(page).toHaveTitle("Catálogo | Elicibelts");
  });

  test("rota inexistente mostra a página 404", async ({ page }) => {
    await page.goto("/pagina-que-nao-existe");
    await expect(
      page.getByRole("heading", { name: "Página não encontrada" }),
    ).toBeVisible();
    await page.getByRole("link", { name: "Voltar para o início" }).click();
    await expect(page).toHaveURL("/");
  });

  test("rota de API inexistente retorna erro padronizado em JSON", async ({
    request,
  }) => {
    const resposta = await request.get("/api/v1/nao-existe");
    expect(resposta.status()).toBe(404);
    const corpo = await resposta.json();
    expect(corpo.erro.codigo).toBe("NAO_ENCONTRADO");
    expect(corpo.erro.id_correlacao).toBe(resposta.headers()["x-request-id"]);
  });
});

test.describe("Navegação", () => {
  test("do início ao catálogo pelo botão principal", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: "Ver catálogo" }).click();
    await expect(page).toHaveURL("/catalogo");
    await expect(page.getByRole("heading", { name: "Catálogo" })).toBeVisible();
  });

  test("menu do celular abre e fecha", async ({ page, isMobile }) => {
    test.skip(!isMobile, "Menu recolhível existe apenas em telas pequenas");
    await page.goto("/");
    const menu = page.getByRole("navigation", { name: "Menu principal" });
    await expect(menu).toBeHidden();
    await page.getByRole("button", { name: "Abrir menu" }).click();
    await expect(menu).toBeVisible();
    await menu.getByRole("link", { name: "Catálogo" }).click();
    await expect(page).toHaveURL("/catalogo");
    await expect(menu).toBeHidden();
  });
});

test.describe("Acessibilidade", () => {
  for (const rota of ["/", "/catalogo", "/pagina-que-nao-existe"]) {
    test(`sem violações WCAG 2.1 AA em ${rota}`, async ({ page }) => {
      await page.goto(rota);
      await expect(page.getByTestId("status-sistema")).toContainText("Online");
      const resultado = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      expect(
        resultado.violations,
        JSON.stringify(resultado.violations, null, 2),
      ).toEqual([]);
    });
  }

  test("primeiro Tab leva ao link 'Pular para o conteúdo'", async ({
    page,
    isMobile,
    browserName,
  }) => {
    test.skip(isMobile, "Navegação por teclado físico é testada no desktop");
    // O WebKit (base do Safari) não leva o foco a links com Tab por padrão ("tabsToLinks"
    // desligado) e no Windows não há como ativar. Coberto por Chromium e Firefox.
    test.skip(
      browserName === "webkit",
      "WebKit não foca links com Tab por padrão",
    );
    await page.goto("/");
    await page.keyboard.press("Tab");
    const pular = page.getByRole("link", { name: "Pular para o conteúdo" });
    await expect(pular).toBeFocused();
    await expect(pular).toBeVisible();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/#conteudo$/);
  });

  test("botão de narração aparece somente quando o navegador suporta voz", async ({
    page,
    isMobile,
  }) => {
    test.skip(isMobile, "No celular o botão fica dentro do menu");
    await page.goto("/");
    expect(await page.locator("html").getAttribute("lang")).toBe("pt-BR");

    const botao = page.getByRole("button", { name: "Ouvir página" });
    const suportaVoz = await page.evaluate(() => "speechSynthesis" in window);
    if (suportaVoz) {
      await expect(botao).toHaveAttribute("aria-pressed", "false");
    } else {
      await expect(botao).toHaveCount(0); // sem suporte: não exibe botão quebrado
    }
  });
});
