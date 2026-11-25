"""NF-e do pedido (RF-ADM-11 · RN-NFE-01..04, RN-PED-04).

Duas formas de ter a nota autorizada no sistema:
  1. Emitir pelo emissor configurado (hoje: SIMULADO; o provedor real entra com a P-07).
  2. Anexar o XML autorizado emitido fora (emissor da SEFAZ, sistema do contador…) — o
     sistema lê a chave, o número e confere o destinatário.
"""

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes.nfe import (
    DadosEmissaoNfe,
    DestinatarioNfe,
    EmitenteNfe,
    ItemNfe,
    obter_emissor_nfe,
)
from app.modulos.auditoria import servico as auditoria
from app.modulos.configuracoes.servico import obter_configuracoes_empresa
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.pedidos.servico import anotar, obter_pedido_admin, proximo_valor_sequencia
from app.modulos.posvenda import documentos
from app.modulos.posvenda.modelos import (
    NotaFiscal,
    ProvedorNotaFiscal,
    StatusNotaFiscal,
    TipoNotaFiscal,
)
from app.modulos.posvenda.regras import nfe_cancelavel_ate, nota_saida_autorizada
from app.modulos.posvenda.xml_nfe import ler_xml_nfe
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.erros import ConflitoErro, DadosInvalidosErro, NaoEncontradoErro, RegraNegocioErro
from app.nucleo.requisicao import ContextoRequisicao

STATUS_QUE_EMITEM = frozenset({StatusPedido.PAGO, StatusPedido.EM_SEPARACAO})
STATUS_MERCADORIA_SAIU = frozenset(
    {StatusPedido.ENVIADO, StatusPedido.ENTREGUE, StatusPedido.DEVOLVIDO}
)
TAMANHO_MAXIMO_DANFE = 5 * 1024 * 1024


class NfeNaoPermitidaErro(RegraNegocioErro):
    codigo = "NFE_NAO_PERMITIDA"


def _exigir_pode_emitir_saida(pedido: Pedido) -> None:
    if pedido.status not in STATUS_QUE_EMITEM:
        raise NfeNaoPermitidaErro("A NF-e de venda é emitida para pedidos pagos ou em separação.")
    if any(
        n.tipo == TipoNotaFiscal.SAIDA
        and n.status in (StatusNotaFiscal.AUTORIZADA, StatusNotaFiscal.PROCESSANDO)
        for n in pedido.notas_fiscais
    ):
        raise NfeNaoPermitidaErro("Este pedido já tem NF-e de venda autorizada.")


def _dados_emissao(
    pedido: Pedido, emitente: EmitenteNfe, numero: int, serie: int
) -> DadosEmissaoNfe:
    produtos = sum(i.preco_unitario_centavos * i.quantidade for i in pedido.itens)
    return DadosEmissaoNfe(
        referencia=pedido.numero,
        numero=numero,
        serie=serie,
        emitida_em=agora_utc(),
        emitente=emitente,
        destinatario=DestinatarioNfe(
            nome=pedido.cliente_nome,
            tipo_pessoa=pedido.cliente_tipo_pessoa,
            documento=pedido.cliente_documento,
            inscricao_estadual=pedido.cliente_inscricao_estadual,
            logradouro=pedido.entrega_logradouro,
            numero=pedido.entrega_numero,
            complemento=pedido.entrega_complemento,
            bairro=pedido.entrega_bairro,
            cidade=pedido.entrega_cidade,
            uf=pedido.entrega_uf,
            cep=pedido.entrega_cep,
            codigo_ibge=pedido.entrega_codigo_ibge,
            email=pedido.cliente_email,
        ),
        itens=[
            ItemNfe(
                codigo=i.sku,
                descricao=i.nome,
                ncm=i.ncm,
                quantidade=i.quantidade,
                valor_unitario_centavos=i.preco_unitario_centavos,
                valor_total_centavos=i.preco_unitario_centavos * i.quantidade,
            )
            for i in pedido.itens
        ],
        produtos_centavos=produtos,
        desconto_centavos=produtos + pedido.frete_centavos - pedido.total_centavos,
        frete_centavos=pedido.frete_centavos,
        total_centavos=pedido.total_centavos,
    )


