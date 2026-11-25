import AxeBuilder from "@axe-core/playwright";
import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";
import { createHmac, randomInt, randomUUID } from "node:crypto";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

export const PASTA_DADOS = path.join(import.meta.dirname, "..", ".dados");
export const SESSAO_ADMIN = path.join(PASTA_DADOS, "sessao-admin.json");
export const SENHA_ADMIN = "GestaoCorreias2026"; // igual a ELICIBELTS_ADMIN_SENHA da config
export const EMAIL_ADMIN = "admin@elicibelts.com.br";
export const SENHA_CLIENTE = "CorreiaForte2026";

// --------------------------------------------------------------------------- dados únicos

export function emailUnico(prefixo = "cliente"): string {
  return `${prefixo}-${randomUUID().slice(0, 8)}@exemplo.com.br`;
}

export function gerarCpf(): string {
  const base = Array.from({ length: 9 }, () => randomInt(10));
  for (const posicao of [9, 10]) {
    const soma = base.reduce((acc, d, i) => acc + d * (posicao + 1 - i), 0);
    base.push(((soma * 10) % 11) % 10);
  }
  return base.join("");
}

/** CNPJ alfanumérico válido (formato da Receita vigente desde 07/2026). */
export function gerarCnpjAlfanumerico(): string {
  const caracteres = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  const base = Array.from(
    { length: 12 },
    () => caracteres[randomInt(caracteres.length)],
  );
  const valores = base.map((c) => c!.charCodeAt(0) - 48);
  const pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  for (const tamanho of [12, 13]) {
    const p = tamanho === 12 ? pesos : [6, ...pesos];
    const resto = valores.reduce((s, v, i) => s + v * p[i]!, 0) % 11;
    valores.push(resto < 2 ? 0 : 11 - resto);
  }
  return base.join("") + valores.slice(12).join("");
}

// ------------------------------------------------------------------------------- 2FA (TOTP)

function base32ParaBytes(texto: string): Buffer {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...texto.replace(/=+$/, "").toUpperCase()]
    .map((c) => alfabeto.indexOf(c).toString(2).padStart(5, "0"))
    .join("");
  const bytes: number[] = [];
  for (let i = 0; i + 8 <= bits.length; i += 8)
    bytes.push(parseInt(bits.slice(i, i + 8), 2));
  return Buffer.from(bytes);
}

/** Mesmo cálculo do aplicativo autenticador (RFC 6238, SHA-1, 6 dígitos, 30 s). */
export function gerarCodigoTotp(
  segredo: string,
  instante = Date.now(),
): string {
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(Math.floor(instante / 30_000)));
  const hmac = createHmac("sha1", base32ParaBytes(segredo))
    .update(contador)
    .digest();
  const deslocamento = hmac[hmac.length - 1]! & 0xf;
  const codigo = (hmac.readUInt32BE(deslocamento) & 0x7fffffff) % 1_000_000;
  return String(codigo).padStart(6, "0");
}

export async function lerSegredoAdmin(): Promise<string> {
  const conteudo = JSON.parse(
    await readFile(path.join(PASTA_DADOS, "admin.json"), "utf-8"),
  );
  return conteudo.segredo_totp as string;
}

// --------------------------------------------------------------------------------- e-mails

/** Espera o e-mail chegar (o provedor de teste grava cada mensagem em .dados/emails). */
export async function lerUltimoEmail(destinatario: string, assunto: RegExp) {
  const pasta = path.join(PASTA_DADOS, "emails");
  let encontrado: { texto: string; assunto: string } | undefined;
  await expect
    .poll(
      async () => {
        const arquivos = (await readdir(pasta).catch(() => [])).filter((a) =>
          a.endsWith(".json"),
        );
        const emails = await Promise.all(
          arquivos
            .sort()
            .map(async (a) =>
              JSON.parse(await readFile(path.join(pasta, a), "utf-8")),
            ),
        );
        encontrado = emails
          .filter(
            (e) => e.destinatario === destinatario && assunto.test(e.assunto),
          )
          .pop();
        return Boolean(encontrado);
      },
      { message: `e-mail "${assunto}" para ${destinatario}`, timeout: 10_000 },
    )
    .toBe(true);
  return encontrado!;
}

export function extrairLink(texto: string): string {
  const link = texto.match(/https?:\/\/\S+/)?.[0];
  if (!link) throw new Error("Link não encontrado no e-mail");
  return new URL(link).pathname + new URL(link).search;
}

// ------------------------------------------------------------------------------- atalhos

export interface ClienteCriado {
  email: string;
  nome: string;
  cpf: string;
}

