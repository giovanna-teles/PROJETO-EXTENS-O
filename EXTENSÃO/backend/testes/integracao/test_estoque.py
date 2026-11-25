"""Estoque (RN-EST-01..07): movimentações atômicas, histórico e rotas do administrador."""

import asyncio

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.estoque.modelos import MovimentacaoEstoque, TipoMovimentacao
from app.modulos.estoque.servico import EstoqueInsuficienteErro, movimentar
from app.nucleo import banco
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro
from testes.conftest import AdminTeste
from testes.fabricas import criar_produto

URL = "/api/v1/admin/estoque"


class TestMovimentar:
    async def test_ciclo_completo_de_um_pedido(self, db: AsyncSession) -> None:
        produto = await criar_produto(db, estoque=10)

        await movimentar(db, produto.id, TipoMovimentacao.RESERVA, 4)  # pedido criado
        assert (produto.estoque_fisico, produto.estoque_reservado) == (10, 4)
        assert produto.estoque_disponivel == 6

        await movimentar(db, produto.id, TipoMovimentacao.SAIDA, 3)  # 3 pagos
        await movimentar(db, produto.id, TipoMovimentacao.LIBERACAO_RESERVA, 1)  # 1 cancelado
        assert (produto.estoque_fisico, produto.estoque_reservado) == (7, 0)

        await movimentar(db, produto.id, TipoMovimentacao.DEVOLUCAO, 1)
        assert produto.estoque_fisico == 8
        await db.commit()

    async def test_historico_registra_saldos_antes_e_depois(self, db: AsyncSession) -> None:
        """RN-EST-02."""
        produto = await criar_produto(db, estoque=5)
        mov = await movimentar(db, produto.id, TipoMovimentacao.RESERVA, 2, motivo="teste")
        assert (mov.fisico_antes, mov.fisico_depois) == (5, 5)
        assert (mov.reservado_antes, mov.reservado_depois) == (0, 2)
        assert mov.motivo == "teste"

    async def test_nao_reserva_mais_que_o_disponivel(self, db: AsyncSession) -> None:
        """RN-EST-01: só vende se houver estoque."""
        produto = await criar_produto(db, estoque=3)
        await movimentar(db, produto.id, TipoMovimentacao.RESERVA, 2)
        with pytest.raises(EstoqueInsuficienteErro):
            await movimentar(db, produto.id, TipoMovimentacao.RESERVA, 2)

    async def test_ajuste_negativo_nao_toca_unidades_reservadas(self, db: AsyncSession) -> None:
        produto = await criar_produto(db, estoque=5)
        await movimentar(db, produto.id, TipoMovimentacao.RESERVA, 4)
        with pytest.raises(EstoqueInsuficienteErro, match="reservadas"):
            await movimentar(db, produto.id, TipoMovimentacao.PERDA, 2)
        await movimentar(db, produto.id, TipoMovimentacao.AJUSTE_NEGATIVO, 1)
        assert produto.estoque_fisico == 4

    @pytest.mark.parametrize("tipo", [TipoMovimentacao.SAIDA, TipoMovimentacao.LIBERACAO_RESERVA])
    async def test_nao_baixa_mais_que_o_reservado(
        self, db: AsyncSession, tipo: TipoMovimentacao
    ) -> None:
        produto = await criar_produto(db, estoque=5)
        with pytest.raises(EstoqueInsuficienteErro, match="reservada"):
            await movimentar(db, produto.id, tipo, 1)

    async def test_quantidade_invalida_e_produto_inexistente(self, db: AsyncSession) -> None:
        with pytest.raises(DadosInvalidosErro):
            await movimentar(db, 1, TipoMovimentacao.ENTRADA, 0)
        with pytest.raises(NaoEncontradoErro):
            await movimentar(db, 999, TipoMovimentacao.ENTRADA, 1)

    async def test_dois_pedidos_simultaneos_pela_ultima_unidade(self, db: AsyncSession) -> None:
        """RN-EST-06 / T-EST-02: com a última unidade, só UM pedido consegue reservar."""
        produto = await criar_produto(db, estoque=1)

        async def tentar_reservar() -> bool:
            async with banco.obter_fabrica_sessoes()() as sessao:
                try:
                    await movimentar(sessao, produto.id, TipoMovimentacao.RESERVA, 1)
                    await sessao.commit()
                    return True
                except EstoqueInsuficienteErro:
                    await sessao.rollback()
                    return False

        resultados = await asyncio.gather(*(tentar_reservar() for _ in range(5)))
        assert sorted(resultados) == [False, False, False, False, True]
        await db.refresh(produto)
        assert (produto.estoque_fisico, produto.estoque_reservado) == (1, 1)


class TestRotasEstoque:
    async def test_entrada_ajuste_e_historico(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        produto = await criar_produto(db, estoque_minimo=5)
        api = admin_logado.cliente

        entrada = await api.post(
            f"{URL}/movimentacoes",
            json={
                "produto_id": produto.id, "tipo": "ENTRADA", "quantidade": 3,
                "custo_unitario_centavos": 1500, "documento_referencia": "NF 123",
            },
        )  # fmt: skip
        assert entrada.status_code == 201, entrada.text
        assert entrada.json()["fisico_depois"] == 3
        assert entrada.json()["produto_sku"] == produto.sku

        # Abaixo do mínimo (3 < 5) aparece nos alertas (RN-EST-07).
        alertas = (await api.get(f"{URL}/alertas")).json()
        assert [a["id"] for a in alertas] == [produto.id]

        sem_motivo = await api.post(
            f"{URL}/movimentacoes",
            json={"produto_id": produto.id, "tipo": "PERDA", "quantidade": 1},
        )
        assert sem_motivo.json()["erro"]["detalhes"][0]["campo"] == "motivo"

        perda = await api.post(
            f"{URL}/movimentacoes",
            json={"produto_id": produto.id, "tipo": "PERDA", "quantidade": 1, "motivo": "Avaria"},
        )
        assert perda.json()["fisico_depois"] == 2

        demais = await api.post(
            f"{URL}/movimentacoes",
            json={"produto_id": produto.id, "tipo": "AJUSTE_NEGATIVO", "quantidade": 5,
                  "motivo": "Inventário"},
        )  # fmt: skip
        assert demais.json()["erro"]["codigo"] == "ESTOQUE_INSUFICIENTE"

        historico = (
            await api.get(f"{URL}/movimentacoes", params={"produto_id": produto.id})
        ).json()
        assert [m["tipo"] for m in historico["itens"]] == ["PERDA", "ENTRADA"]
        filtrado = (await api.get(f"{URL}/movimentacoes", params={"tipo": "ENTRADA"})).json()
        assert filtrado["total"] == 1

    async def test_tipos_automaticos_nao_podem_ser_lancados_manualmente(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        produto = await criar_produto(db, estoque=5)
        resposta = await admin_logado.cliente.post(
            f"{URL}/movimentacoes",
            json={"produto_id": produto.id, "tipo": "RESERVA", "quantidade": 1},
        )
        assert resposta.status_code == 422
        assert (
            await db.scalar(
                select(MovimentacaoEstoque).where(MovimentacaoEstoque.tipo == "RESERVA")
            )
            is None
        )

    async def test_cliente_nao_movimenta_estoque(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.post(
            f"{URL}/movimentacoes", json={"produto_id": 1, "tipo": "ENTRADA", "quantidade": 1}
        )
        assert resposta.status_code == 403
