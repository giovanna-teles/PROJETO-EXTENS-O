import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import {
  ADMIN_LOGADO,
  CLIENTE_LOGADO,
  contarChamadas,
  corpoEnviado,
  renderizarApp,
  resposta,
  simularApi,
} from "./utilitarios";

const PERFIL = {
  id: 1,
  tipo_pessoa: "PF",
  nome: "Maria da Silva",
  email: "maria@exemplo.com.br",
  email_confirmado_em: null,
  telefone: "+5511987654321",
  cpf: "52998224725",
  data_nascimento: "1990-05-20",
  cnpj: null,
  razao_social: null,
  nome_fantasia: null,
  inscricao_estadual: null,
  criado_em: "2026-11-10T12:00:00Z",
};

describe("Tela de login", () => {
  it("valida campos antes de enviar", async () => {
    const api = simularApi({});
    renderizarApp("/entrar");
    await userEvent.click(await screen.findByRole("button", { name: "Entrar" }));
    expect(await screen.findByText("Informe um e-mail válido.")).toBeInTheDocument();
    expect(screen.getByLabelText(/E-mail/)).toHaveAttribute("aria-invalid", "true");
    expect(api).not.toHaveBeenCalledWith("/api/v1/auth/entrar", expect.anything());
  });

  it("mostra a mensagem de erro da API", async () => {
    simularApi({
      "POST /auth/entrar": () =>
        resposta(401, {
          erro: { codigo: "CREDENCIAIS_INVALIDAS", mensagem: "E-mail ou senha inválidos." },
        }),
    });
    renderizarApp("/entrar");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "maria@exemplo.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "Errada12345");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("E-mail ou senha inválidos.");
  });

  it("cliente entra e vai para Minha conta", async () => {
    simularApi({
      "POST /auth/entrar": { requer_2fa: false, usuario: CLIENTE_LOGADO },
      "GET /minha-conta": PERFIL,
    });
    renderizarApp("/entrar");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "maria@exemplo.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("heading", { name: "Minha conta" })).toBeInTheDocument();
  });

  it("administrador informa o código 2FA na segunda etapa", async () => {
    let chamadas = 0;
    const api = simularApi({
      "POST /auth/entrar": () => {
        chamadas += 1;
        return resposta(
          200,
          chamadas === 1
            ? { requer_2fa: true, usuario: null }
            : { requer_2fa: false, usuario: ADMIN_LOGADO },
        );
      },
    });
    renderizarApp("/entrar");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "admin@elicibelts.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    const codigo = await screen.findByLabelText(/Código de verificação/);
    await waitFor(() => expect(codigo).toHaveFocus());
    await userEvent.type(codigo, "123456");
    await userEvent.click(screen.getByRole("button", { name: "Verificar e entrar" }));

    expect(
      await screen.findByRole("heading", { name: "Painel administrativo" }),
    ).toBeInTheDocument();
    expect(corpoEnviado(api, "/auth/entrar")).toEqual({
      email: "admin@elicibelts.com.br",
      senha: "CorreiaForte2026",
      codigo_2fa: "123456",
    });
  });

  it("ambiente de teste: botão gera e preenche o código 2FA", async () => {
    let chamadas = 0;
    const api = simularApi({
      "POST /auth/entrar": () => {
        chamadas += 1;
        return resposta(
          200,
          chamadas === 1
            ? { requer_2fa: true, usuario: null }
            : { requer_2fa: false, usuario: ADMIN_LOGADO },
        );
      },
      "GET /auth/gerador-2fa-teste": { disponivel: true },
      "POST /auth/gerador-2fa-teste": { codigo: "654321", valido_por_segundos: 20 },
    });
    renderizarApp("/entrar");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "admin@elicibelts.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await userEvent.click(await screen.findByRole("button", { name: "Gerar código de teste" }));
    expect(await screen.findByLabelText(/Código de verificação/)).toHaveValue("654321");
    expect(screen.getByText(/vale por 20 s/)).toBeInTheDocument();
    expect(corpoEnviado(api, "/auth/gerador-2fa-teste")).toEqual({
      email: "admin@elicibelts.com.br",
      senha: "CorreiaForte2026",
    });
    await userEvent.click(screen.getByRole("button", { name: "Verificar e entrar" }));
    expect(
      await screen.findByRole("heading", { name: "Painel administrativo" }),
    ).toBeInTheDocument();
  });

  it("sem o gerador ligado, o botão de teste não aparece", async () => {
    simularApi({
      "POST /auth/entrar": { requer_2fa: true, usuario: null },
      "GET /auth/gerador-2fa-teste": { disponivel: false },
    });
    renderizarApp("/entrar");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "admin@elicibelts.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    await screen.findByLabelText(/Código de verificação/);
    expect(screen.queryByRole("button", { name: "Gerar código de teste" })).toBeNull();
  });

  it("volta para a página que o usuário tentava abrir (somente caminhos internos)", async () => {
    simularApi({
      "POST /auth/entrar": { requer_2fa: false, usuario: CLIENTE_LOGADO },
      "GET /minha-conta/enderecos": [],
    });
    renderizarApp("/entrar?voltar=%2Fminha-conta%2Fenderecos");
    await userEvent.type(await screen.findByLabelText(/E-mail/), "maria@exemplo.com.br");
    await userEvent.type(screen.getByLabelText(/Senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(
      await screen.findByRole("heading", { name: "Endereços de entrega" }),
    ).toBeInTheDocument();
  });
});

describe("Tela de cadastro", () => {
  it("valida CPF, telefone, senha e aceite dos termos no navegador", async () => {
    simularApi({});
    renderizarApp("/cadastro");
    await userEvent.type(await screen.findByLabelText(/^CPF/), "11111111111");
    await userEvent.type(screen.getByLabelText(/^Senha/), "curta");
    await userEvent.click(screen.getByRole("button", { name: "Criar conta" }));

    expect(await screen.findByText("CPF inválido.")).toBeInTheDocument();
    expect(screen.getByText(/pelo menos 10 caracteres/)).toBeInTheDocument();
    expect(screen.getByText(/aceitar os Termos de Uso/)).toBeInTheDocument();
    expect(screen.getByText(/Telefone inválido/)).toBeInTheDocument();
  });

  it("aplica máscara de CPF e telefone enquanto digita", async () => {
    simularApi({});
    renderizarApp("/cadastro");
    const cpf = await screen.findByLabelText(/^CPF/);
    await userEvent.type(cpf, "52998224725");
    expect(cpf).toHaveValue("529.982.247-25");
    const telefone = screen.getByLabelText(/Telefone/);
    await userEvent.type(telefone, "11987654321");
    expect(telefone).toHaveValue("(11) 98765-4321");
  });

  it("troca para pessoa jurídica e aceita CNPJ alfanumérico", async () => {
    simularApi({});
    renderizarApp("/cadastro");
    await userEvent.click(await screen.findByLabelText(/Pessoa jurídica/));
    const cnpj = screen.getByLabelText(/^CNPJ/);
    await userEvent.type(cnpj, "12abc34501de35");
    expect(cnpj).toHaveValue("12.ABC.345/01DE-35");
    expect(screen.getByLabelText(/Razão social/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/^CPF/)).not.toBeInTheDocument();
  });

  it("envia o cadastro PF e mostra erro de campo vindo da API", async () => {
    const api = simularApi({
      "POST /auth/cadastro": () =>
        resposta(409, {
          erro: {
            codigo: "EMAIL_JA_CADASTRADO",
            mensagem: "Este e-mail já está cadastrado.",
            detalhes: [{ campo: "email", mensagem: "Este e-mail já está cadastrado." }],
          },
        }),
    });
    renderizarApp("/cadastro");
    await userEvent.type(await screen.findByLabelText(/Nome completo/), "Maria da Silva");
    await userEvent.type(screen.getByLabelText(/^CPF/), "52998224725");
    await userEvent.type(screen.getByLabelText(/Data de nascimento/), "1990-05-20");
    await userEvent.type(screen.getByLabelText(/^E-mail/), "maria@exemplo.com.br");
    await userEvent.type(screen.getByLabelText(/Telefone/), "11987654321");
    await userEvent.type(screen.getByLabelText(/^Senha/), "CorreiaForte2026");
    await userEvent.type(screen.getByLabelText(/Confirme a senha/), "CorreiaForte2026");
    await userEvent.click(screen.getByLabelText(/Li e aceito/));
    await userEvent.click(screen.getByRole("button", { name: "Criar conta" }));

    await waitFor(() =>
      expect(screen.getAllByText("Este e-mail já está cadastrado.").length).toBeGreaterThan(0),
    );
    expect(corpoEnviado(api, "/auth/cadastro")).toMatchObject({
      tipo_pessoa: "PF",
      cpf: "529.982.247-25",
      data_nascimento: "1990-05-20",
      aceite_termos: true,
    });
  });
});

describe("Confirmação de e-mail", () => {
  it("confirma uma única vez com o token da URL", async () => {
    const api = simularApi({ "POST /auth/confirmar-email": { mensagem: "ok" } });
    renderizarApp("/confirmar-email?token=abc123token");
    expect(await screen.findByText(/E-mail confirmado com sucesso/)).toBeInTheDocument();
    expect(contarChamadas(api, "confirmar-email")).toBe(1);
  });

  it("explica quando o link é inválido", async () => {
    simularApi({
      "POST /auth/confirmar-email": () =>
        resposta(422, {
          erro: { codigo: "TOKEN_INVALIDO", mensagem: "Este link é inválido ou expirou." },
        }),
    });
    renderizarApp("/confirmar-email?token=velho");
    expect(await screen.findByRole("alert")).toHaveTextContent("inválido ou expirou");
  });
});
