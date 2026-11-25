"""Formas de pagamento disponíveis conforme as configurações do admin (RN-PAG-01, RN-DES-04)."""

from app.compartilhado.esquemas import EsquemaSaida
from app.integracoes.pagamento import obter_gateway
from app.modulos.configuracoes.servico import ConfiguracoesPagamento
from app.modulos.pedidos.modelos import FormaPagamento


class FormaDisponivel(EsquemaSaida):
    codigo: str
    nome: str
    descricao: str
    percentual_desconto: int


def formas_disponiveis(config: ConfiguracoesPagamento) -> list[FormaDisponivel]:
    formas = []
    if config.pix_automatico_ativo and obter_gateway() is not None:
        formas.append(
            FormaDisponivel(
                codigo=FormaPagamento.PIX, nome="Pix",
                descricao="QR Code / copia e cola, com confirmação automática.",
                percentual_desconto=config.desconto_pix_percentual,
            )
        )  # fmt: skip
    if config.pix_manual_ativo and config.pix_chave:
        formas.append(
            FormaDisponivel(
                codigo=FormaPagamento.PIX_MANUAL, nome="Pix (chave)",
                descricao="Pague pela chave Pix e envie o comprovante. Confirmação pela loja.",
                percentual_desconto=config.desconto_pix_percentual,
            )
        )  # fmt: skip
    if config.transferencia_ativa and config.transferencia_instrucoes:
        formas.append(
            FormaDisponivel(
                codigo=FormaPagamento.TRANSFERENCIA, nome="Transferência bancária",
                descricao="TED ou depósito; envie o comprovante. Confirmação pela loja.",
                percentual_desconto=0,
            )
        )  # fmt: skip
    return formas
