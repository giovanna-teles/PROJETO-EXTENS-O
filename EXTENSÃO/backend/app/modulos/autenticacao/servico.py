"""Regras de cadastro, login, sessões e senhas.

Requisitos: RF-CLI-01..04, RF-ADM-01 · Regras: RN-CLI-01..06, RN-ADM-01 · Segurança: doc 05 §2.
"""

import hmac
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria import servico as auditoria
from app.modulos.autenticacao import totp
from app.modulos.autenticacao.esquemas import CadastroPF, CadastroPJ
from app.modulos.autenticacao.modelos import FinalidadeToken, Sessao, TokenUsoUnico
from app.modulos.autenticacao.senhas import (
    gerar_hash,
    precisa_rehash,
    validar_politica,
    verificar_senha,
    verificar_senha_ficticia,
)
from app.modulos.autenticacao.tokens import gerar_token, hash_token
from app.modulos.notificacoes import servico as notificacoes
from app.modulos.usuarios import repositorio
from app.modulos.usuarios.modelos import (
    Consentimento,
    DocumentoLegal,
    PerfilUsuario,
    Usuario,
)
from app.nucleo.banco import agora_utc
from app.nucleo.config import obter_configuracoes
from app.nucleo.criptografia import cifrar, decifrar
from app.nucleo.erros import (
    ConflitoErro,
    DadosInvalidosErro,
    NaoAutenticadoErro,
    NaoEncontradoErro,
    PermissaoNegadaErro,
    RegraNegocioErro,
)
from app.nucleo.requisicao import ContextoRequisicao

VALIDADE_TOKENS = {
    FinalidadeToken.CONFIRMAR_EMAIL: timedelta(hours=24),
    FinalidadeToken.REDEFINIR_SENHA: timedelta(hours=1),
}
# Bloqueio progressivo por tentativas erradas (doc 05 §2).
FALHAS_PARA_BLOQUEIO = 10
FALHAS_PARA_BLOQUEIO_LONGO = 15
BLOQUEIO_CURTO = timedelta(minutes=15)
BLOQUEIO_LONGO = timedelta(hours=1)

MENSAGEM_CREDENCIAIS = "E-mail ou senha inválidos."


@dataclass
class SessaoCriada:
    token: str
    csrf: str
    sessao: Sessao
    usuario: Usuario


@dataclass
class ResultadoLogin:
    requer_2fa: bool
    sessao: SessaoCriada | None = None


# --------------------------------------------------------------------------------- utilitários


def _exigir_politica_senha(senha: str, email: str, campo: str) -> None:
    problemas = validar_politica(senha, email=email)
    if problemas:
        raise DadosInvalidosErro(
            "A senha não atende aos requisitos de segurança.",
            detalhes=[{"campo": campo, "mensagem": p} for p in problemas],
        )


def _conflito(codigo: str, campo: str, mensagem: str) -> ConflitoErro:
    return ConflitoErro(mensagem, codigo=codigo, detalhes=[{"campo": campo, "mensagem": mensagem}])


def duracao_sessao(usuario: Usuario) -> timedelta:
    config = obter_configuracoes()
    minutos = config.sessao_admin_minutos if usuario.eh_admin else config.sessao_cliente_minutos
    return timedelta(minutes=minutos)


async def _emitir_token(db: AsyncSession, usuario: Usuario, finalidade: FinalidadeToken) -> str:
    token = gerar_token()
    db.add(
        TokenUsoUnico(
            usuario_id=usuario.id,
            finalidade=finalidade,
            token_hash=hash_token(token),
            expira_em=agora_utc() + VALIDADE_TOKENS[finalidade],
        )
    )
    return token


