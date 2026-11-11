"""Envios: etiqueta, rastreio e entrega (RF-ADM-10 · RN-PED-04/05, RN-FRE-02/03/04)."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes.envio import (
    DadosEtiqueta,
    ItemEnvio,
    PessoaEnvio,
    VolumeEnvio,
    obter_emissor_etiquetas,
)
from app.modulos.auditoria import servico as auditoria
from app.modulos.catalogo.modelos import Produto
from app.modulos.configuracoes.servico import ConfiguracoesEmpresa, obter_configuracoes_empresa
from app.modulos.financeiro import servico as financeiro
from app.modulos.notificacoes import eventos
from app.modulos.pedidos.estados import validar_transicao
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.pedidos.servico import anotar, mudar_status, obter_pedido_admin
from app.modulos.posvenda import documentos
from app.modulos.posvenda.modelos import Envio, ProvedorEnvio, StatusEnvio
from app.modulos.posvenda.regras import nota_saida_autorizada
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.erros import RegraNegocioErro
from app.nucleo.logs import obter_logger
from app.nucleo.requisicao import ContextoRequisicao

logger = obter_logger(__name__)
INTERVALO_RASTREIO = timedelta(hours=2)  # não consulta o provedor a cada minuto


class EnvioNaoPermitidoErro(RegraNegocioErro):
    codigo = "ENVIO_NAO_PERMITIDO"


def _exigir_nfe(pedido: Pedido) -> str:
    nota = nota_saida_autorizada(pedido)
    if nota is None or not nota.chave_acesso:
        raise EnvioNaoPermitidoErro("Emita ou anexe a NF-e de venda antes (RN-FRE-04).")
    return nota.chave_acesso


def _remetente(empresa: ConfiguracoesEmpresa, simulado: bool) -> PessoaEnvio:
    if not empresa.completa and not simulado:
        raise EnvioNaoPermitidoErro(
            "Preencha os dados da empresa (remetente) em Configurações antes de gerar a etiqueta."
        )
    return PessoaEnvio(
        nome=empresa.razao_social or "Remetente (dados da empresa não configurados)",
        documento=empresa.cnpj, eh_empresa=True, inscricao_estadual=empresa.inscricao_estadual,
        telefone=empresa.telefone, email=empresa.email_atendimento,
        cep=empresa.cep or "00000000", logradouro=empresa.logradouro or "-",
        numero=empresa.numero or "-", complemento=empresa.complemento,
        bairro=empresa.bairro or "-", cidade=empresa.cidade or "-", uf=empresa.uf or "SP",
    )  # fmt: skip


async def _volume(db: AsyncSession, pedido: Pedido) -> VolumeEnvio:
    """Um volume com os itens empilhados: soma pesos e alturas; maior largura/comprimento."""
    ids = [i.produto_id for i in pedido.itens]
    produtos = {p.id: p for p in await db.scalars(select(Produto).where(Produto.id.in_(ids)))}
    peso = altura = largura = comprimento = 0
    for item in pedido.itens:
        produto = produtos[item.produto_id]
        peso += produto.peso_gramas * item.quantidade
        altura += produto.embalagem_altura_mm * item.quantidade
        largura = max(largura, produto.embalagem_largura_mm)
        comprimento = max(comprimento, produto.embalagem_comprimento_mm)
    return VolumeEnvio(peso, altura, largura, comprimento)


async def gerar_etiqueta(
    db: AsyncSession, admin: Usuario, pedido_id: int, ctx: ContextoRequisicao
) -> Pedido:
    pedido = await obter_pedido_admin(db, pedido_id)
    if pedido.status != StatusPedido.EM_SEPARACAO:
        raise EnvioNaoPermitidoErro("A etiqueta é gerada com o pedido em separação.")
    if pedido.envio is not None:
        raise EnvioNaoPermitidoErro("Este pedido já tem envio registrado.")
    chave_nfe = _exigir_nfe(pedido)
    emissor = obter_emissor_etiquetas()
    if emissor is None:
        raise EnvioNaoPermitidoErro(
            "Nenhum emissor de etiquetas configurado. Compre a etiqueta fora e informe o rastreio."
        )
    if not emissor.atende(pedido.frete_codigo):
        raise EnvioNaoPermitidoErro(
            "Este pedido foi cotado pela tabela de frete manual: compre a etiqueta fora do "
            "sistema e informe o código de rastreio."
        )
    simulado = emissor.nome == ProvedorEnvio.SIMULADO
    empresa = await obter_configuracoes_empresa(db)
    destinatario = PessoaEnvio(
        nome=pedido.entrega_destinatario, documento=pedido.cliente_documento,
        eh_empresa=pedido.cliente_tipo_pessoa == "PJ",
        inscricao_estadual=pedido.cliente_inscricao_estadual,
        telefone=pedido.cliente_telefone, email=pedido.cliente_email, cep=pedido.entrega_cep,
        logradouro=pedido.entrega_logradouro, numero=pedido.entrega_numero,
        complemento=pedido.entrega_complemento, bairro=pedido.entrega_bairro,
        cidade=pedido.entrega_cidade, uf=pedido.entrega_uf,
    )  # fmt: skip
    etiqueta = await emissor.gerar(
        DadosEtiqueta(
            referencia=pedido.numero, servico_codigo=pedido.frete_codigo,
            servico_nome=pedido.frete_servico, transportadora=pedido.frete_transportadora,
            remetente=_remetente(empresa, simulado), destinatario=destinatario,
            volume=await _volume(db, pedido),
            itens=[
                ItemEnvio(i.nome, i.quantidade, i.preco_unitario_final_centavos)
                for i in pedido.itens
            ],
            valor_declarado_centavos=pedido.total_centavos - pedido.frete_centavos,
            chave_nfe=chave_nfe, frete_cobrado_centavos=pedido.frete_centavos,
        )
    )  # fmt: skip
    db.add(
        Envio(
            pedido_id=pedido.id, provedor=etiqueta.provedor,
            transportadora=etiqueta.transportadora, servico=etiqueta.servico,
            id_externo=etiqueta.id_externo, codigo_rastreio=etiqueta.codigo_rastreio,
            url_rastreio=etiqueta.url_rastreio, etiqueta_url=etiqueta.etiqueta_url,
            etiqueta_arquivo=(
                await documentos.guardar(etiqueta.etiqueta_pdf, ".pdf")
                if etiqueta.etiqueta_pdf else None
            ),
            custo_real_centavos=etiqueta.custo_centavos, status=StatusEnvio.AGUARDANDO_POSTAGEM,
        )
    )  # fmt: skip
    anotar(db, pedido, admin.id, "Etiqueta de envio gerada.")
    await financeiro.registrar_frete_pago(db, pedido, etiqueta.custo_centavos)  # RN-FIN-03
    await auditoria.registrar(
        db, acao="ETIQUETA_GERADA", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"provedor": etiqueta.provedor,
                                       "custo": etiqueta.custo_centavos},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


@dataclass
class DadosRastreioManual:
    transportadora: str
    servico: str
    codigo_rastreio: str
    url_rastreio: str | None
    custo_real_centavos: int | None


async def informar_rastreio(
    db: AsyncSession, admin: Usuario, pedido_id: int, dados: DadosRastreioManual,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """Etiqueta comprada fora do sistema (sem conta no Melhor Envio — RN-FRE-02)."""
    pedido = await obter_pedido_admin(db, pedido_id)
    if pedido.status not in (StatusPedido.EM_SEPARACAO, StatusPedido.ENVIADO):
        raise EnvioNaoPermitidoErro("O rastreio é informado com o pedido em separação ou enviado.")
    envio = pedido.envio
    if envio is not None and envio.provedor != ProvedorEnvio.MANUAL:
        raise EnvioNaoPermitidoErro(
            "A etiqueta foi gerada pelo provedor: use “Atualizar rastreio”."
        )
    if envio is None:
        envio = Envio(pedido_id=pedido.id, provedor=ProvedorEnvio.MANUAL,
                      status=StatusEnvio.AGUARDANDO_POSTAGEM)  # fmt: skip
        db.add(envio)
    envio.transportadora = dados.transportadora
    envio.servico = dados.servico
    envio.codigo_rastreio = dados.codigo_rastreio.upper()
    envio.url_rastreio = dados.url_rastreio
    envio.custo_real_centavos = dados.custo_real_centavos
    anotar(db, pedido, admin.id, f"Código de rastreio informado: {envio.codigo_rastreio}.")
    await financeiro.registrar_frete_pago(db, pedido, dados.custo_real_centavos)  # RN-FIN-03
    await auditoria.registrar(
        db, acao="RASTREIO_INFORMADO", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"codigo": envio.codigo_rastreio}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def marcar_enviado(
    db: AsyncSession, admin: Usuario, pedido: Pedido, observacao: str | None, ctx_ip: str | None
) -> None:
    """RN-PED-04: EM_SEPARACAO → ENVIADO exige NF-e autorizada e código de rastreio."""
    validar_transicao(pedido.status, StatusPedido.ENVIADO)
    _exigir_nfe(pedido)
    envio = pedido.envio
    if envio is None or not envio.codigo_rastreio:
        raise EnvioNaoPermitidoErro("Informe o código de rastreio antes de marcar como enviado.")
    agora = agora_utc()
    pedido.enviado_em = agora
    envio.status = StatusEnvio.POSTADO
    envio.postado_em = envio.postado_em or agora
    texto = (
        f"Enviado por {envio.transportadora} {envio.servico}. Rastreio: {envio.codigo_rastreio}."
    )
    await mudar_status(
        db, pedido, StatusPedido.ENVIADO, admin.id, f"{texto} {observacao or ''}".strip()
    )
    await eventos.pedido_enviado(db, pedido, nota_saida_autorizada(pedido))  # EM-05
    await auditoria.registrar(
        db, acao="PEDIDO_ENVIADO", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"rastreio": envio.codigo_rastreio}, ip=ctx_ip,
    )  # fmt: skip


async def marcar_entregue(
    db: AsyncSession, usuario_id: int | None, pedido: Pedido, observacao: str | None,
    ctx_ip: str | None, momento: datetime | None = None,
) -> None:  # fmt: skip
    """RN-PED-05: ENVIADO → ENTREGUE (rastreio ou admin). A data inicia os prazos do CDC."""
    validar_transicao(pedido.status, StatusPedido.ENTREGUE)
    entregue = momento or agora_utc()
    pedido.entregue_em = entregue
    if pedido.envio is not None:
        pedido.envio.status = StatusEnvio.ENTREGUE
        pedido.envio.entregue_em = entregue
    await mudar_status(
        db, pedido, StatusPedido.ENTREGUE, usuario_id,
        observacao or ("Entrega confirmada pelo rastreio." if usuario_id is None
                       else "Entrega confirmada pela loja."),
    )  # fmt: skip
    await eventos.pedido_entregue(db, pedido)  # EM-06
    await auditoria.registrar(
        db, acao="PEDIDO_ENTREGUE", usuario_id=usuario_id, entidade="pedidos",
        entidade_id=pedido.id, ip=ctx_ip,
    )  # fmt: skip


async def _aplicar_rastreio(db: AsyncSession, pedido: Pedido) -> None:
    envio = pedido.envio
    emissor = obter_emissor_etiquetas()
    if envio is None or not envio.id_externo or emissor is None or emissor.nome != envio.provedor:
        raise EnvioNaoPermitidoErro("Este envio não tem rastreio automático.")
    rastreio = await emissor.rastrear(envio.id_externo)
    envio.eventos_rastreio = [
        {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in e.items()}
        for e in rastreio.eventos
    ]
    envio.rastreio_atualizado_em = agora_utc()
    if rastreio.codigo_rastreio:
        envio.codigo_rastreio = rastreio.codigo_rastreio
    if rastreio.postado_em and not envio.postado_em:
        envio.postado_em = rastreio.postado_em
    if rastreio.status == StatusEnvio.ENTREGUE and pedido.status == StatusPedido.ENVIADO:
        await marcar_entregue(db, None, pedido, None, None, rastreio.entregue_em)


async def atualizar_rastreio(
    db: AsyncSession, admin: Usuario, pedido_id: int, ctx: ContextoRequisicao
) -> Pedido:
    pedido = await obter_pedido_admin(db, pedido_id)
    await _aplicar_rastreio(db, pedido)
    await auditoria.registrar(
        db, acao="RASTREIO_ATUALIZADO", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def atualizar_rastreios_pendentes(db: AsyncSession, limite: int = 50) -> int:
    """Tarefa automática: consulta o Melhor Envio para pedidos enviados (RN-PED-05)."""
    emissor = obter_emissor_etiquetas()
    if emissor is None or emissor.nome != ProvedorEnvio.MELHOR_ENVIO:
        return 0
    corte = agora_utc() - INTERVALO_RASTREIO
    ids = list(
        await db.scalars(
            select(Pedido.id)
            .join(Envio, Envio.pedido_id == Pedido.id)
            .where(
                Pedido.status == StatusPedido.ENVIADO,
                Envio.provedor == ProvedorEnvio.MELHOR_ENVIO,
                or_(Envio.rastreio_atualizado_em.is_(None), Envio.rastreio_atualizado_em < corte),
            )
            .limit(limite)
        )
    )
    atualizados = 0
    for pedido_id in ids:
        try:
            await _aplicar_rastreio(db, await obter_pedido_admin(db, pedido_id))
            await db.commit()
            atualizados += 1
        except Exception:  # um rastreio com problema não impede os demais
            await db.rollback()
            logger.exception("rastreio_falhou", pedido_id=pedido_id)
    return atualizados
