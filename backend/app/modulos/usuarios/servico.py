"""Regras de "Minha conta" (RF-CLI-05, RF-CLI-15) e gestão de clientes pelo admin (RF-ADM-18)."""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria import servico as auditoria
from app.modulos.autenticacao.senhas import gerar_hash, verificar_senha
from app.modulos.autenticacao.servico import revogar_sessoes
from app.modulos.autenticacao.tokens import gerar_token
from app.modulos.usuarios import lgpd, repositorio
from app.modulos.usuarios.esquemas import AtualizarPerfil, EnderecoEntrada
from app.modulos.usuarios.modelos import Consentimento, Endereco, TipoPessoa, Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.erros import (
    DadosInvalidosErro,
    NaoEncontradoErro,
    PermissaoNegadaErro,
    RegraNegocioErro,
)
from app.nucleo.requisicao import ContextoRequisicao

MAXIMO_ENDERECOS = 10  # limite técnico para evitar abuso; não é regra comercial
CAMPOS_SOMENTE_PF = frozenset({"data_nascimento"})
CAMPOS_SOMENTE_PJ = frozenset({"razao_social", "nome_fantasia", "inscricao_estadual"})


def _instantaneo(usuario: Usuario, campos: set[str]) -> dict[str, Any]:
    return {campo: _serializar(getattr(usuario, campo)) for campo in campos}


def _serializar(valor: Any) -> Any:
    return valor.isoformat() if hasattr(valor, "isoformat") else valor


# --------------------------------------------------------------------------------------- perfil


