import { expect, test as preparacao } from "@playwright/test";

import {
  EMAIL_ADMIN,
  gerarCodigoTotp,
  lerSegredoAdmin,
  SENHA_ADMIN,
  SESSAO_ADMIN,
} from "./ajudantes";

/**
 * Jornada E2E do login do administrador com 2FA (RF-ADM-01), pela interface.
 * A sessão resultante é reaproveitada pelos testes da área administrativa — o código TOTP não
 * pode ser reutilizado (proteção contra replay), então o login é feito uma única vez.
 */
preparacao(
  "administrador entra com senha + código do autenticador",
  async ({ page }) => {
    await page.goto("/entrar");
    await page.getByLabel("E-mail").fill(EMAIL_ADMIN);
    await page.getByLabel("Senha").fill(SENHA_ADMIN);
    await page.getByRole("button", { name: "Entrar" }).click();

    const campoCodigo = page.getByLabel("Código de verificação");
    await expect(campoCodigo).toBeFocused();
    await campoCodigo.fill(gerarCodigoTotp(await lerSegredoAdmin()));
    await page.getByRole("button", { name: "Verificar e entrar" }).click();

    await expect(
      page.getByRole("heading", { name: "Painel administrativo" }),
    ).toBeVisible();
    await page.context().storageState({ path: SESSAO_ADMIN });
  },
);