async def _consumir_token(db: AsyncSession, token: str, finalidade: FinalidadeToken) -> Usuario:
    """Valida e marca o token como usado (uso único). Lança erro se inválido/expirado."""
    agora = agora_utc()
    registro = await db.scalar(
        select(TokenUsoUnico).where(
            TokenUsoUnico.token_hash == hash_token(token),
            TokenUsoUnico.finalidade == finalidade,
        )
    )
    invalido = RegraNegocioErro(
        "Este link é inválido ou expirou. Solicite um novo.", codigo="TOKEN_INVALIDO"
    )
    if registro is None or registro.usado_em is not None or registro.expira_em <= agora:
        raise invalido
    usuario = await db.get(Usuario, registro.usuario_id)
    if usuario is None or usuario.anonimizado_em is not None:
        raise invalido
    registro.usado_em = agora
    return usuario


# ---------------------------------------------------------------------------------- cadastro


async def cadastrar_cliente(
    db: AsyncSession, dados: CadastroPF | CadastroPJ, ctx: ContextoRequisicao
) -> Usuario:
    """Cadastra cliente PF ou PJ (RF-CLI-01/02).

    Regras:
        RN-CLI-02: e-mail, CPF e CNPJ são únicos.
        RN-CLI-05: política de senha.
        RF-CLI-02: registra o aceite dos Termos e da Política de Privacidade (versão + data + IP).
        RF-CLI-03: envia o link de confirmação de e-mail.
    """
    email = str(dados.email).lower()
    if await repositorio.existe_email(db, email):
        raise _conflito("EMAIL_JA_CADASTRADO", "email", "Este e-mail já está cadastrado.")
    if isinstance(dados, CadastroPF) and await repositorio.existe_cpf(db, dados.cpf):
        raise _conflito("CPF_JA_CADASTRADO", "cpf", "Este CPF já está cadastrado.")
    if isinstance(dados, CadastroPJ) and await repositorio.existe_cnpj(db, dados.cnpj):
        raise _conflito("CNPJ_JA_CADASTRADO", "cnpj", "Este CNPJ já está cadastrado.")
    _exigir_politica_senha(dados.senha, email, "senha")

    usuario = Usuario(
        perfil=PerfilUsuario.CLIENTE,
        tipo_pessoa=dados.tipo_pessoa,
        nome=dados.nome,
        email=email,
        telefone=dados.telefone,
        senha_hash=await gerar_hash(dados.senha),
    )
    if isinstance(dados, CadastroPF):
        usuario.cpf = dados.cpf
        usuario.data_nascimento = dados.data_nascimento
    else:
        usuario.cnpj = dados.cnpj
        usuario.razao_social = dados.razao_social
        usuario.nome_fantasia = dados.nome_fantasia or None
        usuario.inscricao_estadual = dados.inscricao_estadual
    db.add(usuario)
    await db.flush()

    config = obter_configuracoes()
    agora = agora_utc()
    for documento, versao in (
        (DocumentoLegal.TERMOS, config.versao_termos),
        (DocumentoLegal.PRIVACIDADE, config.versao_privacidade),
    ):
        db.add(
            Consentimento(
                usuario_id=usuario.id,
                documento=documento,
                versao=versao,
                aceito_em=agora,
                ip=ctx.ip,
            )
        )
    token = await _emitir_token(db, usuario, FinalidadeToken.CONFIRMAR_EMAIL)
    await auditoria.registrar(
        db,
        acao="CLIENTE_CADASTRADO",
        usuario_id=usuario.id,
        entidade="usuarios",
        entidade_id=usuario.id,
        depois={
            "email": email,
            "tipo_pessoa": usuario.tipo_pessoa,
            "cpf": usuario.cpf,
            "cnpj": usuario.cnpj,
        },
        ip=ctx.ip,
    )
    try:
        await db.commit()
    except IntegrityError as erro:  # cadastro simultâneo com os mesmos dados
        await db.rollback()
        raise ConflitoErro(
            "Já existe um cadastro com estes dados.", codigo="CADASTRO_DUPLICADO"
        ) from erro

    await notificacoes.enviar_confirmacao_email(usuario.nome, usuario.email, token)
    return usuario