async def atualizar_perfil(
    db: AsyncSession, usuario: Usuario, dados: AtualizarPerfil, ctx: ContextoRequisicao
) -> Usuario:
    alteracoes = dados.model_dump(exclude_unset=True)
    proibidos = CAMPOS_SOMENTE_PJ if usuario.tipo_pessoa == TipoPessoa.PF else CAMPOS_SOMENTE_PF
    if invalidos := proibidos & alteracoes.keys():
        raise DadosInvalidosErro(
            "Campos não se aplicam ao seu tipo de cadastro.",
            detalhes=[{"campo": c, "mensagem": "Não se aplica."} for c in sorted(invalidos)],
        )
    obrigatorios = {"nome", "telefone", "razao_social", "data_nascimento", "inscricao_estadual"}
    if vazios := {c for c, v in alteracoes.items() if v is None and c in obrigatorios}:
        raise DadosInvalidosErro(
            "Campos obrigatórios não podem ficar vazios.",
            detalhes=[{"campo": c, "mensagem": "Campo obrigatório."} for c in sorted(vazios)],
        )
    if not alteracoes:
        return usuario

    antes = _instantaneo(usuario, set(alteracoes))
    for campo, valor in alteracoes.items():
        # nome_fantasia é opcional: texto vazio vira "sem nome fantasia".
        setattr(usuario, campo, (valor or None) if campo == "nome_fantasia" else valor)
    await auditoria.registrar(
        db, acao="PERFIL_ATUALIZADO", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, antes=antes, depois=_instantaneo(usuario, set(alteracoes)),
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return usuario


# ------------------------------------------------------------------------------------ endereços


async def _obter_endereco(db: AsyncSession, usuario: Usuario, endereco_id: int) -> Endereco:
    endereco = await repositorio.buscar_endereco_do_usuario(db, usuario.id, endereco_id)
    if endereco is None:
        raise NaoEncontradoErro("Endereço não encontrado.")
    return endereco


async def criar_endereco(
    db: AsyncSession, usuario: Usuario, dados: EnderecoEntrada, ctx: ContextoRequisicao
) -> Endereco:
    quantidade = await repositorio.contar_enderecos(db, usuario.id)
    if quantidade >= MAXIMO_ENDERECOS:
        raise RegraNegocioErro(
            f"Limite de {MAXIMO_ENDERECOS} endereços atingido. Remova um para cadastrar outro.",
            codigo="LIMITE_ENDERECOS",
        )
    # O primeiro endereço cadastrado vira o principal automaticamente.
    endereco = Endereco(usuario_id=usuario.id, eh_principal=quantidade == 0, **dados.model_dump())
    db.add(endereco)
    await db.flush()
    await auditoria.registrar(
        db, acao="ENDERECO_CRIADO", usuario_id=usuario.id, entidade="enderecos",
        entidade_id=endereco.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return endereco


async def atualizar_endereco(
    db: AsyncSession,
    usuario: Usuario,
    endereco_id: int,
    dados: EnderecoEntrada,
    ctx: ContextoRequisicao,
) -> Endereco:
    endereco = await _obter_endereco(db, usuario, endereco_id)
    for campo, valor in dados.model_dump().items():
        setattr(endereco, campo, valor)
    await auditoria.registrar(
        db, acao="ENDERECO_ATUALIZADO", usuario_id=usuario.id, entidade="enderecos",
        entidade_id=endereco.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return endereco


async def remover_endereco(
    db: AsyncSession, usuario: Usuario, endereco_id: int, ctx: ContextoRequisicao
) -> None:
    endereco = await _obter_endereco(db, usuario, endereco_id)
    era_principal = endereco.eh_principal
    await db.delete(endereco)
    await db.flush()
    if era_principal:
        # Promove o endereço mais antigo restante, para sempre haver um principal.
        proximo = await db.scalar(
            select(Endereco).where(Endereco.usuario_id == usuario.id).order_by(Endereco.id)
        )
        if proximo is not None:
            proximo.eh_principal = True
    await auditoria.registrar(
        db, acao="ENDERECO_REMOVIDO", usuario_id=usuario.id, entidade="enderecos",
        entidade_id=endereco_id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


async def definir_endereco_principal(
    db: AsyncSession, usuario: Usuario, endereco_id: int
) -> Endereco:
    endereco = await _obter_endereco(db, usuario, endereco_id)
    for outro in await repositorio.listar_enderecos(db, usuario.id):
        outro.eh_principal = outro.id == endereco.id
    await db.commit()
    return endereco


# -------------------------------------------------------------------------------------- LGPD


async def exportar_dados(
    db: AsyncSession, usuario: Usuario, ctx: ContextoRequisicao
) -> dict[str, Any]:
    """LGPD art. 18, II e V: acesso e portabilidade dos dados pessoais do titular."""
    enderecos = await repositorio.listar_enderecos(db, usuario.id)
    consentimentos = await db.scalars(
        select(Consentimento).where(Consentimento.usuario_id == usuario.id)
    )
    campos_perfil = [
        "tipo_pessoa", "nome", "email", "telefone", "cpf", "data_nascimento", "cnpj",
        "razao_social", "nome_fantasia", "inscricao_estadual", "email_confirmado_em",
        "criado_em", "ultimo_login_em",
    ]  # fmt: skip
    campos_endereco = [
        "apelido", "destinatario", "cep", "logradouro", "numero", "complemento", "bairro",
        "cidade", "uf", "eh_principal",
    ]  # fmt: skip
    await auditoria.registrar(
        db, acao="DADOS_EXPORTADOS", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return {
        "gerado_em": agora_utc().isoformat(),
        "controlador": "Elicibelts",
        "perfil": {c: _serializar(getattr(usuario, c)) for c in campos_perfil},
        "enderecos": [{c: getattr(e, c) for c in campos_endereco} for e in enderecos],
        "consentimentos": [
            {"documento": c.documento, "versao": c.versao, "aceito_em": c.aceito_em.isoformat()}
            for c in consentimentos
        ],
        "pedidos": await lgpd.pedidos_do_titular(db, usuario.id),
    }


async def excluir_conta(
    db: AsyncSession, usuario: Usuario, senha: str, ctx: ContextoRequisicao
) -> None:
    """LGPD art. 18, VI: eliminação dos dados pessoais, por ANONIMIZAÇÃO.

    Pedidos e notas fiscais guardam uma cópia própria dos dados exigidos por lei e são mantidos
    pelo prazo fiscal (5 anos — LGPD art. 16, I). O cadastro em si fica irreconhecível.
    """
    if usuario.eh_admin:
        raise PermissaoNegadaErro("A conta do administrador não pode ser excluída por aqui.")
    if not await verificar_senha(usuario.senha_hash, senha):
        raise DadosInvalidosErro(
            "Senha incorreta.", detalhes=[{"campo": "senha", "mensagem": "Senha incorreta."}]
        )

    agora = agora_utc()
    email_original = usuario.email
    usuario.nome = "Titular removido"
    usuario.email = f"removido-{usuario.id}@anonimizado.invalid"
    usuario.telefone = ""
    usuario.cpf = None
    usuario.cnpj = None
    usuario.data_nascimento = None
    usuario.razao_social = None
    usuario.nome_fantasia = None
    usuario.inscricao_estadual = None
    usuario.email_confirmado_em = None
    usuario.senha_hash = await gerar_hash(gerar_token())  # senha impossível de adivinhar
    usuario.eh_bloqueado = True
    usuario.motivo_bloqueio = "Conta excluída pelo titular (LGPD)."
    usuario.anonimizado_em = agora
    await db.execute(delete(Endereco).where(Endereco.usuario_id == usuario.id))
    await lgpd.anonimizar_relacionados(db, usuario.id, email_original, usuario.email)
    await revogar_sessoes(db, usuario.id)
    await auditoria.registrar(
        db, acao="CONTA_EXCLUIDA_LGPD", usuario_id=usuario.id, entidade="usuarios",
        entidade_id=usuario.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


# ------------------------------------------------------------------------- admin: clientes


async def obter_cliente(db: AsyncSession, cliente_id: int) -> Usuario:
    cliente = await repositorio.buscar_cliente_com_enderecos(db, cliente_id)
    if cliente is None or cliente.anonimizado_em is not None:
        raise NaoEncontradoErro("Cliente não encontrado.")
    return cliente


async def bloquear_cliente(
    db: AsyncSession, admin: Usuario, cliente_id: int, motivo: str, ctx: ContextoRequisicao
) -> Usuario:
    """RN-CLI-06: cliente bloqueado não loga nem compra; as sessões abertas são encerradas."""
    cliente = await obter_cliente(db, cliente_id)
    if cliente.eh_bloqueado:
        raise RegraNegocioErro("Este cliente já está bloqueado.", codigo="JA_BLOQUEADO")
    cliente.eh_bloqueado = True
    cliente.motivo_bloqueio = motivo
    await revogar_sessoes(db, cliente.id)
    await auditoria.registrar(
        db, acao="CLIENTE_BLOQUEADO", usuario_id=admin.id, entidade="usuarios",
        entidade_id=cliente.id, depois={"motivo": motivo}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return cliente


async def desbloquear_cliente(
    db: AsyncSession, admin: Usuario, cliente_id: int, ctx: ContextoRequisicao
) -> Usuario:
    cliente = await obter_cliente(db, cliente_id)
    if not cliente.eh_bloqueado and cliente.bloqueado_ate is None:
        raise RegraNegocioErro("Este cliente não está bloqueado.", codigo="NAO_BLOQUEADO")
    antes = {"motivo": cliente.motivo_bloqueio}
    cliente.eh_bloqueado = False
    cliente.motivo_bloqueio = None
    cliente.tentativas_login_falhas = 0
    cliente.bloqueado_ate = None
    await auditoria.registrar(
        db, acao="CLIENTE_DESBLOQUEADO", usuario_id=admin.id, entidade="usuarios",
        entidade_id=cliente.id, antes=antes, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return cliente
