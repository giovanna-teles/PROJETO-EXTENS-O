"""Consultas de usuários ao banco."""

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.compartilhado.esquemas import ParametrosPaginacao
from app.compartilhado.validadores import normalizar_cnpj, somente_digitos
from app.modulos.usuarios.modelos import Endereco, PerfilUsuario, Usuario


async def buscar_por_email(db: AsyncSession, email: str) -> Usuario | None:
    return await db.scalar(select(Usuario).where(Usuario.email == email.lower()))


async def buscar_cliente_com_enderecos(db: AsyncSession, usuario_id: int) -> Usuario | None:
    return await db.scalar(
        select(Usuario)
        .where(Usuario.id == usuario_id, Usuario.perfil == PerfilUsuario.CLIENTE)
        .options(selectinload(Usuario.enderecos))
    )


async def existe_email(db: AsyncSession, email: str) -> bool:
    return bool(await db.scalar(select(exists().where(Usuario.email == email.lower()))))


async def existe_cpf(db: AsyncSession, cpf: str) -> bool:
    return bool(await db.scalar(select(exists().where(Usuario.cpf == cpf))))


async def existe_cnpj(db: AsyncSession, cnpj: str) -> bool:
    return bool(await db.scalar(select(exists().where(Usuario.cnpj == cnpj))))


async def existe_administrador(db: AsyncSession) -> bool:
    return bool(await db.scalar(select(exists().where(Usuario.perfil == PerfilUsuario.ADMIN))))


async def listar_clientes(
    db: AsyncSession,
    paginacao: ParametrosPaginacao,
    *,
    busca: str | None = None,
    tipo_pessoa: str | None = None,
    bloqueados: bool | None = None,
) -> tuple[list[Usuario], int]:
    filtros = [Usuario.perfil == PerfilUsuario.CLIENTE, Usuario.anonimizado_em.is_(None)]
    if busca:
        termo = busca.strip()
        condicoes = [
            Usuario.nome.icontains(termo, autoescape=True),
            Usuario.email.icontains(termo, autoescape=True),
            Usuario.razao_social.icontains(termo, autoescape=True),
        ]
        if digitos := somente_digitos(termo):
            condicoes.append(Usuario.cpf.startswith(digitos, autoescape=True))
        if documento := normalizar_cnpj(termo):
            condicoes.append(Usuario.cnpj.startswith(documento, autoescape=True))
        filtros.append(or_(*condicoes))
    if tipo_pessoa:
        filtros.append(Usuario.tipo_pessoa == tipo_pessoa)
    if bloqueados is not None:
        filtros.append(Usuario.eh_bloqueado.is_(bloqueados))

    total = await db.scalar(select(func.count(Usuario.id)).where(*filtros)) or 0
    usuarios = await db.scalars(
        select(Usuario)
        .where(*filtros)
        .order_by(Usuario.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(usuarios), total


async def listar_enderecos(db: AsyncSession, usuario_id: int) -> list[Endereco]:
    return list(
        await db.scalars(
            select(Endereco).where(Endereco.usuario_id == usuario_id).order_by(Endereco.id)
        )
    )


async def contar_enderecos(db: AsyncSession, usuario_id: int) -> int:
    return (
        await db.scalar(select(func.count(Endereco.id)).where(Endereco.usuario_id == usuario_id))
        or 0
    )


async def buscar_endereco_do_usuario(
    db: AsyncSession, usuario_id: int, endereco_id: int
) -> Endereco | None:
    """Sempre filtra pelo dono — impede acessar endereço de outro cliente (IDOR, doc 05)."""
    return await db.scalar(
        select(Endereco).where(Endereco.id == endereco_id, Endereco.usuario_id == usuario_id)
    )
