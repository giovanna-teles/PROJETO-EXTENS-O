"""Esquemas do pós-venda: entrada (ações) e as partes do pedido exibidas ao cliente/admin."""

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import Field

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import ChavePix
from app.integracoes.envio import obter_emissor_etiquetas
from app.integracoes.nfe import obter_emissor_nfe
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.posvenda.devolucoes import STATUS_PAGO_NAO_ENVIADO, pago_por_gateway
from app.modulos.posvenda.modelos import (
    Devolucao,
    Estorno,
    MetodoEstorno,
    NotaFiscal,
    ProvedorEnvio,
    StatusDevolucao,
    StatusEstorno,
    StatusNotaFiscal,
    TipoNotaFiscal,
)
from app.modulos.posvenda.regras import (
    nfe_cancelavel_ate,
    nota_saida_autorizada,
    prazo_arrependimento,
    quantidades_devolviveis,
    valor_sugerido,
)
from app.nucleo.criptografia import decifrar

NOMES_DEVOLUCAO = {
    StatusDevolucao.SOLICITADA: "Solicitada",
    StatusDevolucao.APROVADA: "Aprovada — aguardando o produto",
    StatusDevolucao.PRODUTO_RECEBIDO: "Produto recebido — estorno em andamento",
    StatusDevolucao.ESTORNADA: "Concluída (estornada)",
    StatusDevolucao.RECUSADA: "Recusada",
}

# ------------------------------------------------------------------------------------ entrada


class CancelarPedido(EsquemaEntrada):
    chave_pix: ChavePix | None = None  # obrigatória se o pedido pago foi por Pix manual


class InformarChavePix(EsquemaEntrada):
    chave_pix: ChavePix


class ItemSolicitacao(EsquemaEntrada):
    item_pedido_id: int
    quantidade: Annotated[int, Field(ge=0, le=10_000)]


class SolicitarDevolucao(EsquemaEntrada):
    tipo: Literal["ARREPENDIMENTO", "DEFEITO"]
    motivo: Annotated[str, Field(min_length=10, max_length=1000)]
    data_constatacao: date | None = None
    itens: Annotated[list[ItemSolicitacao], Field(min_length=1, max_length=200)]
    chave_pix: ChavePix | None = None


class AlterarStatus(EsquemaEntrada):
    status: Literal["EM_SEPARACAO", "CANCELADO", "ENVIADO", "ENTREGUE"]
    observacao: Annotated[str, Field(max_length=255)] | None = None


class CancelarNfe(EsquemaEntrada):
    # Exigência da SEFAZ: justificativa de 15 a 255 caracteres.
    justificativa: Annotated[str, Field(min_length=15, max_length=255)]


class RastreioManual(EsquemaEntrada):
    transportadora: Annotated[str, Field(min_length=2, max_length=60)]
    servico: Annotated[str, Field(min_length=2, max_length=60)]
    codigo_rastreio: Annotated[str, Field(min_length=5, max_length=50, pattern=r"^[A-Za-z0-9-]+$")]
    url_rastreio: Annotated[str, Field(max_length=300, pattern=r"^https://")] | None = None
    custo_real_centavos: Annotated[int, Field(ge=0, le=10_000_000)] | None = None


class AprovarDevolucao(EsquemaEntrada):
    instrucoes_envio: Annotated[str, Field(min_length=10, max_length=2000)]
    valor_estorno_centavos: Annotated[int, Field(ge=1, le=100_000_000)] | None = None


class RecusarDevolucao(EsquemaEntrada):
    justificativa: Annotated[str, Field(min_length=10, max_length=500)]


class DestinoItem(EsquemaEntrada):
    item_id: int  # id do item da devolução
    destino: Literal["VENDAVEL", "AVARIADO"]


class ReceberDevolucao(EsquemaEntrada):
    itens: Annotated[list[DestinoItem], Field(min_length=1, max_length=200)]


# -------------------------------------------------------------------------------------- saída


class NotaFiscalSaida(EsquemaSaida):
    id: int
    tipo: str
    numero: int | None
    serie: int | None
    chave_acesso: str | None
    status: str
    autorizada_em: datetime | None
    tem_xml: bool
    tem_danfe: bool


