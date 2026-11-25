"""Pós-venda: NF-e, envio, cancelamento com estorno e devoluções (Etapa 6).

RF-CLI-14, RF-ADM-10/11/12 · RN-PED-04/05, RN-NFE-02/03, RN-DEV-01..08, RN-EST-03/08.
"""

from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import hoje_local
from app.integracoes.envio import EtiquetaGerada, Rastreio
from app.integracoes.nfe.simulado import gerar_xml
from app.modulos.estoque.modelos import MovimentacaoEstoque
from app.modulos.pedidos.modelos import Pedido
from app.modulos.posvenda import envios
from app.modulos.posvenda.modelos import Devolucao, Estorno, NotaFiscal
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes, obter_configuracoes
from testes.conftest import AdminTeste
from testes.fabricas import imagem_png
from testes.integracao.conftest import ADMIN, URL, _estoque, _finalizar
from testes.unitarios.test_posvenda_regras import _dados_emissao

CHAVE_PIX = "maria@exemplo.com.br"
EMPRESA = {
    "razao_social": "Elicibelts Comércio de Correias Ltda", "cnpj": "11.222.333/0001-81",
    "inscricao_estadual": "123.456.789.110", "regime_tributario": "SIMPLES_NACIONAL",
    "telefone": "(11) 3333-4444", "email_atendimento": "sac@elicibelts.com.br",
    "cep": "01310-100", "logradouro": "Avenida Paulista", "numero": "1000",
    "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "sp",
}  # fmt: skip
COMPROVANTE = {"comprovante": ("pix.png", imagem_png(), "image/png")}


