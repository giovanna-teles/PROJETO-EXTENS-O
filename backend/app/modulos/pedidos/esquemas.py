"""Esquemas de pedidos e pagamentos."""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.modulos.pedidos.estados import NOMES, TRANSICOES
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.posvenda.esquemas import (
    PosVendaAdmin,
    PosVendaCliente,
    posvenda_admin,
    posvenda_cliente,
)
from app.nucleo.config import obter_configuracoes

# RN-DEV-03: o cliente cancela pelo site enquanto o pedido não foi enviado.
PODE_CANCELAR = frozenset(
    {StatusPedido.AGUARDANDO_PAGAMENTO, StatusPedido.PAGO, StatusPedido.EM_SEPARACAO}
)


class NovoPedido(EsquemaEntrada):
    endereco_id: int
    opcao_frete: Annotated[str, Field(min_length=1, max_length=40)]
    forma_pagamento: Annotated[str, Field(min_length=1, max_length=20)]
    # Gerada pelo navegador a cada tentativa: evita pedido duplicado por duplo clique.
    chave_idempotencia: Annotated[str, Field(min_length=8, max_length=64)] | None = None


class ItemPedidoSaida(EsquemaSaida):
    id: int
    produto_id: int
    sku: str
    nome: str
    quantidade: int
    preco_unitario_centavos: int
    percentual_desconto_quantidade: int
    preco_unitario_final_centavos: int
    desconto_cupom_centavos: int
    total_centavos: int


class HistoricoSaida(EsquemaSaida):
    status_anterior: str | None
    status_novo: str
    observacao: str | None
    criado_em: datetime


class PagamentoSaida(EsquemaSaida):
    metodo: str
    status: str
    valor_centavos: int
    instrucoes: dict[str, Any] | None
    comprovante_enviado: bool
    comprovante_enviado_em: datetime | None
    aprovado_em: datetime | None


class EntregaSaida(EsquemaSaida):
    destinatario: str
    cep: str
    logradouro: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    uf: str


class PedidoResumoSaida(EsquemaSaida):
    numero: str
    status: str
    status_nome: str
    criado_em: datetime
    total_centavos: int
    quantidade_itens: int
    forma_pagamento: str
    pagamento_status: str | None


class PedidoSaida(EsquemaSaida):
    numero: str
    status: str
    status_nome: str
    criado_em: datetime
    expira_em: datetime | None
    pago_em: datetime | None
    enviado_em: datetime | None
    entregue_em: datetime | None
    cancelado_em: datetime | None
    motivo_cancelamento: str | None
    itens: list[ItemPedidoSaida]
    entrega: EntregaSaida
    frete_servico: str
    frete_transportadora: str
    prazo_entrega_dias_uteis: int
    subtotal_bruto_centavos: int
    desconto_quantidade_centavos: int
    subtotal_centavos: int
    cupom_codigo: str | None
    desconto_cupom_centavos: int
    desconto_pagamento_centavos: int
    frete_centavos: int
    total_centavos: int
    forma_pagamento: str
    pagamento: PagamentoSaida | None
    historico: list[HistoricoSaida]
    pode_cancelar: bool
    pode_enviar_comprovante: bool
    posvenda: PosVendaCliente


class ClientePedidoSaida(EsquemaSaida):
    id: int
    nome: str
    tipo_pessoa: str | None
    documento: str | None  # completo: o admin precisa dele para a NF-e
    email: str
    telefone: str


class PedidoAdminSaida(PedidoSaida):
    id: int
    cliente: ClientePedidoSaida
    observacao_interna: str | None
    pagamento_id: int | None
    proximos_status: list[str]
    simulacao_disponivel: bool  # gateway SIMULADO (somente fora da produção)
    posvenda_admin: PosVendaAdmin


class PedidoAdminResumoSaida(PedidoResumoSaida):
    id: int
    cliente_nome: str
    cliente_email: str


class ConfirmarPagamento(EsquemaEntrada):
    observacao: Annotated[str, Field(max_length=500)] | None = None


class ObservacaoInterna(EsquemaEntrada):
    texto: Annotated[str, Field(max_length=1000)] | None = None


class SimularAprovacao(EsquemaEntrada):
    status: Literal["APROVADO", "RECUSADO"] = "APROVADO"


# ------------------------------------------------------------------------------- conversões


def _pagamento(pedido: Pedido) -> PagamentoSaida | None:
    if not pedido.pagamentos:
        return None
    p = pedido.pagamentos[-1]
    return PagamentoSaida(
        metodo=p.metodo,
        status=p.status,
        valor_centavos=p.valor_centavos,
        instrucoes=p.instrucoes,
        comprovante_enviado=bool(p.comprovante_arquivo),
        comprovante_enviado_em=p.comprovante_enviado_em,
        aprovado_em=p.aprovado_em,
    )