class NotaFiscalAdminSaida(NotaFiscalSaida):
    provedor: str
    mensagem: str | None
    cancelada_em: datetime | None
    justificativa_cancelamento: str | None
    cancelavel_ate: datetime | None


class EnvioSaida(EsquemaSaida):
    transportadora: str
    servico: str
    codigo_rastreio: str | None
    url_rastreio: str | None
    status: str
    eventos_rastreio: list[dict[str, Any]]
    postado_em: datetime | None
    entregue_em: datetime | None


class EnvioAdminSaida(EnvioSaida):
    provedor: str
    custo_real_centavos: int | None
    tem_etiqueta: bool
    etiqueta_url: str | None
    rastreio_atualizado_em: datetime | None


class EstornoSaida(EsquemaSaida):
    id: int
    devolucao_id: int | None
    valor_centavos: int
    metodo: str
    status: str
    concluido_em: datetime | None
    aguardando_chave_pix: bool
    tem_comprovante: bool


class EstornoAdminSaida(EstornoSaida):
    motivo: str
    chave_pix: str | None  # o admin precisa da chave completa para fazer o Pix


class ItemDevolucaoSaida(EsquemaSaida):
    id: int
    item_pedido_id: int
    sku: str
    nome: str
    quantidade: int
    destino: str | None


class DevolucaoSaida(EsquemaSaida):
    id: int
    tipo: str
    status: str
    status_nome: str
    motivo: str
    data_constatacao: date | None
    itens: list[ItemDevolucaoSaida]
    instrucoes_envio: str | None
    justificativa_recusa: str | None
    valor_estorno_centavos: int | None
    criado_em: datetime
    aprovada_em: datetime | None
    recebido_em: datetime | None
    estornado_em: datetime | None


class DevolucaoAdminSaida(DevolucaoSaida):
    valor_sugerido_centavos: int | None


class ItemDevolvivel(EsquemaSaida):
    item_pedido_id: int
    quantidade: int


class PosVendaCliente(EsquemaSaida):
    envio: EnvioSaida | None
    notas_fiscais: list[NotaFiscalSaida]
    estornos: list[EstornoSaida]
    devolucoes: list[DevolucaoSaida]
    cancelamento_exige_chave_pix: bool
    pode_solicitar_devolucao: bool
    arrependimento_ate: date | None
    itens_devolviveis: list[ItemDevolvivel]
    devolucao_exige_chave_pix: bool


class AcoesAdmin(EsquemaSaida):
    emissor_nfe: str | None
    pode_emitir_nfe: bool
    pode_anexar_nfe_venda: bool
    pode_anexar_nfe_devolucao: bool
    emissor_etiquetas: str | None
    pode_gerar_etiqueta: bool
    pode_informar_rastreio: bool
    pode_atualizar_rastreio: bool


class PosVendaAdmin(EsquemaSaida):
    envio: EnvioAdminSaida | None
    notas_fiscais: list[NotaFiscalAdminSaida]
    estornos: list[EstornoAdminSaida]
    devolucoes: list[DevolucaoAdminSaida]
    acoes: AcoesAdmin
    alertas: list[str]


# ------------------------------------------------------------------------------- conversões


def _nota(n: NotaFiscal) -> dict[str, Any]:
    return {
        "id": n.id, "tipo": n.tipo, "numero": n.numero, "serie": n.serie,
        "chave_acesso": n.chave_acesso, "status": n.status, "autorizada_em": n.autorizada_em,
        "tem_xml": bool(n.xml_arquivo), "tem_danfe": bool(n.danfe_arquivo),
    }  # fmt: skip


def _estorno(e: Estorno) -> dict[str, Any]:
    return {
        "id": e.id, "devolucao_id": e.devolucao_id, "valor_centavos": e.valor_centavos,
        "metodo": e.metodo, "status": e.status, "concluido_em": e.concluido_em,
        "aguardando_chave_pix": e.status == StatusEstorno.PENDENTE
        and e.metodo == MetodoEstorno.PIX_MANUAL and not e.chave_pix_cifrada,
        "tem_comprovante": bool(e.comprovante_arquivo),
    }  # fmt: skip


