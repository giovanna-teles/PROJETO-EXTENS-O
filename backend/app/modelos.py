"""Registro central de modelos (tabelas).

O Alembic importa este arquivo para enxergar todas as tabelas. Cada novo módulo de negócio
deve importar aqui o seu `modelos.py`.
"""

from app.modulos.auditoria.modelos import LogAuditoria
from app.modulos.autenticacao.modelos import Sessao, TokenUsoUnico
from app.modulos.carrinho.modelos import Carrinho, ItemCarrinho
from app.modulos.catalogo.modelos import Categoria, ImagemProduto, Marca, Produto
from app.modulos.configuracoes.modelos import Configuracao
from app.modulos.descontos.modelos import Cupom, FaixaDescontoQuantidade, UsoCupom
from app.modulos.estoque.modelos import MovimentacaoEstoque
from app.modulos.financeiro.modelos import CategoriaFinanceira, Fornecedor, Lancamento
from app.modulos.frete.modelos import FaixaFrete
from app.modulos.notificacoes.modelos import EmailSaida
from app.modulos.pedidos.modelos import (
    EventoWebhook,
    HistoricoStatusPedido,
    ItemPedido,
    Pagamento,
    Pedido,
)
from app.modulos.posvenda.modelos import Devolucao, Envio, Estorno, ItemDevolucao, NotaFiscal
from app.modulos.sistema.modelos import Sequencia
from app.modulos.usuarios.modelos import Consentimento, Endereco, Usuario
from app.nucleo.banco import Base

__all__ = [
    "Base",
    "Carrinho",
    "Categoria",
    "CategoriaFinanceira",
    "Configuracao",
    "Consentimento",
    "Cupom",
    "Devolucao",
    "EmailSaida",
    "Endereco",
    "Envio",
    "Estorno",
    "EventoWebhook",
    "FaixaDescontoQuantidade",
    "FaixaFrete",
    "Fornecedor",
    "HistoricoStatusPedido",
    "ImagemProduto",
    "ItemCarrinho",
    "ItemDevolucao",
    "ItemPedido",
    "Lancamento",
    "LogAuditoria",
    "Marca",
    "MovimentacaoEstoque",
    "NotaFiscal",
    "Pagamento",
    "Pedido",
    "Produto",
    "Sequencia",
    "Sessao",
    "TokenUsoUnico",
    "UsoCupom",
    "Usuario",
]