/** Cadastra um cliente PF direto pela API (para testes que não focam no cadastro). */
export async function criarClienteViaApi(
  request: APIRequestContext,
): Promise<ClienteCriado> {
  const cliente = {
    email: emailUnico(),
    nome: `Cliente ${randomUUID().slice(0, 6)}`,
    cpf: gerarCpf(),
  };
  const resposta = await request.post("/api/v1/auth/cadastro", {
    data: {
      tipo_pessoa: "PF",
      nome: cliente.nome,
      email: cliente.email,
      senha: SENHA_CLIENTE,
      telefone: "11987654321",
      cpf: cliente.cpf,
      data_nascimento: "1990-05-20",
      aceite_termos: true,
    },
  });
  expect(resposta.status(), await resposta.text()).toBe(201);
  return cliente;
}

export async function entrarComoCliente(
  page: Page,
  email: string,
  senha = SENHA_CLIENTE,
) {
  await page.goto("/entrar");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha").fill(senha);
  await page.getByRole("button", { name: "Entrar" }).click();
}

/**
 * Verificação WCAG 2.1 AA com axe.
 * `pularNoFirefox`: nas páginas longas, o Firefox de teste DESTA máquina trava com o erro
 * gráfico "RenderCompositorSWGL failed mapping default framebuffer" (limitação do ambiente,
 * não do site). Nesses casos o axe roda nos demais navegadores e o motivo fica no relatório.
 */
export async function semViolacoesWcag(
  page: Page,
  { pularNoFirefox = false } = {},
) {
  if (pularNoFirefox && test.info().project.name === "firefox") {
    test.info().annotations.push({
      type: "limitação do ambiente",
      description:
        "axe pulado no Firefox: falha gráfica RenderCompositorSWGL nesta máquina",
    });
    return;
  }
  await page.waitForLoadState("networkidle");
  const resultado = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(
    resultado.violations,
    JSON.stringify(resultado.violations, null, 2),
  ).toEqual([]);
}

/** No celular os links do cabeçalho ficam dentro do menu recolhível. */
export async function abrirMenuSeCelular(page: Page, isMobile: boolean) {
  if (isMobile) await page.getByRole("button", { name: "Abrir menu" }).click();
}

// -------------------------------------------------------------------------- pedidos

/** Cliente com e-mail confirmado, endereço e 1 item no carrinho, já logado em `page`. */
export async function clientePronto(page: Page, request: APIRequestContext) {
  const cliente = await criarClienteViaApi(request);
  const email = await lerUltimoEmail(cliente.email, /Confirme seu e-mail/);
  await page.goto(extrairLink(email.texto));
  await expect(page.getByText("E-mail confirmado com sucesso!")).toBeVisible();
  await entrarComoCliente(page, cliente.email);
  await expect(
    page.getByRole("heading", { name: "Minha conta" }),
  ).toBeVisible();

  // Endereço e item via API (mesma sessão do navegador): o foco aqui é o pedido.
  const api = page.request;
  const csrf =
    (await page.context().cookies()).find((c) => c.name === "elicibelts_csrf")
      ?.value ?? "";
  const cabecalhos = { "X-CSRF-Token": csrf };
  const endereco = await api.post("/api/v1/minha-conta/enderecos", {
    headers: cabecalhos,
    data: {
      destinatario: "Cliente E2E", cep: "01310100", logradouro: "Avenida Paulista",
      numero: "1000", bairro: "Bela Vista", cidade: "São Paulo", uf: "SP",
    }, // prettier-ignore
  });
  expect(endereco.ok()).toBeTruthy();
  // Sorteia entre os produtos com folga de estoque: os 4 navegadores compram em paralelo.
  const busca = await api.get(
    "/api/v1/catalogo/produtos?disponivel=1&ordenar=nome&tamanho=50",
  );
  const candidatos = (
    (await busca.json()).itens as { id: number; estoque_disponivel: number }[]
  ).filter((p) => p.estoque_disponivel >= 5);
  expect(candidatos.length).toBeGreaterThan(0);
  const produto = candidatos[Math.floor(Math.random() * candidatos.length)]!;
  const item = await api.put(`/api/v1/carrinho/itens/${produto.id}`, {
    headers: cabecalhos,
    data: { quantidade: 1 },
  });
  expect(item.ok()).toBeTruthy();
  return cliente;
}

export async function finalizarCom(page: Page, forma: RegExp): Promise<string> {
  await page.goto("/checkout");
  await page.getByRole("radio", { name: /Econômico/ }).check();
  await page.getByRole("radio", { name: forma }).check();
  await expect(page.getByText(/ficam reservados para você/)).toBeVisible();
  await page.getByRole("button", { name: "Finalizar pedido" }).click();
  await expect(page.getByText("Pedido realizado!")).toBeVisible();
  return page.url().split("/").pop() ?? "";
}