async def emitir_nfe(
    db: AsyncSession, admin: Usuario, pedido_id: int, ctx: ContextoRequisicao
) -> Pedido:
    pedido = await obter_pedido_admin(db, pedido_id)
    _exigir_pode_emitir_saida(pedido)
    emissor = obter_emissor_nfe()
    if emissor is None:
        raise NfeNaoPermitidaErro(
            "Nenhum emissor de NF-e configurado. Emita a nota fora do sistema e anexe o XML."
        )
    empresa = await obter_configuracoes_empresa(db)
    if emissor.nome != ProvedorNotaFiscal.SIMULADO and not empresa.completa:
        raise NfeNaoPermitidaErro("Preencha os dados da empresa em Configurações antes de emitir.")

    serie = empresa.nfe_serie
    numero = await proximo_valor_sequencia(db, f"nfe_serie_{serie}")
    emitente = EmitenteNfe(
        cnpj=empresa.cnpj, razao_social=empresa.razao_social,
        inscricao_estadual=empresa.inscricao_estadual, uf=empresa.uf, cidade=empresa.cidade,
    )  # fmt: skip
    resultado = await emissor.emitir(_dados_emissao(pedido, emitente, numero, serie))
    autorizada = resultado.status == StatusNotaFiscal.AUTORIZADA
    nota = NotaFiscal(
        pedido_id=pedido.id, tipo=TipoNotaFiscal.SAIDA, provedor=emissor.nome, numero=numero,
        serie=serie, chave_acesso=resultado.chave_acesso, status=resultado.status,
        mensagem=resultado.mensagem[:500],
        xml_arquivo=await documentos.guardar(resultado.xml, ".xml") if resultado.xml else None,
        danfe_arquivo=(
            await documentos.guardar(resultado.danfe_pdf, ".pdf") if resultado.danfe_pdf else None
        ),
        autorizada_em=agora_utc() if autorizada else None, usuario_id=admin.id,
    )  # fmt: skip
    db.add(nota)
    anotar(
        db, pedido, admin.id,
        f"NF-e nº {numero} autorizada." if autorizada
        else f"NF-e nº {numero} não autorizada: {resultado.mensagem}",
    )  # fmt: skip
    await auditoria.registrar(
        db, acao="NFE_EMITIDA", usuario_id=admin.id, entidade="pedidos", entidade_id=pedido.id,
        depois={"numero": numero, "serie": serie, "status": resultado.status,
                "provedor": emissor.nome},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def anexar_nfe(
    db: AsyncSession, admin: Usuario, pedido_id: int, tipo: TipoNotaFiscal, xml: bytes,
    danfe: bytes | None, ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """Registra uma NF-e autorizada emitida fora do sistema (RN-NFE-02)."""
    pedido = await obter_pedido_admin(db, pedido_id)
    if tipo == TipoNotaFiscal.SAIDA:
        _exigir_pode_emitir_saida(pedido)
    elif nota_saida_autorizada(pedido) is None:
        raise NfeNaoPermitidaErro("A NF-e de devolução se refere a uma NF-e de venda autorizada.")

    lida = await anyio.to_thread.run_sync(ler_xml_nfe, xml)
    if not lida.autorizada:
        raise DadosInvalidosErro(
            "O XML não tem o protocolo de autorização da SEFAZ. Envie o XML da nota autorizada.",
            detalhes=[{"campo": "xml", "mensagem": "Sem protocolo de autorização."}],
        )
    if (
        tipo == TipoNotaFiscal.SAIDA
        and pedido.cliente_documento
        and lida.documento_destinatario != pedido.cliente_documento
    ):
        raise DadosInvalidosErro(
            "O destinatário da nota não é o cliente deste pedido.",
            detalhes=[{"campo": "xml", "mensagem": "CPF/CNPJ do destinatário diferente."}],
        )
    if await db.scalar(select(NotaFiscal.id).where(NotaFiscal.chave_acesso == lida.chave_acesso)):
        raise ConflitoErro("Esta NF-e já foi registrada.", codigo="NFE_DUPLICADA")
    if danfe is not None and (len(danfe) > TAMANHO_MAXIMO_DANFE or not danfe.startswith(b"%PDF-")):
        raise DadosInvalidosErro(
            "O DANFE deve ser um PDF de até 5 MB.",
            detalhes=[{"campo": "danfe", "mensagem": "Envie um PDF."}],
        )

    db.add(
        NotaFiscal(
            pedido_id=pedido.id, tipo=tipo, provedor=ProvedorNotaFiscal.MANUAL,
            numero=lida.numero, serie=lida.serie, chave_acesso=lida.chave_acesso,
            status=StatusNotaFiscal.AUTORIZADA,
            mensagem=f"XML anexado pelo administrador (protocolo {lida.protocolo or '-'}).",
            xml_arquivo=await documentos.guardar(xml, ".xml"),
            danfe_arquivo=await documentos.guardar(danfe, ".pdf") if danfe else None,
            autorizada_em=agora_utc(), usuario_id=admin.id,
        )
    )  # fmt: skip
    rotulo = "de venda" if tipo == TipoNotaFiscal.SAIDA else "de devolução"
    anotar(db, pedido, admin.id, f"NF-e {rotulo} nº {lida.numero} registrada.")
    await auditoria.registrar(
        db, acao="NFE_ANEXADA", usuario_id=admin.id, entidade="pedidos", entidade_id=pedido.id,
        depois={"numero": lida.numero, "serie": lida.serie, "tipo": tipo}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def cancelar_nfe(
    db: AsyncSession, admin: Usuario, pedido_id: int, nota_id: int, justificativa: str,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """RN-NFE-03: cancela dentro do prazo e antes de a mercadoria circular."""
    pedido = await obter_pedido_admin(db, pedido_id)
    nota = next((n for n in pedido.notas_fiscais if n.id == nota_id), None)
    if nota is None:
        raise NaoEncontradoErro("Nota fiscal não encontrada.")
    if nota.status != StatusNotaFiscal.AUTORIZADA or nota.tipo != TipoNotaFiscal.SAIDA:
        raise NfeNaoPermitidaErro("Só é possível cancelar NF-e de venda autorizada.")
    if pedido.status in STATUS_MERCADORIA_SAIU:
        raise NfeNaoPermitidaErro(
            "A mercadoria já foi enviada: a NF-e não pode mais ser cancelada. "
            "Emita uma NF-e de devolução."
        )
    if nota.autorizada_em and agora_utc() > nfe_cancelavel_ate(nota.autorizada_em):
        raise NfeNaoPermitidaErro(
            "O prazo de cancelamento (24 horas após a autorização) terminou. "
            "É necessária uma NF-e de devolução."
        )
    if nota.provedor == ProvedorNotaFiscal.SIMULADO:
        emissor = obter_emissor_nfe()
        if emissor is not None and nota.chave_acesso:
            await emissor.cancelar(nota.chave_acesso, justificativa)
    # MANUAL: o admin cancelou no emissor externo e registra aqui.
    nota.status = StatusNotaFiscal.CANCELADA
    nota.cancelada_em = agora_utc()
    nota.justificativa_cancelamento = justificativa
    anotar(db, pedido, admin.id, f"NF-e nº {nota.numero} cancelada.")
    await auditoria.registrar(
        db, acao="NFE_CANCELADA", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"numero": nota.numero, "justificativa": justificativa},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)