def _campos(pedido: Pedido) -> dict[str, Any]:
    pagamento = _pagamento(pedido)
    aguardando = pedido.status == StatusPedido.AGUARDANDO_PAGAMENTO
    return {
        "numero": pedido.numero,
        "status": pedido.status,
        "status_nome": NOMES[StatusPedido(pedido.status)],
        "criado_em": pedido.criado_em,
        "expira_em": pedido.expira_em,
        "pago_em": pedido.pago_em,
        "enviado_em": pedido.enviado_em,
        "entregue_em": pedido.entregue_em,
        "cancelado_em": pedido.cancelado_em,
        "motivo_cancelamento": pedido.motivo_cancelamento,
        "itens": [ItemPedidoSaida.model_validate(i) for i in pedido.itens],
        "entrega": EntregaSaida(
            destinatario=pedido.entrega_destinatario,
            cep=pedido.entrega_cep,
            logradouro=pedido.entrega_logradouro,
            numero=pedido.entrega_numero,
            complemento=pedido.entrega_complemento,
            bairro=pedido.entrega_bairro,
            cidade=pedido.entrega_cidade,
            uf=pedido.entrega_uf,
        ),
        "frete_servico": pedido.frete_servico,
        "frete_transportadora": pedido.frete_transportadora,
        "prazo_entrega_dias_uteis": pedido.prazo_entrega_dias_uteis,
        "subtotal_bruto_centavos": pedido.subtotal_bruto_centavos,
        "desconto_quantidade_centavos": pedido.desconto_quantidade_centavos,
        "subtotal_centavos": pedido.subtotal_centavos,
        "cupom_codigo": pedido.cupom_codigo,
        "desconto_cupom_centavos": pedido.desconto_cupom_centavos,
        "desconto_pagamento_centavos": pedido.desconto_pagamento_centavos,
        "frete_centavos": pedido.frete_centavos,
        "total_centavos": pedido.total_centavos,
        "forma_pagamento": pedido.forma_pagamento,
        "pagamento": pagamento,
        "historico": [HistoricoSaida.model_validate(h) for h in pedido.historico],
        "pode_cancelar": pedido.status in PODE_CANCELAR,
        "posvenda": posvenda_cliente(pedido),
        "pode_enviar_comprovante": aguardando
        and pagamento is not None
        and pedido.pagamentos[-1].provedor == "MANUAL",
    }


def pedido_saida(pedido: Pedido) -> PedidoSaida:
    return PedidoSaida(**_campos(pedido))


def pedido_admin_saida(pedido: Pedido) -> PedidoAdminSaida:
    return PedidoAdminSaida(
        **_campos(pedido),
        id=pedido.id,
        cliente=ClientePedidoSaida(
            id=pedido.usuario_id,
            nome=pedido.cliente_nome,
            tipo_pessoa=pedido.cliente_tipo_pessoa,
            documento=pedido.cliente_documento,
            email=pedido.cliente_email,
            telefone=pedido.cliente_telefone,
        ),
        observacao_interna=pedido.observacao_interna,
        pagamento_id=pedido.pagamentos[-1].id if pedido.pagamentos else None,
        proximos_status=sorted(TRANSICOES[StatusPedido(pedido.status)]),
        simulacao_disponivel=bool(
            pedido.pagamentos
            and pedido.pagamentos[-1].provedor == "SIMULADO"
            and not obter_configuracoes().eh_producao
        ),
        posvenda_admin=posvenda_admin(pedido),
    )


def _resumo_campos(pedido: Pedido) -> dict[str, Any]:
    return {
        "numero": pedido.numero,
        "status": pedido.status,
        "status_nome": NOMES[StatusPedido(pedido.status)],
        "criado_em": pedido.criado_em,
        "total_centavos": pedido.total_centavos,
        "quantidade_itens": sum(i.quantidade for i in pedido.itens),
        "forma_pagamento": pedido.forma_pagamento,
        "pagamento_status": pedido.pagamentos[-1].status if pedido.pagamentos else None,
    }


def pedido_resumo(pedido: Pedido) -> PedidoResumoSaida:
    return PedidoResumoSaida(**_resumo_campos(pedido))


def pedido_admin_resumo(pedido: Pedido) -> PedidoAdminResumoSaida:
    return PedidoAdminResumoSaida(
        **_resumo_campos(pedido),
        id=pedido.id,
        cliente_nome=pedido.cliente_nome,
        cliente_email=pedido.cliente_email,
    )
