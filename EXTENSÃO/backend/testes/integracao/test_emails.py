"""E-mails automáticos (requisitos §5: EM-01..EM-12) e a fila de saída (Etapa 7)."""

from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes import email as modulo_email
from app.modulos.catalogo.modelos import Produto
from app.modulos.notificacoes import fila
from app.modulos.notificacoes.modelos import EmailSaida
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes, obter_configuracoes
from testes.conftest import AdminTeste, ler_emails
from testes.integracao.conftest import ADMIN, URL, _finalizar
from testes.integracao.test_posvenda import CHAVE_PIX, _entregue, _pago

CLIENTE = "maria@exemplo.com.br"
EMAIL_ADMIN = "admin@elicibelts.com.br"


@pytest.fixture(autouse=True)
def _emissores_simulados(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVEDOR_NFE", "simulado")
    monkeypatch.setenv("ETIQUETAS_SIMULADAS", "true")
    obter_configuracoes.cache_clear()


def _assuntos(config: Configuracoes, destinatario: str) -> list[str]:
    return [e["assunto"] for e in ler_emails(config, destinatario)]


async def _eventos(db: AsyncSession) -> list[tuple[str, str, str]]:
    linhas = await db.execute(
        select(EmailSaida.evento, EmailSaida.destinatario, EmailSaida.status).order_by(
            EmailSaida.id
        )
    )
    return [(e, d, s) for e, d, s in linhas]


class TestEventosDoPedido:
    async def test_jornada_completa_gera_os_emails_certos(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste,
        db: AsyncSession, config_teste: Configuracoes,
    ) -> None:  # fmt: skip
        pedido_id, numero = await _entregue(cliente_pf, compra, loja)

        eventos = await _eventos(db)
        assert [(e, d) for e, d, _ in eventos] == [
            ("EM-03", CLIENTE), ("EM-09", EMAIL_ADMIN),  # pedido recebido / novo pedido
            ("EM-04", CLIENTE), ("EM-10", EMAIL_ADMIN),  # pagamento aprovado
            ("EM-05", CLIENTE), ("EM-06", CLIENTE),  # enviado / entregue
        ]  # fmt: skip
        assert all(s == "ENVIADO" for *_, s in eventos)  # despachados ao fim da requisição

        do_cliente = ler_emails(config_teste, CLIENTE)
        recebido = next(e for e in do_cliente if e["assunto"].startswith("Recebemos seu pedido"))
        assert numero in recebido["assunto"]
        assert "financeiro@elicibelts.com.br" in recebido["texto"]  # chave Pix para pagar
        assert "R$ 205,00" in recebido["texto"]
        assert f"http://loja.teste/minha-conta/pedidos/{numero}" in recebido["texto"]
        enviado = next(e for e in do_cliente if "foi enviado" in e["assunto"])
        assert "Código de rastreio: AB123456789BR" in enviado["texto"]
        assert "NF-e nº 1" in enviado["texto"]
        entregue = next(e for e in do_cliente if "entregue" in e["assunto"])
        assert "desistir da compra até" in entregue["texto"]
        assert any(f"Novo pedido {numero}" in a for a in _assuntos(config_teste, EMAIL_ADMIN))

        # Devolução: EM-08 a cada etapa e EM-12 para o admin na solicitação.
        item_id = (await cliente_pf.get(f"{URL}/{numero}")).json()["itens"][0]["id"]
        solicitada = await cliente_pf.post(
            f"{URL}/{numero}/devolucoes",
            json={"tipo": "ARREPENDIMENTO", "motivo": "Comprei o modelo errado.",
                  "chave_pix": CHAVE_PIX, "itens": [{"item_pedido_id": item_id, "quantidade": 2}]},
        )  # fmt: skip
        devolucao_id = solicitada.json()["posvenda"]["devolucoes"][0]["id"]
        base = f"{ADMIN}/{pedido_id}/devolucoes/{devolucao_id}"
        await loja.cliente.post(
            f"{base}/aprovar", json={"instrucoes_envio": "Código 999 nos Correios."}
        )
        aprovado = next(
            e
            for e in ler_emails(config_teste, CLIENTE)
            if e["assunto"].startswith("Devolução aprovada")
        )
        assert "Código 999 nos Correios." in aprovado["texto"]
        assert any(
            "Nova solicitação de devolução" in a for a in _assuntos(config_teste, EMAIL_ADMIN)
        )

    async def test_cancelamento_pelo_cliente_avisa_cliente_e_admin(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste,
        config_teste: Configuracoes,
    ) -> None:  # fmt: skip
        _pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await cliente_pf.post(f"{URL}/{numero}/cancelar", json={"chave_pix": CHAVE_PIX})
        cancelado = next(
            e for e in ler_emails(config_teste, CLIENTE) if e["assunto"].endswith("cancelado")
        )
        assert "Estorno de R$ 205,00: pendente" in cancelado["texto"]
        admin = [a for a in _assuntos(config_teste, EMAIL_ADMIN) if "Cliente cancelou" in a]
        assert admin == [f"Cliente cancelou o pedido {numero}"]

    async def test_expiracao_avisa_so_o_cliente(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        config_teste: Configuracoes,
    ) -> None:  # fmt: skip
        from app.modulos.pedidos.modelos import Pedido  # noqa: PLC0415
        from app.modulos.pedidos.servico import expirar_pedidos  # noqa: PLC0415

        await _finalizar(cliente_pf, compra["escolhas"])
        await db.execute(update(Pedido).values(expira_em=agora_utc() - timedelta(minutes=1)))
        await db.commit()
        assert await expirar_pedidos(db) == 1
        assert await fila.processar_fila() >= 1  # tarefa automática despacha
        cancelado = [a for a in _assuntos(config_teste, CLIENTE) if a.endswith("cancelado")]
        assert len(cancelado) == 1
        assert not any("Cliente cancelou" in a for a in _assuntos(config_teste, EMAIL_ADMIN))


class TestEstoqueMinimo:
    async def test_alerta_so_quando_cruza_o_minimo(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        config_teste: Configuracoes, loja: AdminTeste,
    ) -> None:  # fmt: skip
        # Estoque 5, mínimo 4: o pedido de 2 unidades leva o disponível a 3 (cruza o mínimo).
        await db.execute(
            update(Produto).where(Produto.id == compra["produto"].id).values(estoque_minimo=4)
        )
        await db.commit()
        await _finalizar(cliente_pf, compra["escolhas"])
        alertas = [a for a in _assuntos(config_teste, EMAIL_ADMIN) if a.startswith("Estoque baixo")]
        assert len(alertas) == 1

        # Nova compra continua abaixo do mínimo: não repete o alerta.
        await cliente_pf.put(
            f"/api/v1/carrinho/itens/{compra['produto'].id}", json={"quantidade": 1}
        )
        await _finalizar(cliente_pf, compra["escolhas"])
        alertas = [a for a in _assuntos(config_teste, EMAIL_ADMIN) if a.startswith("Estoque baixo")]
        assert len(alertas) == 1


class TestFila:
    async def test_falha_agenda_nova_tentativa_e_depois_desiste(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        monkeypatch: pytest.MonkeyPatch, loja: AdminTeste, config_teste: Configuracoes,
    ) -> None:  # fmt: skip
        class Quebrado:
            async def enviar(self, mensagem: Any) -> None:
                raise ConnectionError("smtp fora do ar")

        monkeypatch.setattr(fila, "obter_enviador_email", Quebrado)
        await _finalizar(cliente_pf, compra["escolhas"])  # a compra NÃO falha por causa do e-mail
        email = await db.scalar(select(EmailSaida).where(EmailSaida.evento == "EM-03"))
        assert email
        await db.refresh(email)
        assert (email.status, email.tentativas, email.ultimo_erro) == (
            "PENDENTE", 1, "ConnectionError",
        )  # fmt: skip
        assert email.proxima_tentativa_em
        espera = email.proxima_tentativa_em - agora_utc()
        assert timedelta(seconds=30) < espera <= timedelta(minutes=1)

        for _ in range(fila.MAXIMO_TENTATIVAS):  # força as demais tentativas
            await db.execute(update(EmailSaida).values(proxima_tentativa_em=agora_utc()))
            await db.commit()
            await fila.processar_fila()
        await db.refresh(email)
        assert (email.status, email.tentativas) == ("FALHOU", fila.MAXIMO_TENTATIVAS)

        situacao = (await loja.cliente.get("/api/v1/admin/emails/situacao")).json()
        assert situacao["falhas"] == 2  # EM-03 e EM-09
        assert situacao["envio_real"] is False

        # SMTP volta: o admin reenvia e o e-mail sai.
        monkeypatch.setattr(fila, "obter_enviador_email", modulo_email.obter_enviador_email)
        reenviado = await loja.cliente.post(f"/api/v1/admin/emails/{email.id}/reenviar")
        assert reenviado.status_code == 200, reenviado.text
        await db.refresh(email)
        assert email.status == "ENVIADO"
        falhas = await loja.cliente.get("/api/v1/admin/emails", params={"status": "FALHOU"})
        assert falhas.json()["total"] == 1

    async def test_dois_processos_nao_enviam_o_mesmo_email(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        monkeypatch: pytest.MonkeyPatch, config_teste: Configuracoes, loja: AdminTeste,
    ) -> None:  # fmt: skip
        import asyncio  # noqa: PLC0415

        monkeypatch.setattr(
            "app.modulos.notificacoes.middleware.processar_fila", lambda: asyncio.sleep(0)
        )
        await _finalizar(cliente_pf, compra["escolhas"])
        assert await db.scalar(select(func.count(EmailSaida.id))) == 2
        resultados = await asyncio.gather(fila.processar_fila(), fila.processar_fila())
        assert sum(resultados) == 2
        assert len([a for a in _assuntos(config_teste, CLIENTE) if "Recebemos" in a]) == 1


class TestSeguranca:
    async def test_emails_com_token_nao_ficam_na_fila(
        self, cliente_pf: AsyncClient, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        # O cadastro (fixture) enviou o EM-01 direto: nada gravado na fila.
        assert ler_emails(config_teste, CLIENTE)[0]["assunto"].startswith("Confirme seu e-mail")
        assert await db.scalar(select(func.count(EmailSaida.id))) == 0

    async def test_nome_malicioso_nao_vira_html(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession, loja: AdminTeste
    ) -> None:
        from app.modulos.usuarios.modelos import Usuario  # noqa: PLC0415

        await db.execute(
            update(Usuario).where(Usuario.email == CLIENTE).values(nome="<img src=x onerror=1>")
        )
        await db.commit()
        await _finalizar(cliente_pf, compra["escolhas"])
        html = await db.scalar(select(EmailSaida.html).where(EmailSaida.evento == "EM-03"))
        assert html
        assert "<img src=x" not in html
        assert "&lt;img" in html

    async def test_rotas_exigem_admin_e_teste_vai_para_o_admin(
        self, cliente_pf: AsyncClient, admin_logado: AdminTeste, config_teste: Configuracoes
    ) -> None:
        assert (await cliente_pf.get("/api/v1/admin/emails")).status_code == 403
        resposta = await admin_logado.cliente.post("/api/v1/admin/emails/teste")
        assert resposta.status_code == 200
        assert _assuntos(config_teste, EMAIL_ADMIN) == ["Teste de envio — Elicibelts"]
        lista = (await admin_logado.cliente.get("/api/v1/admin/emails")).json()
        assert lista["itens"][0]["evento"] == "TESTE"
        assert lista["itens"][0]["status"] == "ENVIADO"