@pytest.fixture(autouse=True)
def _emissores_simulados(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVEDOR_NFE", "simulado")
    monkeypatch.setenv("ETIQUETAS_SIMULADAS", "true")
    obter_configuracoes.cache_clear()


async def _pago(c: AsyncClient, compra: dict[str, Any], loja: AdminTeste) -> tuple[int, str]:
    """Pedido de 2 unidades (total R$ 205,00 = 200 − 5% Pix + 15 frete) pago e confirmado."""
    pedido = await _finalizar(c, compra["escolhas"])
    numero = pedido["numero"]
    arquivo = {"arquivo": ("comprovante.png", imagem_png(), "image/png")}
    await c.post(f"{URL}/{numero}/comprovante", files=arquivo)
    pedido_id = (await loja.cliente.get(ADMIN, params={"busca": numero})).json()["itens"][0]["id"]
    confirmado = await loja.cliente.post(f"{ADMIN}/{pedido_id}/confirmar-pagamento", json={})
    assert confirmado.status_code == 200, confirmado.text
    return pedido_id, numero


async def _status(loja: AdminTeste, pedido_id: int, status: str) -> dict[str, Any]:
    resposta = await loja.cliente.post(f"{ADMIN}/{pedido_id}/status", json={"status": status})
    assert resposta.status_code == 200, resposta.text
    return dict(resposta.json())


RASTREIO = {"transportadora": "Correios", "servico": "PAC", "codigo_rastreio": "AB123456789BR"}


async def _entregue(c: AsyncClient, compra: dict[str, Any], loja: AdminTeste) -> tuple[int, str]:
    pedido_id, numero = await _pago(c, compra, loja)
    await _status(loja, pedido_id, "EM_SEPARACAO")
    assert (await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")).status_code == 200
    assert (await loja.cliente.put(f"{ADMIN}/{pedido_id}/envio", json=RASTREIO)).status_code == 200
    await _status(loja, pedido_id, "ENVIADO")
    await _status(loja, pedido_id, "ENTREGUE")
    return pedido_id, numero


class TestNfeEEnvio:
    async def test_fluxo_completo_ate_a_entrega(  # noqa: PLR0915 — jornada completa
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste,
        novo_cliente: Any,
    ) -> None:  # fmt: skip
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await _status(loja, pedido_id, "EM_SEPARACAO")

        # RN-PED-04: não envia sem NF-e e sem rastreio
        sem_nfe = await loja.cliente.post(f"{ADMIN}/{pedido_id}/status", json={"status": "ENVIADO"})
        assert sem_nfe.status_code == 422
        assert sem_nfe.json()["erro"]["codigo"] == "ENVIO_NAO_PERMITIDO"
        sem_etiqueta = await loja.cliente.post(f"{ADMIN}/{pedido_id}/envio/etiqueta")
        assert "NF-e" in sem_etiqueta.json()["erro"]["mensagem"]

        emitida = (await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")).json()
        nota = emitida["posvenda_admin"]["notas_fiscais"][0]
        assert nota["status"] == "AUTORIZADA"
        assert nota["provedor"] == "SIMULADO"
        assert len(nota["chave_acesso"]) == 44
        assert nota["cancelavel_ate"]
        assert emitida["posvenda_admin"]["acoes"]["pode_emitir_nfe"] is False
        de_novo = await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")
        assert de_novo.json()["erro"]["codigo"] == "NFE_NAO_PERMITIDA"

        # Cliente vê a nota e baixa DANFE/XML; outro cliente não.
        detalhe = (await cliente_pf.get(f"{URL}/{numero}")).json()
        assert detalhe["posvenda"]["notas_fiscais"][0]["numero"] == 1
        danfe = await cliente_pf.get(f"{URL}/{numero}/notas/{nota['id']}/danfe")
        assert danfe.status_code == 200
        assert danfe.content.startswith(b"%PDF-")
        assert danfe.headers["cache-control"] == "no-store"
        xml = await cliente_pf.get(f"{URL}/{numero}/notas/{nota['id']}/xml")
        assert nota["chave_acesso"].encode() in xml.content
        async with novo_cliente() as intruso:
            from testes.conftest import ativar_csrf, dados_pf  # noqa: PLC0415

            await intruso.post(
                "/api/v1/auth/cadastro",
                json=dados_pf(email="intruso@exemplo.com.br", cpf="111.444.777-35"),
            )
            ativar_csrf(intruso)
            negado = await intruso.get(f"{URL}/{numero}/notas/{nota['id']}/danfe")
            assert negado.status_code == 404

        etiqueta = (await loja.cliente.post(f"{ADMIN}/{pedido_id}/envio/etiqueta")).json()
        envio = etiqueta["posvenda_admin"]["envio"]
        assert envio["provedor"] == "SIMULADO"
        assert envio["codigo_rastreio"].startswith("SM")
        assert envio["custo_real_centavos"] == 1500
        assert envio["tem_etiqueta"]
        pdf = await loja.cliente.get(f"{ADMIN}/{pedido_id}/envio/etiqueta")
        assert pdf.content.startswith(b"%PDF-")
        manual = await loja.cliente.put(f"{ADMIN}/{pedido_id}/envio", json=RASTREIO)
        assert manual.status_code == 422  # etiqueta do provedor: rastreio vem dele

        enviado = await _status(loja, pedido_id, "ENVIADO")
        assert enviado["enviado_em"]
        assert enviado["posvenda_admin"]["envio"]["status"] == "POSTADO"
        assert "Rastreio: SM" in enviado["historico"][-1]["observacao"]
        cancelar = await cliente_pf.post(f"{URL}/{numero}/cancelar", json={"chave_pix": CHAVE_PIX})
        assert cancelar.json()["erro"]["codigo"] == "CANCELAMENTO_NAO_PERMITIDO"

        entregue = await _status(loja, pedido_id, "ENTREGUE")
        assert entregue["entregue_em"]
        cliente = (await cliente_pf.get(f"{URL}/{numero}")).json()
        assert cliente["posvenda"]["pode_solicitar_devolucao"]
        assert cliente["posvenda"]["arrependimento_ate"]
        assert cliente["posvenda"]["envio"]["status"] == "ENTREGUE"

    async def test_nfe_anexada_manualmente(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        pedido_id, _numero = await _pago(cliente_pf, compra, loja)
        dados = _dados_emissao()
        xml = gerar_xml(dados, "35261111222333000181550010000000071000000017", "135260000000001")
        # A chave acima é inventada: o DV está errado → XML recusado.
        assert (
            await loja.cliente.post(
                f"{ADMIN}/{pedido_id}/nfe/anexar", files={"xml": ("n.xml", xml, "text/xml")}
            )
        ).status_code == 422

        from app.integracoes.nfe.chave import montar_chave  # noqa: PLC0415

        chave = montar_chave(uf="SP", ano_mes="2611", cnpj="11222333000181", serie=1, numero=7,
                             codigo=1)  # fmt: skip
        outro_cliente = gerar_xml(_dados_emissao(documento="11144477735"), chave, "1")
        errado = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/nfe/anexar",
            files={"xml": ("n.xml", outro_cliente, "text/xml")},
        )
        assert "destinatário" in errado.json()["erro"]["mensagem"]

        xml = gerar_xml(dados, chave, "135260000000001")
        sem_pdf = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/nfe/anexar",
            files={
                "xml": ("n.xml", xml, "text/xml"),
                "danfe": ("d.png", imagem_png(), "image/png"),
            },
        )
        assert sem_pdf.status_code == 422  # DANFE precisa ser PDF
        anexada = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/nfe/anexar",
            files={
                "xml": ("n.xml", xml, "text/xml"),
                "danfe": ("d.pdf", b"%PDF-1.4 x", "application/pdf"),
            },
        )
        assert anexada.status_code == 200, anexada.text
        nota = anexada.json()["posvenda_admin"]["notas_fiscais"][0]
        assert (nota["provedor"], nota["numero"], nota["chave_acesso"]) == ("MANUAL", 7, chave)
        assert nota["tem_danfe"]

        # Rastreio informado à mão (etiqueta comprada fora) → enviado.
        await _status(loja, pedido_id, "EM_SEPARACAO")
        rastreio = await loja.cliente.put(
            f"{ADMIN}/{pedido_id}/envio", json={**RASTREIO, "custo_real_centavos": 1890}
        )
        assert rastreio.json()["posvenda_admin"]["envio"]["provedor"] == "MANUAL"
        assert (await _status(loja, pedido_id, "ENVIADO"))["status"] == "ENVIADO"

    async def test_cancelamento_da_nfe_respeita_prazo_e_circulacao(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido_id, _numero = await _pago(cliente_pf, compra, loja)
        nota = (await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")).json()[
            "posvenda_admin"
        ]["notas_fiscais"][0]
        url = f"{ADMIN}/{pedido_id}/nfe/{nota['id']}/cancelar"
        curta = await loja.cliente.post(url, json={"justificativa": "erro"})
        assert curta.status_code == 422  # SEFAZ: mínimo de 15 caracteres

        await db.execute(update(NotaFiscal).values(autorizada_em=agora_utc() - timedelta(hours=25)))
        await db.commit()
        vencida = await loja.cliente.post(url, json={"justificativa": "Valor digitado errado"})
        assert "24 horas" in vencida.json()["erro"]["mensagem"]

        await db.execute(update(NotaFiscal).values(autorizada_em=agora_utc()))
        await db.commit()
        ok = await loja.cliente.post(url, json={"justificativa": "Valor digitado errado"})
        assert ok.json()["posvenda_admin"]["notas_fiscais"][0]["status"] == "CANCELADA"
        # Cancelada a nota, é possível emitir outra.
        nova = await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")
        assert [n["numero"] for n in nova.json()["posvenda_admin"]["notas_fiscais"]] == [1, 2]

    async def test_sem_emissor_e_frete_da_tabela_no_melhor_envio(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        pedido_id, _numero = await _pago(cliente_pf, compra, loja)
        await _status(loja, pedido_id, "EM_SEPARACAO")
        monkeypatch.setenv("PROVEDOR_NFE", "nenhum")
        monkeypatch.setenv("MELHOR_ENVIO_TOKEN", "token-de-teste")
        obter_configuracoes.cache_clear()
        sem = await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")
        assert "anexe o XML" in sem.json()["erro"]["mensagem"]

        monkeypatch.setenv("PROVEDOR_NFE", "simulado")
        obter_configuracoes.cache_clear()
        dados = (await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")).json()
        assert dados["posvenda_admin"]["acoes"]["emissor_etiquetas"] == "MELHOR_ENVIO"
        assert dados["posvenda_admin"]["acoes"]["pode_gerar_etiqueta"] is False
        tabela = await loja.cliente.post(f"{ADMIN}/{pedido_id}/envio/etiqueta")
        assert "tabela de frete manual" in tabela.json()["erro"]["mensagem"]

    async def test_rastreio_automatico_marca_entregue(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste,
        db: AsyncSession, monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        class MelhorEnvioFalso:
            nome = "MELHOR_ENVIO"

            def atende(self, _codigo: str) -> bool:
                return True

            async def gerar(self, dados: Any) -> EtiquetaGerada:
                return EtiquetaGerada(
                    provedor="MELHOR_ENVIO", id_externo="ord-9", transportadora="Correios",
                    servico="SEDEX", codigo_rastreio=None,
                    etiqueta_url="https://melhorenvio.com.br/imprimir/ord-9", custo_centavos=2000,
                )  # fmt: skip

            async def rastrear(self, _id: str) -> Rastreio:
                return Rastreio(
                    status="ENTREGUE", codigo_rastreio="AA9BR",
                    eventos=[{"data": agora_utc(), "descricao": "Objeto entregue"}],
                    entregue_em=agora_utc() - timedelta(hours=1),
                )  # fmt: skip

        from app.modulos.posvenda import esquemas  # noqa: PLC0415

        monkeypatch.setattr(envios, "obter_emissor_etiquetas", MelhorEnvioFalso)
        monkeypatch.setattr(esquemas, "obter_emissor_etiquetas", MelhorEnvioFalso)
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await _status(loja, pedido_id, "EM_SEPARACAO")
        await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")
        sem_empresa = await loja.cliente.post(f"{ADMIN}/{pedido_id}/envio/etiqueta")
        assert "dados da empresa" in sem_empresa.json()["erro"]["mensagem"]
        await loja.cliente.put("/api/v1/admin/configuracoes/empresa", json=EMPRESA)
        gerada = (await loja.cliente.post(f"{ADMIN}/{pedido_id}/envio/etiqueta")).json()
        assert gerada["posvenda_admin"]["envio"]["etiqueta_url"].endswith("ord-9")
        assert gerada["posvenda_admin"]["acoes"]["pode_atualizar_rastreio"]
        sem_codigo = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/status", json={"status": "ENVIADO"}
        )
        assert "código de rastreio" in sem_codigo.json()["erro"]["mensagem"]

        # Atualizar rastreio traz o código; a tarefa automática confirma a entrega.
        await db.execute(update(Pedido).values(status="ENVIADO"))
        await db.commit()
        assert await envios.atualizar_rastreios_pendentes(db) == 1
        detalhe = (await cliente_pf.get(f"{URL}/{numero}")).json()
        assert detalhe["status"] == "ENTREGUE"
        assert detalhe["posvenda"]["envio"]["codigo_rastreio"] == "AA9BR"
        assert detalhe["historico"][-1]["observacao"] == "Entrega confirmada pelo rastreio."
        assert await envios.atualizar_rastreios_pendentes(db) == 0  # nada mais a consultar


class TestCancelamentoComEstorno:
    async def test_cliente_cancela_pedido_pago_e_admin_estorna(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        assert await _estoque(db, compra["produto"].id) == (3, 0)
        detalhe = (await cliente_pf.get(f"{URL}/{numero}")).json()
        assert detalhe["pode_cancelar"]
        assert detalhe["posvenda"]["cancelamento_exige_chave_pix"]

        sem_chave = await cliente_pf.post(f"{URL}/{numero}/cancelar")
        assert sem_chave.json()["erro"]["detalhes"][0]["campo"] == "chave_pix"
        invalida = await cliente_pf.post(f"{URL}/{numero}/cancelar", json={"chave_pix": "123"})
        assert invalida.status_code == 422

        cancelado = (
            await cliente_pf.post(f"{URL}/{numero}/cancelar", json={"chave_pix": CHAVE_PIX})
        ).json()
        assert cancelado["status"] == "CANCELADO"
        estorno = cancelado["posvenda"]["estornos"][0]
        assert (estorno["valor_centavos"], estorno["status"]) == (20500, "PENDENTE")
        assert estorno["aguardando_chave_pix"] is False
        assert "Estorno de R$ 205,00 pendente" in cancelado["historico"][-1]["observacao"]
        assert await _estoque(db, compra["produto"].id) == (5, 0)  # voltou para a venda

        # Chave Pix cifrada no banco (doc 05); o admin a vê para fazer o Pix.
        guardada = await db.scalar(select(Estorno.chave_pix_cifrada))
        assert guardada
        assert CHAVE_PIX not in guardada
        admin = (await loja.cliente.get(f"{ADMIN}/{pedido_id}")).json()["posvenda_admin"]
        assert admin["estornos"][0]["chave_pix"] == CHAVE_PIX
        assert any("Estorno pendente de R$ 205,00" in a for a in admin["alertas"])
        assert any("NF-e" not in a for a in admin["alertas"])

        url = f"{ADMIN}/{pedido_id}/estornos/{estorno['id']}/concluir"
        assert (await loja.cliente.post(url)).status_code == 422  # comprovante obrigatório
        feito = (await loja.cliente.post(url, files=COMPROVANTE)).json()
        assert feito["posvenda_admin"]["estornos"][0]["status"] == "CONCLUIDO"
        assert feito["pagamento"]["status"] == "ESTORNADO"
        assert (await loja.cliente.post(url, files=COMPROVANTE)).status_code == 422
        baixado = await cliente_pf.get(f"{URL}/{numero}/estornos/{estorno['id']}/comprovante")
        assert baixado.content == imagem_png()

    async def test_admin_cancela_e_cliente_informa_chave_depois(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await _status(loja, pedido_id, "EM_SEPARACAO")
        await loja.cliente.post(f"{ADMIN}/{pedido_id}/nfe/emitir")
        cancelado = await _status(loja, pedido_id, "CANCELADO")
        alertas = cancelado["posvenda_admin"]["alertas"]
        assert any("cancele a NF-e" in a for a in alertas)
        assert any("aguardando o cliente informar a chave Pix" in a for a in alertas)

        estorno = (await cliente_pf.get(f"{URL}/{numero}")).json()["posvenda"]["estornos"][0]
        assert estorno["aguardando_chave_pix"]
        url = f"{URL}/{numero}/estornos/{estorno['id']}/chave-pix"
        informado = (await cliente_pf.post(url, json={"chave_pix": "+5511987654321"})).json()
        assert informado["posvenda"]["estornos"][0]["aguardando_chave_pix"] is False
        admin = (await loja.cliente.get(f"{ADMIN}/{pedido_id}")).json()["posvenda_admin"]
        assert admin["estornos"][0]["chave_pix"] == "+5511987654321"

    async def test_pix_automatico_estorna_pelo_gateway(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        pedido = await _finalizar(cliente_pf, {**compra["escolhas"], "forma_pagamento": "PIX"})
        pedido_id = (await loja.cliente.get(ADMIN)).json()["itens"][0]["id"]
        await loja.cliente.post(f"{ADMIN}/{pedido_id}/simular-pagamento", json={})
        detalhe = (await cliente_pf.get(f"{URL}/{pedido['numero']}")).json()
        assert detalhe["posvenda"]["cancelamento_exige_chave_pix"] is False

        cancelado = (await cliente_pf.post(f"{URL}/{pedido['numero']}/cancelar")).json()
        assert cancelado["status"] == "CANCELADO"
        assert cancelado["posvenda"]["estornos"][0]["status"] == "CONCLUIDO"
        assert cancelado["pagamento"]["status"] == "ESTORNADO"
        assert "devolvido pelo gateway" in cancelado["historico"][-1]["observacao"]


class TestDevolucoes:
    async def test_devolucao_parcial_ate_o_pedido_devolvido(  # noqa: PLR0915 — jornada
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido_id, numero = await _entregue(cliente_pf, compra, loja)
        produto_id = compra["produto"].id
        assert await _estoque(db, produto_id) == (3, 0)
        detalhe = (await cliente_pf.get(f"{URL}/{numero}")).json()
        item_id = detalhe["itens"][0]["id"]
        assert detalhe["posvenda"]["itens_devolviveis"] == [
            {"item_pedido_id": item_id, "quantidade": 2}
        ]

        url = f"{URL}/{numero}/devolucoes"
        corpo = {
            "tipo": "ARREPENDIMENTO", "motivo": "Comprei o modelo errado.",
            "itens": [{"item_pedido_id": item_id, "quantidade": 1}],
        }  # fmt: skip
        assert (await cliente_pf.post(url, json=corpo)).json()["erro"]["detalhes"][0][
            "campo"
        ] == "chave_pix"
        demais = {
            **corpo,
            "chave_pix": CHAVE_PIX,
            "itens": [{"item_pedido_id": item_id, "quantidade": 3}],
        }
        assert "indisponível" in str((await cliente_pf.post(url, json=demais)).json())
        outro_item = {
            **corpo,
            "chave_pix": CHAVE_PIX,
            "itens": [{"item_pedido_id": 999, "quantidade": 1}],
        }
        assert (await cliente_pf.post(url, json=outro_item)).status_code == 422

        solicitada = await cliente_pf.post(url, json={**corpo, "chave_pix": CHAVE_PIX})
        assert solicitada.status_code == 201, solicitada.text
        devolucao = solicitada.json()["posvenda"]["devolucoes"][0]
        assert devolucao["status"] == "SOLICITADA"
        assert "recebida" in solicitada.json()["historico"][-1]["observacao"]  # RN-DEV-05

        # Admin: valor sugerido proporcional (produtos pagos R$ 190 ÷ 2 = R$ 95)
        base = f"{ADMIN}/{pedido_id}/devolucoes/{devolucao['id']}"
        admin = (await loja.cliente.get(f"{ADMIN}/{pedido_id}")).json()["posvenda_admin"]
        assert admin["devolucoes"][0]["valor_sugerido_centavos"] == 9500
        alto = await loja.cliente.post(
            f"{base}/aprovar",
            json={
                "instrucoes_envio": "Poste nos Correios com o código 123.",
                "valor_estorno_centavos": 999999,
            },
        )
        assert alto.status_code == 422
        recebida_cedo = await loja.cliente.post(
            f"{base}/receber",
            json={"itens": [{"item_id": devolucao["itens"][0]["id"], "destino": "VENDAVEL"}]},
        )
        assert recebida_cedo.json()["erro"]["codigo"] == "DEVOLUCAO_SITUACAO_INVALIDA"
        aprovada = await loja.cliente.post(
            f"{base}/aprovar", json={"instrucoes_envio": "Poste nos Correios com o código 123."}
        )
        assert aprovada.json()["posvenda_admin"]["devolucoes"][0]["valor_estorno_centavos"] == 9500
        cliente = (await cliente_pf.get(f"{URL}/{numero}")).json()["posvenda"]
        assert (
            cliente["devolucoes"][0]["instrucoes_envio"] == "Poste nos Correios com o código 123."
        )

        recebida = await loja.cliente.post(
            f"{base}/receber",
            json={"itens": [{"item_id": devolucao["itens"][0]["id"], "destino": "VENDAVEL"}]},
        )
        assert recebida.status_code == 200, recebida.text
        assert await _estoque(db, produto_id) == (4, 0)  # 1 unidade voltou para a venda
        estorno = recebida.json()["posvenda_admin"]["estornos"][0]
        assert (estorno["valor_centavos"], estorno["status"]) == (9500, "PENDENTE")
        assert any("NF-e de devolução" in a for a in recebida.json()["posvenda_admin"]["alertas"])
        concluido = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/estornos/{estorno['id']}/concluir", files=COMPROVANTE
        )
        assert concluido.json()["posvenda_admin"]["devolucoes"][0]["status"] == "ESTORNADA"
        assert concluido.json()["status"] == "ENTREGUE"  # ainda falta 1 unidade

        # Segunda devolução (defeito) da unidade restante: estorno do saldo, com frete.
        defeito = await cliente_pf.post(
            url,
            json={
                "tipo": "DEFEITO", "motivo": "A correia rachou no primeiro uso.",
                "data_constatacao": hoje_local().isoformat(), "chave_pix": CHAVE_PIX,
                "itens": [{"item_pedido_id": item_id, "quantidade": 1}],
            },
        )  # fmt: skip
        segunda = defeito.json()["posvenda"]["devolucoes"][1]
        assert defeito.json()["posvenda"]["pode_solicitar_devolucao"] is False
        base = f"{ADMIN}/{pedido_id}/devolucoes/{segunda['id']}"
        admin = (await loja.cliente.get(f"{ADMIN}/{pedido_id}")).json()["posvenda_admin"]
        assert admin["devolucoes"][1]["valor_sugerido_centavos"] == 11000  # 205 − 95
        await loja.cliente.post(
            f"{base}/aprovar", json={"instrucoes_envio": "Use a etiqueta anexa."}
        )
        await loja.cliente.post(
            f"{base}/receber",
            json={"itens": [{"item_id": segunda["itens"][0]["id"], "destino": "AVARIADO"}]},
        )
        assert await _estoque(db, produto_id) == (4, 0)  # avariado não volta à venda
        tipos = list(
            await db.scalars(select(MovimentacaoEstoque.tipo).order_by(MovimentacaoEstoque.id))
        )
        assert tipos[-2:] == ["DEVOLUCAO", "PERDA"]  # RN-EST-08
        admin = (await loja.cliente.get(f"{ADMIN}/{pedido_id}")).json()["posvenda_admin"]
        final = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/estornos/{admin['estornos'][1]['id']}/concluir",
            files=COMPROVANTE,
        )
        assert final.json()["status"] == "DEVOLVIDO"
        assert sum(e["valor_centavos"] for e in final.json()["posvenda_admin"]["estornos"]) == 20500

        # Listas e contadores do admin
        lista = (await loja.cliente.get("/api/v1/admin/devolucoes")).json()
        assert [d["status"] for d in lista["itens"]] == ["ESTORNADA", "ESTORNADA"]
        assert lista["itens"][0]["pedido_numero"] == numero
        assert (await loja.cliente.get("/api/v1/admin/estornos/pendentes")).json() == []

    async def test_prazos_recusa_e_pedido_nao_entregue(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        url = f"{URL}/{numero}/devolucoes"
        item_id = (await cliente_pf.get(f"{URL}/{numero}")).json()["itens"][0]["id"]
        corpo = {
            "tipo": "ARREPENDIMENTO", "motivo": "Não preciso mais da peça.",
            "chave_pix": CHAVE_PIX, "itens": [{"item_pedido_id": item_id, "quantidade": 2}],
        }  # fmt: skip
        assert (await cliente_pf.post(url, json=corpo)).json()["erro"][
            "codigo"
        ] == "DEVOLUCAO_NAO_PERMITIDA"

        await db.execute(
            update(Pedido).values(status="ENTREGUE", entregue_em=agora_utc() - timedelta(days=8))
        )
        await db.commit()
        vencido = await cliente_pf.post(url, json=corpo)
        assert vencido.json()["erro"]["codigo"] == "PRAZO_DEVOLUCAO_ENCERRADO"

        defeito = {**corpo, "tipo": "DEFEITO", "data_constatacao": hoje_local().isoformat()}
        solicitada = (await cliente_pf.post(url, json=defeito)).json()
        devolucao_id = solicitada["posvenda"]["devolucoes"][0]["id"]
        assert solicitada["posvenda"]["itens_devolviveis"] == []

        pendencias = (await loja.cliente.get("/api/v1/admin/posvenda/pendencias")).json()
        assert pendencias == {"devolucoes_solicitadas": 1, "estornos_pendentes": 0}
        filtrada = await loja.cliente.get(
            "/api/v1/admin/devolucoes", params={"status": "SOLICITADA"}
        )
        assert filtrada.json()["total"] == 1

        base = f"{ADMIN}/{pedido_id}/devolucoes/{devolucao_id}"
        assert (
            await loja.cliente.post(f"{base}/recusar", json={"justificativa": "curta"})
        ).status_code == 422
        recusada = await loja.cliente.post(
            f"{base}/recusar", json={"justificativa": "Defeito causado por instalação incorreta."}
        )
        assert recusada.json()["posvenda_admin"]["devolucoes"][0]["status"] == "RECUSADA"
        cliente = (await cliente_pf.get(f"{URL}/{numero}")).json()["posvenda"]
        assert cliente["devolucoes"][0]["justificativa_recusa"].startswith("Defeito causado")
        assert cliente["itens_devolviveis"][0]["quantidade"] == 2  # recusada libera os itens
        assert await db.scalar(select(Devolucao.status)) == "RECUSADA"


class TestDadosDaEmpresa:
    async def test_admin_salva_e_site_exibe(
        self, admin_logado: AdminTeste, cliente: AsyncClient
    ) -> None:
        url = "/api/v1/admin/configuracoes/empresa"
        vazio = (await admin_logado.cliente.get(url)).json()
        assert vazio["dados_completos"] is False
        assert vazio["provedor_nfe"] == "simulado"

        invalido = await admin_logado.cliente.put(url, json={"cnpj": "11.111.111/1111-11"})
        assert invalido.status_code == 422
        salvo = (await admin_logado.cliente.put(url, json=EMPRESA)).json()
        assert salvo["dados_completos"] is True
        assert (salvo["cnpj"], salvo["uf"], salvo["telefone"]) == (
            "11222333000181", "SP", "+551133334444",
        )  # fmt: skip

        publico = (await cliente.get("/api/v1/configuracoes/empresa")).json()
        assert publico["razao_social"] == "Elicibelts Comércio de Correias Ltda"
        assert "regime_tributario" not in publico
        assert "nfe_serie" not in publico