def _devolucao(pedido: Pedido, d: Devolucao) -> dict[str, Any]:
    itens_pedido = {i.id: i for i in pedido.itens}
    return {
        "id": d.id, "tipo": d.tipo, "status": d.status,
        "status_nome": NOMES_DEVOLUCAO[StatusDevolucao(d.status)], "motivo": d.motivo,
        "data_constatacao": d.data_constatacao,
        "itens": [
            ItemDevolucaoSaida(
                id=i.id, item_pedido_id=i.item_pedido_id,
                sku=itens_pedido[i.item_pedido_id].sku, nome=itens_pedido[i.item_pedido_id].nome,
                quantidade=i.quantidade, destino=i.destino,
            )
            for i in d.itens
        ],
        "instrucoes_envio": d.instrucoes_envio, "justificativa_recusa": d.justificativa_recusa,
        "valor_estorno_centavos": d.valor_estorno_centavos, "criado_em": d.criado_em,
        "aprovada_em": d.aprovada_em, "recebido_em": d.recebido_em,
        "estornado_em": d.estornado_em,
    }  # fmt: skip


def _envio(pedido: Pedido) -> dict[str, Any] | None:
    e = pedido.envio
    if e is None:
        return None
    return {
        "transportadora": e.transportadora, "servico": e.servico,
        "codigo_rastreio": e.codigo_rastreio, "url_rastreio": e.url_rastreio,
        "status": e.status, "eventos_rastreio": e.eventos_rastreio or [],
        "postado_em": e.postado_em, "entregue_em": e.entregue_em,
    }  # fmt: skip


def posvenda_cliente(pedido: Pedido) -> PosVendaCliente:
    devolviveis = quantidades_devolviveis(pedido)
    entregue = pedido.status == StatusPedido.ENTREGUE and pedido.entregue_em is not None
    manual = not pago_por_gateway(pedido)
    envio = _envio(pedido)
    return PosVendaCliente(
        envio=EnvioSaida(**envio) if envio else None,
        notas_fiscais=[
            NotaFiscalSaida(**_nota(n))
            for n in pedido.notas_fiscais
            if n.status == StatusNotaFiscal.AUTORIZADA
        ],
        estornos=[EstornoSaida(**_estorno(e)) for e in pedido.estornos],
        devolucoes=[DevolucaoSaida(**_devolucao(pedido, d)) for d in pedido.devolucoes],
        cancelamento_exige_chave_pix=pedido.status in STATUS_PAGO_NAO_ENVIADO and manual,
        pode_solicitar_devolucao=entregue and any(q > 0 for q in devolviveis.values()),
        arrependimento_ate=(
            prazo_arrependimento(pedido.entregue_em) if pedido.entregue_em else None
        ),
        itens_devolviveis=[
            ItemDevolvivel(item_pedido_id=i, quantidade=q) for i, q in devolviveis.items() if q > 0
        ],
        devolucao_exige_chave_pix=manual,
    )


def _alertas(pedido: Pedido) -> list[str]:
    alertas = []
    cancelado = pedido.status == StatusPedido.CANCELADO
    if cancelado and nota_saida_autorizada(pedido):
        alertas.append(
            "Pedido cancelado com NF-e autorizada: cancele a NF-e (até 24 h após a "
            "autorização) ou registre a NF-e de devolução."
        )
    if cancelado and pedido.envio is not None:
        alertas.append(
            "Pedido cancelado com etiqueta gerada: cancele a etiqueta no provedor de frete "
            "para reaver o valor."
        )
    for estorno in pedido.estornos:
        if estorno.status == StatusEstorno.PENDENTE:
            falta_chave = (
                estorno.metodo == MetodoEstorno.PIX_MANUAL and not estorno.chave_pix_cifrada
            )
            alertas.append(
                f"Estorno pendente de R$ {estorno.valor_centavos / 100:.2f}".replace(".", ",")
                + (" — aguardando o cliente informar a chave Pix." if falta_chave else ".")
            )
    recebeu_devolucao = any(
        d.status in (StatusDevolucao.PRODUTO_RECEBIDO, StatusDevolucao.ESTORNADA)
        for d in pedido.devolucoes
    )
    tem_nota_devolucao = any(
        n.tipo == TipoNotaFiscal.DEVOLUCAO and n.status == StatusNotaFiscal.AUTORIZADA
        for n in pedido.notas_fiscais
    )
    if recebeu_devolucao and not tem_nota_devolucao and nota_saida_autorizada(pedido):
        alertas.append("Mercadoria devolvida: registre a NF-e de devolução (entrada).")
    return alertas


