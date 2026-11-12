"""Rotas de autenticação: /api/v1/auth/..."""

from fastapi import APIRouter, Response, status

from app.modulos.autenticacao import servico
from app.modulos.autenticacao.dependencias import (
    AutenticacaoOpcional,
    UsuarioLogado,
    definir_cookies,
    limpar_cookies,
)
from app.modulos.autenticacao.esquemas import (
    Cadastro,
    CodigoTeste,
    ConfirmarEmail,
    GeradorTesteDisponivel,
    Login,
    Mensagem,
    PedidoCodigoTeste,
    RedefinirSenha,
    RespostaLogin,
    RespostaSessao,
    SolicitarRedefinicao,
    TrocarSenha,
    UsuarioSessao,
)
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/auth", tags=["Autenticação"])

MENSAGEM_REDEFINICAO = (
    "Se o e-mail estiver cadastrado, você receberá um link para criar uma nova senha."
)


@roteador.post(
    "/cadastro",
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um cliente (PF ou PJ) e já inicia a sessão",
)
async def cadastrar(
    dados: Cadastro, db: BancoDados, ctx: Contexto, resposta: Response
) -> RespostaLogin:
    limitador.registrar(f"cadastro:{ctx.ip}", obter_configuracoes().limite_cadastros_por_minuto)
    usuario = await servico.cadastrar_cliente(db, dados, ctx)
    criada = await servico.criar_sessao(db, usuario, ctx)
    await db.commit()
    definir_cookies(resposta, criada)
    return RespostaLogin(usuario=UsuarioSessao.de_usuario(usuario))


@roteador.post("/entrar", summary="Login (o administrador também informa o código 2FA)")
async def entrar(dados: Login, db: BancoDados, ctx: Contexto, resposta: Response) -> RespostaLogin:
    email = str(dados.email).lower()
    limitador.registrar(
        f"login:{ctx.ip}:{email}", obter_configuracoes().limite_tentativas_por_minuto
    )
    resultado = await servico.autenticar(db, email, dados.senha, dados.codigo_2fa, ctx)
    if resultado.sessao is None:
        return RespostaLogin(requer_2fa=True)
    definir_cookies(resposta, resultado.sessao)
    return RespostaLogin(usuario=UsuarioSessao.de_usuario(resultado.sessao.usuario))


@roteador.get(
    "/gerador-2fa-teste",
    summary="(Ambiente de teste) Informa se o gerador de código 2FA está ligado",
)
async def gerador_2fa_teste_disponivel(ctx: Contexto) -> GeradorTesteDisponivel:
    return GeradorTesteDisponivel(disponivel=servico.gerador_2fa_teste_disponivel(ctx))


@roteador.post(
    "/gerador-2fa-teste",
    summary="(Ambiente de teste) Gera o código 2FA do administrador — nunca em produção",
)
async def gerar_codigo_2fa_teste(
    dados: PedidoCodigoTeste, db: BancoDados, ctx: Contexto
) -> CodigoTeste:
    email = str(dados.email).lower()
    limitador.registrar(
        f"login:{ctx.ip}:{email}", obter_configuracoes().limite_tentativas_por_minuto
    )
    codigo, restante = await servico.gerar_codigo_2fa_teste(db, email, dados.senha, ctx)
    return CodigoTeste(codigo=codigo, valido_por_segundos=restante)


@roteador.post("/sair", summary="Encerra a sessão atual")
async def sair(
    autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto, resposta: Response
) -> Mensagem:
    await servico.encerrar_sessao(db, autenticado.usuario, autenticado.sessao, ctx)
    limpar_cookies(resposta)
    return Mensagem(mensagem="Você saiu da sua conta.")


@roteador.get("/sessao", summary="Usuário da sessão atual (ou null, se não estiver logado)")
async def obter_sessao(autenticado: AutenticacaoOpcional) -> RespostaSessao:
    if autenticado is None:
        return RespostaSessao(usuario=None)
    return RespostaSessao(usuario=UsuarioSessao.de_usuario(autenticado.usuario))


@roteador.post("/confirmar-email", summary="Confirma o e-mail pelo token recebido")
async def confirmar_email(dados: ConfirmarEmail, db: BancoDados, ctx: Contexto) -> Mensagem:
    await servico.confirmar_email(db, dados.token, ctx)
    return Mensagem(mensagem="E-mail confirmado com sucesso!")


@roteador.post("/reenviar-confirmacao", summary="Reenvia o e-mail de confirmação")
async def reenviar_confirmacao(autenticado: UsuarioLogado, db: BancoDados) -> Mensagem:
    limitador.registrar(f"reenvio:{autenticado.usuario.id}", 3)
    await servico.reenviar_confirmacao(db, autenticado.usuario)
    return Mensagem(mensagem="Enviamos um novo link de confirmação para o seu e-mail.")


@roteador.post(
    "/esqueci-senha",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Envia link de redefinição de senha",
)
async def esqueci_senha(dados: SolicitarRedefinicao, db: BancoDados, ctx: Contexto) -> Mensagem:
    email = str(dados.email).lower()
    limitador.registrar(
        f"esqueci:{ctx.ip}:{email}", obter_configuracoes().limite_tentativas_por_minuto
    )
    await servico.solicitar_redefinicao(db, email, ctx)
    return Mensagem(mensagem=MENSAGEM_REDEFINICAO)


@roteador.post("/redefinir-senha", summary="Cria nova senha a partir do link recebido")
async def redefinir_senha(dados: RedefinirSenha, db: BancoDados, ctx: Contexto) -> Mensagem:
    await servico.redefinir_senha(db, dados.token, dados.nova_senha, ctx)
    return Mensagem(mensagem="Senha alterada! Faça login com a nova senha.")


@roteador.post("/trocar-senha", summary="Troca a senha (usuário logado)")
async def trocar_senha(
    dados: TrocarSenha, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> Mensagem:
    await servico.trocar_senha(
        db, autenticado.usuario, autenticado.sessao, dados.senha_atual, dados.nova_senha, ctx
    )
    return Mensagem(mensagem="Senha alterada com sucesso.")