async def confirmar_email(db: AsyncSession, token: str, ctx: ContextoRequisicao) -> Usuario:
    """RF-CLI-03: confirma o e-mail pelo link (uso único, válido por 24 h)."""
    usuario = await _consumir_token(db, token, FinalidadeToken.CONFIRMAR_EMAIL)
    if usuario.email_confirmado_em is None:
        usuario.email_confirmado_em = agora_utc()
        await auditoria.registrar(
            db, acao="EMAIL_CONFIRMADO", usuario_id=usuario.id, entidade="usuarios",
            entidade_id=usuario.id, ip=ctx.ip,
        )  # fmt: skip
    await db.commit()
    return usuario


async def reenviar_confirmacao(db: AsyncSession, usuario: Usuario) -> None:
    if usuario.email_confirmado_em is not None:
        raise RegraNegocioErro("Seu e-mail já está confirmado.", codigo="EMAIL_JA_CONFIRMADO")
    token = await _emitir_token(db, usuario, FinalidadeToken.CONFIRMAR_EMAIL)
    await db.commit()
    await notificacoes.enviar_confirmacao_email(usuario.nome, usuario.email, token)


# ------------------------------------------------------------------------------------- login


async def autenticar(
    db: AsyncSession,
    email: str,
    senha: str,
    codigo_2fa: str | None,
    ctx: ContextoRequisicao,
) -> ResultadoLogin:
    """Login com e-mail e senha (+ 2FA para o administrador).

    Regras e proteções:
        - Mensagem genérica para e-mail inexistente ou senha errada (não revela cadastros).
        - Tempo de resposta equivalente mesmo quando o e-mail não existe.
        - Bloqueio progressivo: 10 falhas = 15 min; 15 falhas = 1 h.
        - RN-CLI-06: cliente bloqueado pelo admin não entra.
        - RF-ADM-01: administrador precisa do código do aplicativo autenticador.
    """
    email = email.lower()
    agora = agora_utc()
    usuario = await repositorio.buscar_por_email(db, email)

    if usuario is None or usuario.anonimizado_em is not None:
        await verificar_senha_ficticia(senha)
        await auditoria.registrar(
            db, acao="LOGIN_FALHA", depois={"email": email, "motivo": "usuario_inexistente"},
            ip=ctx.ip,
        )  # fmt: skip
        await db.commit()
        raise NaoAutenticadoErro(MENSAGEM_CREDENCIAIS, codigo="CREDENCIAIS_INVALIDAS")

    if usuario.bloqueado_ate is not None and usuario.bloqueado_ate > agora:
        minutos = math.ceil((usuario.bloqueado_ate - agora).total_seconds() / 60)
        raise NaoAutenticadoErro(
            "Acesso temporariamente bloqueado por excesso de tentativas. "
            f"Tente novamente em {minutos} minuto(s) ou redefina sua senha.",
            codigo="CONTA_BLOQUEADA_TEMPORARIAMENTE",
        )

    if not await verificar_senha(usuario.senha_hash, senha):
        await _registrar_falha(db, usuario, agora, ctx, motivo="senha_incorreta")
        raise NaoAutenticadoErro(MENSAGEM_CREDENCIAIS, codigo="CREDENCIAIS_INVALIDAS")

    if usuario.eh_bloqueado:
        raise PermissaoNegadaErro(
            "Sua conta está bloqueada. Entre em contato com o atendimento.",
            codigo="CONTA_BLOQUEADA",
        )

    if usuario.eh_admin and obter_configuracoes().exigir_2fa_admin:
        if not codigo_2fa:
            return ResultadoLogin(requer_2fa=True)
        if not _validar_segundo_fator(usuario, codigo_2fa):
            await _registrar_falha(db, usuario, agora, ctx, motivo="codigo_2fa_invalido")
            raise NaoAutenticadoErro(
                "Código de verificação inválido.", codigo="CODIGO_2FA_INVALIDO"
            )

    usuario.tentativas_login_falhas = 0
    usuario.bloqueado_ate = None
    usuario.ultimo_login_em = agora
    if precisa_rehash(usuario.senha_hash):
        usuario.senha_hash = await gerar_hash(senha)
    sessao = await criar_sessao(db, usuario, ctx)
    await auditoria.registrar(
        db, acao="LOGIN_SUCESSO", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return ResultadoLogin(requer_2fa=False, sessao=sessao)


async def _registrar_falha(
    db: AsyncSession, usuario: Usuario, agora: datetime, ctx: ContextoRequisicao, motivo: str
) -> None:
    usuario.tentativas_login_falhas += 1
    falhas = usuario.tentativas_login_falhas
    await auditoria.registrar(
        db, acao="LOGIN_FALHA", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, depois={"motivo": motivo, "tentativas": falhas}, ip=ctx.ip,
    )  # fmt: skip
    if falhas >= FALHAS_PARA_BLOQUEIO:
        bloqueio = BLOQUEIO_LONGO if falhas >= FALHAS_PARA_BLOQUEIO_LONGO else BLOQUEIO_CURTO
        usuario.bloqueado_ate = agora + bloqueio
        await auditoria.registrar(
            db, acao="CONTA_BLOQUEADA_POR_TENTATIVAS", usuario_id=usuario.id,
            entidade="usuarios", entidade_id=usuario.id,
            depois={"bloqueado_ate": usuario.bloqueado_ate.isoformat()}, ip=ctx.ip,
        )  # fmt: skip
    await db.commit()


ENDERECOS_LOCAIS = frozenset({"127.0.0.1", "::1", "localhost"})


def gerador_2fa_teste_disponivel(ctx: ContextoRequisicao) -> bool:
    """Gerador de código 2FA do ambiente de teste: ligado no .env e pedido feito do localhost."""
    configuracoes = obter_configuracoes()
    return (
        configuracoes.gerador_2fa_teste
        and not configuracoes.eh_producao
        and ctx.ip in ENDERECOS_LOCAIS
    )


async def gerar_codigo_2fa_teste(
    db: AsyncSession, email: str, senha: str, ctx: ContextoRequisicao
) -> tuple[str, int]:
    """Devolve o código 2FA do administrador — SOMENTE no ambiente de teste local.

    Continua exigindo e-mail e senha corretos (com bloqueio por tentativas) e registra na
    auditoria. Fora do ambiente de teste a rota responde 404, como se não existisse.
    """
    if not gerador_2fa_teste_disponivel(ctx):
        raise NaoEncontradoErro("Recurso não encontrado.")
    agora = agora_utc()
    usuario = await repositorio.buscar_por_email(db, email.lower())
    if usuario is None or not usuario.eh_admin or not usuario.totp_segredo_cifrado:
        await verificar_senha_ficticia(senha)
        raise NaoAutenticadoErro(MENSAGEM_CREDENCIAIS, codigo="CREDENCIAIS_INVALIDAS")
    if usuario.bloqueado_ate is not None and usuario.bloqueado_ate > agora:
        raise NaoAutenticadoErro(
            "Acesso temporariamente bloqueado por excesso de tentativas.",
            codigo="CONTA_BLOQUEADA_TEMPORARIAMENTE",
        )
    if not await verificar_senha(usuario.senha_hash, senha):
        await _registrar_falha(db, usuario, agora, ctx, motivo="senha_incorreta")
        raise NaoAutenticadoErro(MENSAGEM_CREDENCIAIS, codigo="CREDENCIAIS_INVALIDAS")
    codigo, restante = totp.codigo_atual_para_teste(
        decifrar(usuario.totp_segredo_cifrado), usuario.totp_ultimo_contador
    )
    await auditoria.registrar(
        db, acao="CODIGO_2FA_TESTE_GERADO", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return codigo, restante


def _validar_segundo_fator(usuario: Usuario, codigo: str) -> bool:
    """Aceita código TOTP (6 dígitos) ou um código de recuperação (uso único)."""
    if not usuario.totp_segredo_cifrado:
        return False
    contador = totp.verificar_codigo(
        decifrar(usuario.totp_segredo_cifrado), codigo, usuario.totp_ultimo_contador
    )
    if contador is not None:
        usuario.totp_ultimo_contador = contador
        return True

    hash_informado = totp.hash_codigo_recuperacao(codigo)
    restantes = list(usuario.codigos_recuperacao or [])
    for hash_guardado in restantes:
        if hmac.compare_digest(hash_guardado, hash_informado):
            restantes.remove(hash_guardado)
            usuario.codigos_recuperacao = restantes  # nova lista: o ORM detecta a alteração
            return True
    return False


# ------------------------------------------------------------------------------------ sessões


async def criar_sessao(db: AsyncSession, usuario: Usuario, ctx: ContextoRequisicao) -> SessaoCriada:
    agora = agora_utc()
    token = gerar_token()
    sessao = Sessao(
        usuario_id=usuario.id,
        token_hash=hash_token(token),
        expira_em=agora + duracao_sessao(usuario),
        ultimo_acesso_em=agora,
        ip=ctx.ip,
        user_agent=ctx.user_agent,
    )
    db.add(sessao)
    await db.flush()
    return SessaoCriada(token=token, csrf=gerar_token(), sessao=sessao, usuario=usuario)


async def obter_sessao_ativa(db: AsyncSession, token: str) -> tuple[Usuario, Sessao] | None:
    """Valida o token do cookie. Renova a expiração (inatividade) quando passou da metade."""
    agora = agora_utc()
    linha = (
        await db.execute(
            select(Sessao, Usuario)
            .join(Usuario, Sessao.usuario_id == Usuario.id)
            .where(
                Sessao.token_hash == hash_token(token),
                Sessao.revogada_em.is_(None),
                Sessao.expira_em > agora,
            )
        )
    ).first()
    if linha is None:
        return None
    sessao, usuario = linha
    if usuario.eh_bloqueado or usuario.anonimizado_em is not None:
        return None

    duracao = duracao_sessao(usuario)
    # Renovar só depois de metade do tempo evita uma escrita no banco a cada requisição.
    if sessao.expira_em - agora < duracao / 2:
        sessao.expira_em = agora + duracao
        sessao.ultimo_acesso_em = agora
        await db.commit()
    return usuario, sessao


async def encerrar_sessao(
    db: AsyncSession, usuario: Usuario, sessao: Sessao, ctx: ContextoRequisicao
) -> None:
    sessao.revogada_em = agora_utc()
    await auditoria.registrar(
        db, acao="LOGOUT", usuario_id=usuario.id, entidade="usuarios", entidade_id=usuario.id,
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


async def revogar_sessoes(db: AsyncSession, usuario_id: int, exceto_id: int | None = None) -> None:
    """Encerra todas as sessões do usuário (ex.: troca de senha, bloqueio, exclusão)."""
    consulta = (
        update(Sessao)
        .where(Sessao.usuario_id == usuario_id, Sessao.revogada_em.is_(None))
        .values(revogada_em=agora_utc())
    )
    if exceto_id is not None:
        consulta = consulta.where(Sessao.id != exceto_id)
    await db.execute(consulta)


# ------------------------------------------------------------------------------------- senhas


async def solicitar_redefinicao(db: AsyncSession, email: str, ctx: ContextoRequisicao) -> None:
    """RF-CLI-04: envia link de redefinição. A resposta é sempre a mesma (não revela cadastros)."""
    usuario = await repositorio.buscar_por_email(db, email)
    if usuario is None or usuario.anonimizado_em is not None or usuario.eh_bloqueado:
        return
    token = await _emitir_token(db, usuario, FinalidadeToken.REDEFINIR_SENHA)
    await auditoria.registrar(
        db, acao="SENHA_REDEFINICAO_SOLICITADA", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    await notificacoes.enviar_redefinicao_senha(usuario.nome, usuario.email, token)


async def redefinir_senha(
    db: AsyncSession, token: str, nova_senha: str, ctx: ContextoRequisicao
) -> None:
    """Define nova senha pelo link e encerra todas as sessões abertas (doc 05 §2)."""
    usuario = await _consumir_token(db, token, FinalidadeToken.REDEFINIR_SENHA)
    _exigir_politica_senha(nova_senha, usuario.email, "nova_senha")
    usuario.senha_hash = await gerar_hash(nova_senha)
    usuario.tentativas_login_falhas = 0
    usuario.bloqueado_ate = None
    # Quem recebeu o link tem acesso ao e-mail: consideramos o e-mail confirmado.
    usuario.email_confirmado_em = usuario.email_confirmado_em or agora_utc()
    await revogar_sessoes(db, usuario.id)
    await auditoria.registrar(
        db, acao="SENHA_REDEFINIDA", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


async def trocar_senha(
    db: AsyncSession,
    usuario: Usuario,
    sessao: Sessao,
    senha_atual: str,
    nova_senha: str,
    ctx: ContextoRequisicao,
) -> None:
    """Troca de senha pelo próprio usuário. Mantém só a sessão atual (as demais são encerradas)."""
    if not await verificar_senha(usuario.senha_hash, senha_atual):
        raise DadosInvalidosErro(
            "Senha atual incorreta.",
            detalhes=[{"campo": "senha_atual", "mensagem": "Senha atual incorreta."}],
        )
    if senha_atual == nova_senha:
        raise DadosInvalidosErro(
            "A nova senha deve ser diferente da atual.",
            detalhes=[{"campo": "nova_senha", "mensagem": "Deve ser diferente da senha atual."}],
        )
    _exigir_politica_senha(nova_senha, usuario.email, "nova_senha")
    usuario.senha_hash = await gerar_hash(nova_senha)
    await revogar_sessoes(db, usuario.id, exceto_id=sessao.id)
    await auditoria.registrar(
        db, acao="SENHA_ALTERADA", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


# ------------------------------------------------------------------------------ administrador


@dataclass
class AdministradorCriado:
    usuario: Usuario
    segredo_totp: str
    codigos_recuperacao: list[str]


async def criar_administrador(
    db: AsyncSession, *, nome: str, email: str, senha: str
) -> AdministradorCriado:
    """Cria o ÚNICO administrador (RN-ADM-01). Usado pelo script `criar_admin`."""
    email = email.lower()
    if await repositorio.existe_administrador(db):
        raise ConflitoErro(
            "Já existe um administrador. O sistema permite apenas um (RN-ADM-01).",
            codigo="ADMIN_JA_EXISTE",
        )
    if await repositorio.existe_email(db, email):
        raise _conflito("EMAIL_JA_CADASTRADO", "email", "Este e-mail já está cadastrado.")
    _exigir_politica_senha(senha, email, "senha")

    segredo = totp.gerar_segredo()
    codigos = totp.gerar_codigos_recuperacao()
    usuario = Usuario(
        perfil=PerfilUsuario.ADMIN,
        tipo_pessoa=None,
        nome=nome,
        email=email,
        telefone="",
        senha_hash=await gerar_hash(senha),
        email_confirmado_em=agora_utc(),
        totp_segredo_cifrado=cifrar(segredo),
        codigos_recuperacao=[totp.hash_codigo_recuperacao(c) for c in codigos],
    )
    db.add(usuario)
    await db.flush()
    await auditoria.registrar(
        db, acao="ADMIN_CRIADO", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, depois={"email": email},
    )  # fmt: skip
    await db.commit()
    return AdministradorCriado(usuario=usuario, segredo_totp=segredo, codigos_recuperacao=codigos)