def posvenda_admin(pedido: Pedido) -> PosVendaAdmin:
    emissor_nfe = obter_emissor_nfe()
    emissor_etiquetas = obter_emissor_etiquetas()
    autorizada = nota_saida_autorizada(pedido)
    pode_venda = pedido.status in STATUS_PAGO_NAO_ENVIADO and not any(
        n.tipo == TipoNotaFiscal.SAIDA
        and n.status in (StatusNotaFiscal.AUTORIZADA, StatusNotaFiscal.PROCESSANDO)
        for n in pedido.notas_fiscais
    )
    envio = pedido.envio
    separacao_ou_enviado = pedido.status in (StatusPedido.EM_SEPARACAO, StatusPedido.ENVIADO)
    envio_dados = _envio(pedido)
    return PosVendaAdmin(
        envio=(
            EnvioAdminSaida(
                **envio_dados,
                provedor=envio.provedor,
                custo_real_centavos=envio.custo_real_centavos,
                tem_etiqueta=bool(envio.etiqueta_arquivo),
                etiqueta_url=envio.etiqueta_url,
                rastreio_atualizado_em=envio.rastreio_atualizado_em,
            )
            if envio is not None and envio_dados is not None
            else None
        ),
        notas_fiscais=[
            NotaFiscalAdminSaida(
                **_nota(n),
                provedor=n.provedor,
                mensagem=n.mensagem,
                cancelada_em=n.cancelada_em,
                justificativa_cancelamento=n.justificativa_cancelamento,
                cancelavel_ate=(
                    nfe_cancelavel_ate(n.autorizada_em)
                    if n.autorizada_em
                    and n.status == StatusNotaFiscal.AUTORIZADA
                    and n.tipo == TipoNotaFiscal.SAIDA
                    else None
                ),
            )
            for n in pedido.notas_fiscais
        ],
        estornos=[
            EstornoAdminSaida(
                **_estorno(e),
                motivo=e.motivo,
                chave_pix=decifrar(e.chave_pix_cifrada) if e.chave_pix_cifrada else None,
            )
            for e in pedido.estornos
        ],
        devolucoes=[
            DevolucaoAdminSaida(
                **_devolucao(pedido, d),
                valor_sugerido_centavos=(
                    valor_sugerido(
                        pedido,
                        {i.item_pedido_id: i.quantidade for i in d.itens},
                        ja_registrada=True,
                    )
                    if d.status == StatusDevolucao.SOLICITADA
                    else None
                ),
            )
            for d in pedido.devolucoes
        ],
        acoes=AcoesAdmin(
            emissor_nfe=emissor_nfe.nome if emissor_nfe else None,
            pode_emitir_nfe=pode_venda and emissor_nfe is not None,
            pode_anexar_nfe_venda=pode_venda,
            pode_anexar_nfe_devolucao=autorizada is not None,
            emissor_etiquetas=emissor_etiquetas.nome if emissor_etiquetas else None,
            pode_gerar_etiqueta=(
                pedido.status == StatusPedido.EM_SEPARACAO
                and envio is None
                and autorizada is not None
                and emissor_etiquetas is not None
                and emissor_etiquetas.atende(pedido.frete_codigo)
            ),
            pode_informar_rastreio=separacao_ou_enviado
            and (envio is None or envio.provedor == ProvedorEnvio.MANUAL),
            pode_atualizar_rastreio=separacao_ou_enviado
            and envio is not None
            and envio.provedor != ProvedorEnvio.MANUAL
            and bool(envio.id_externo),
        ),
        alertas=_alertas(pedido),
    )
