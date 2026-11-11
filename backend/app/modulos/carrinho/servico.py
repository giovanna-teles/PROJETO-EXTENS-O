"""Carrinho (RF-CLI-09/10) e resumo do checkout (RF-CLI-11).

Segurança (doc 05): o navegador envia SOMENTE produto + quantidade. Preços, descontos, frete
e totais são sempre recalculados aqui, a partir do banco.
"""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.integracoes.frete.base import VolumeFrete
from app.modulos.carrinho.esquemas import (
    MAXIMO_ITENS_DISTINTOS,
    CupomAplicado,
    ItemCarrinhoSaida,
    OpcaoFreteSaida,
    ResumoCarrinho,
    ResumoCheckout,
)
from app.modulos.carrinho.modelos import Carrinho, ItemCarrinho
from app.modulos.catalogo.esquemas import ImagemPublica
from app.modulos.catalogo.modelos import Produto
from app.modulos.catalogo.precos import preco_atual, promocao_vigente
from app.modulos.configuracoes.servico import (
    obter_configuracoes_loja,
    obter_configuracoes_pagamento,
)
from app.modulos.descontos import servico as descontos
from app.modulos.descontos.precificacao import (
    CupomNaoAplicavelErro,
    CupomParaPrecificar,
    ItemParaPrecificar,
    Precificacao,
    percentual_de,
    precificar,
)
from app.modulos.frete import servico as frete
from app.modulos.pedidos.formas_pagamento import FormaDisponivel, formas_disponiveis
from app.modulos.usuarios import repositorio as usuarios
from app.modulos.usuarios.esquemas import EnderecoSaida
from app.modulos.usuarios.modelos import Endereco, Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.erros import ErroAplicacao, NaoEncontradoErro, RegraNegocioErro


class QuantidadeIndisponivelErro(RegraNegocioErro):
    codigo = "ESTOQUE_INSUFICIENTE"


def _visivel(produto: Produto) -> bool:
    return produto.eh_ativo and produto.categoria.eh_ativo and produto.marca.eh_ativo


async def _carregar_produtos(db: AsyncSession, ids: list[int]) -> dict[int, Produto]:
    if not ids:
        return {}
    produtos = await db.scalars(
        select(Produto)
        .where(Produto.id.in_(ids))
        .options(
            joinedload(Produto.categoria), joinedload(Produto.marca), selectinload(Produto.imagens)
        )
    )
    return {p.id: p for p in produtos.unique()}


@dataclass
class _Calculo:
    resumo: ResumoCarrinho
    precificacao: Precificacao
    volumes: list[VolumeFrete]
    produtos: dict[int, Produto]
    cupom_codigo: str | None


async def _calcular(
    db: AsyncSession, pedidos: list[tuple[int, int]], cupom_codigo: str | None,
    usuario_id: int | None,
) -> _Calculo:  # fmt: skip
    agora = agora_utc()
    produtos = await _carregar_produtos(db, [pid for pid, _ in pedidos])
    faixas = await descontos.faixas_por_produto(db, list(produtos))

    linhas: list[tuple[Produto, int, int, str | None]] = []  # produto, pedida, efetiva, aviso
    for produto_id, pedida in pedidos:
        produto = produtos.get(produto_id)
        if produto is None:
            continue
        disponivel = max(produto.estoque_disponivel, 0)
        aviso = None
        if not _visivel(produto):
            efetiva, aviso = 0, "Produto indisponível para venda. Remova-o do carrinho."
        elif disponivel == 0:
            efetiva, aviso = 0, "Esgotado no momento. Remova-o do carrinho."
        elif pedida > disponivel:
            efetiva = disponivel
            aviso = f"Só há {disponivel} unidade(s) disponível(is). A quantidade foi ajustada."
        else:
            efetiva = pedida
        linhas.append((produto, pedida, efetiva, aviso))

    entrada = [
        ItemParaPrecificar(
            produto_id=p.id,
            categoria_id=p.categoria_id,
            quantidade=efetiva,
            preco_unitario_centavos=preco_atual(p, agora),
            faixas_quantidade=faixas.get(p.id, ()),
        )
        for p, _, efetiva, _ in linhas
    ]

    cupom: CupomParaPrecificar | None = None
    cupom_erro: str | None = None
    if cupom_codigo:
        try:
            cupom = await descontos.validar_cupom(db, cupom_codigo, usuario_id, agora)
            precificacao = precificar(entrada, cupom)
        except (descontos.CupomInvalidoErro, CupomNaoAplicavelErro) as erro:
            cupom, cupom_erro = None, str(erro)
    if cupom is None:
        precificacao = precificar(entrada)

    por_produto = {item.produto_id: item for item in precificacao.itens}
    itens_saida = []
    volumes = []
    for produto, pedida, efetiva, aviso in linhas:
        calculado = por_produto.get(produto.id)
        principal = produto.imagens[0] if produto.imagens else None
        unitario = preco_atual(produto, agora)
        itens_saida.append(
            ItemCarrinhoSaida(
                produto_id=produto.id, slug=produto.slug, sku=produto.sku, nome=produto.nome,
                imagem=ImagemPublica.model_validate(principal) if principal else None,
                quantidade_solicitada=pedida, quantidade=efetiva,
                estoque_disponivel=max(produto.estoque_disponivel, 0),
                preco_venda_centavos=produto.preco_venda_centavos,
                preco_unitario_centavos=unitario,
                em_promocao=promocao_vigente(produto, agora),
                percentual_desconto_quantidade=(
                    calculado.percentual_desconto_quantidade if calculado else 0
                ),
                preco_final_unitario_centavos=(
                    calculado.preco_unitario_com_desconto_centavos if calculado else unitario
                ),
                total_centavos=calculado.subtotal_centavos if calculado else 0,
                aviso=aviso,
            )
        )  # fmt: skip
        if efetiva:
            volumes.append(
                VolumeFrete(
                    produto_id=produto.id, quantidade=efetiva, peso_gramas=produto.peso_gramas,
                    altura_mm=produto.embalagem_altura_mm, largura_mm=produto.embalagem_largura_mm,
                    comprimento_mm=produto.embalagem_comprimento_mm,
                    valor_unitario_centavos=unitario,
                )
            )  # fmt: skip

    config = await obter_configuracoes_loja(db)
    valor_produtos = precificacao.valor_produtos_centavos
    frete_gratis = config.frete_gratis_valor_minimo_centavos if config.frete_gratis_ativo else None
    resumo = ResumoCarrinho(
        itens=itens_saida,
        quantidade_total=sum(i.quantidade for i in itens_saida),
        subtotal_bruto_centavos=precificacao.subtotal_bruto_centavos,
        desconto_quantidade_centavos=precificacao.desconto_quantidade_centavos,
        subtotal_centavos=precificacao.subtotal_centavos,
        cupom=(
            CupomAplicado(
                codigo=cupom_codigo.strip().upper(),
                descricao=descontos.descrever_cupom(cupom),
                desconto_centavos=precificacao.desconto_cupom_centavos,
            )
            if cupom and cupom_codigo
            else None
        ),
        cupom_erro=cupom_erro,
        valor_produtos_centavos=valor_produtos,
        peso_total_gramas=sum(v.peso_gramas * v.quantidade for v in volumes),
        frete_gratis_a_partir_centavos=frete_gratis,
        falta_para_frete_gratis_centavos=(
            max(frete_gratis - valor_produtos, 0) if frete_gratis is not None else None
        ),
        valor_minimo_pedido_centavos=config.valor_minimo_pedido_centavos,
        possui_ajustes=any(i.aviso for i in itens_saida),
    )
    return _Calculo(
        resumo=resumo,
        precificacao=precificacao,
        volumes=volumes,
        produtos=produtos,
        cupom_codigo=resumo.cupom.codigo if resumo.cupom else None,
    )


async def simular(
    db: AsyncSession, itens: list[tuple[int, int]], cupom: str | None = None,
    usuario_id: int | None = None,
) -> ResumoCarrinho:  # fmt: skip
    """Resumo do carrinho do visitante (guardado no navegador)."""
    return (await _calcular(db, itens, cupom, usuario_id)).resumo


# ------------------------------------------------------------------------- carrinho salvo


async def _obter_carrinho(db: AsyncSession, usuario_id: int) -> Carrinho:
    """Busca ou cria o carrinho do cliente.

    Seguro para requisições simultâneas (ex.: logo após o login, a junção do carrinho e o
    resumo do checkout chegam juntos): se outra requisição criar o carrinho primeiro, a
    violação de unicidade é desfeita só neste trecho (savepoint) e o carrinho existente é usado.
    """
    consulta = select(Carrinho).where(Carrinho.usuario_id == usuario_id)
    carrinho = await db.scalar(consulta)
    if carrinho is not None:
        return carrinho
    try:
        async with db.begin_nested():
            carrinho = Carrinho(usuario_id=usuario_id)
            db.add(carrinho)
    except IntegrityError:
        carrinho = await db.scalar(consulta)
        if carrinho is None:  # pragma: no cover — só ocorreria com o banco inconsistente
            raise
    return carrinho


async def _itens(db: AsyncSession, carrinho_id: int) -> list[ItemCarrinho]:
    return list(
        await db.scalars(
            select(ItemCarrinho)
            .where(ItemCarrinho.carrinho_id == carrinho_id)
            .order_by(ItemCarrinho.id)
        )
    )


async def obter_resumo(db: AsyncSession, usuario: Usuario) -> ResumoCarrinho:
    carrinho = await _obter_carrinho(db, usuario.id)
    itens = [(i.produto_id, i.quantidade) for i in await _itens(db, carrinho.id)]
    resumo = (await _calcular(db, itens, carrinho.cupom_codigo, usuario.id)).resumo
    await db.commit()
    return resumo


async def definir_quantidade(
    db: AsyncSession, usuario: Usuario, produto_id: int, quantidade: int
) -> ResumoCarrinho:
    """RF-CLI-09: adiciona/altera/remove — limitado ao estoque disponível (RN-EST-01)."""
    carrinho = await _obter_carrinho(db, usuario.id)
    itens = {i.produto_id: i for i in await _itens(db, carrinho.id)}
    existente = itens.get(produto_id)
    if quantidade == 0:
        if existente:
            await db.delete(existente)
    else:
        produto = (await _carregar_produtos(db, [produto_id])).get(produto_id)
        if produto is None or not _visivel(produto):
            raise NaoEncontradoErro("Produto não encontrado.")
        disponivel = max(produto.estoque_disponivel, 0)
        if quantidade > disponivel:
            raise QuantidadeIndisponivelErro(
                "Produto esgotado no momento."
                if disponivel == 0
                else f"Só há {disponivel} unidade(s) disponível(is) deste produto."
            )
        if existente:
            existente.quantidade = quantidade
        else:
            if len(itens) >= MAXIMO_ITENS_DISTINTOS:
                raise RegraNegocioErro(
                    f"O carrinho aceita até {MAXIMO_ITENS_DISTINTOS} produtos diferentes.",
                    codigo="LIMITE_CARRINHO",
                )
            db.add(
                ItemCarrinho(carrinho_id=carrinho.id, produto_id=produto_id, quantidade=quantidade)
            )
    await db.flush()
    return await obter_resumo(db, usuario)


async def mesclar(
    db: AsyncSession, usuario: Usuario, itens_visitante: list[tuple[int, int]]
) -> ResumoCarrinho:
    """Junta o carrinho do visitante ao salvo, no login (soma, limitada ao estoque)."""
    carrinho = await _obter_carrinho(db, usuario.id)
    salvos = {i.produto_id: i for i in await _itens(db, carrinho.id)}
    produtos = await _carregar_produtos(db, [pid for pid, _ in itens_visitante])
    for produto_id, quantidade in itens_visitante:
        produto = produtos.get(produto_id)
        if produto is None or not _visivel(produto) or produto.estoque_disponivel <= 0:
            continue
        atual = salvos[produto_id].quantidade if produto_id in salvos else 0
        nova = min(atual + quantidade, produto.estoque_disponivel)
        if produto_id in salvos:
            salvos[produto_id].quantidade = nova
        elif len(salvos) < MAXIMO_ITENS_DISTINTOS:
            salvos[produto_id] = ItemCarrinho(
                carrinho_id=carrinho.id, produto_id=produto_id, quantidade=nova
            )
            db.add(salvos[produto_id])
    await db.flush()
    return await obter_resumo(db, usuario)


async def aplicar_cupom(db: AsyncSession, usuario: Usuario, codigo: str) -> ResumoCarrinho:
    """RN-DES-06: um cupom por pedido — aplicar outro substitui o anterior."""
    carrinho = await _obter_carrinho(db, usuario.id)
    itens = [(i.produto_id, i.quantidade) for i in await _itens(db, carrinho.id)]
    calculo = await _calcular(db, itens, codigo, usuario.id)
    if calculo.resumo.cupom_erro:
        raise descontos.CupomInvalidoErro(calculo.resumo.cupom_erro)
    carrinho.cupom_codigo = codigo.strip().upper()
    await db.commit()
    return calculo.resumo


async def remover_cupom(db: AsyncSession, usuario: Usuario) -> ResumoCarrinho:
    carrinho = await _obter_carrinho(db, usuario.id)
    carrinho.cupom_codigo = None
    await db.flush()
    return await obter_resumo(db, usuario)


async def esvaziar(db: AsyncSession, usuario_id: int) -> None:
    carrinho = await db.scalar(select(Carrinho).where(Carrinho.usuario_id == usuario_id))
    if carrinho:
        await db.execute(delete(ItemCarrinho).where(ItemCarrinho.carrinho_id == carrinho.id))
        carrinho.cupom_codigo = None


# --------------------------------------------------------------------------------- frete


def _opcao_saida(opcao: frete.OpcaoFrete) -> OpcaoFreteSaida:
    return OpcaoFreteSaida.model_validate(opcao, from_attributes=True)


async def cotar_frete(
    db: AsyncSession, cep: str, itens: list[tuple[int, int]], usuario_id: int | None = None,
    cupom: str | None = None,
) -> list[OpcaoFreteSaida]:  # fmt: skip
    """RF-CLI-08: simulação de frete (página do produto e carrinho)."""
    calculo = await _calcular(db, itens, cupom, usuario_id)
    opcoes = await frete.cotar(
        db, cep, calculo.volumes, calculo.precificacao.valor_produtos_centavos
    )
    return [_opcao_saida(o) for o in opcoes]


# ------------------------------------------------------------------------------- checkout


@dataclass
class CheckoutPreparado:
    """Tudo o que o checkout calculou — usado na revisão e, sem recálculo diferente, no pedido."""

    calculo: _Calculo
    enderecos: list[Endereco]
    endereco: Endereco | None
    opcoes_frete: list[OpcaoFreteSaida]
    frete: OpcaoFreteSaida | None
    formas_pagamento: list[FormaDisponivel]
    forma_pagamento: FormaDisponivel | None
    desconto_pagamento_centavos: int
    pendencias: list[str]

    @property
    def total_centavos(self) -> int:
        frete = self.frete.preco_centavos if self.frete else 0
        return (
            self.calculo.resumo.valor_produtos_centavos - self.desconto_pagamento_centavos + frete
        )


async def preparar_checkout(
    db: AsyncSession,
    usuario: Usuario,
    endereco_id: int | None,
    opcao_frete: str | None,
    forma_pagamento: str | None,
) -> CheckoutPreparado:
    """RF-CLI-11: monta a revisão do pedido e lista TODAS as pendências que impedem finalizar."""
    carrinho = await _obter_carrinho(db, usuario.id)
    itens = [(i.produto_id, i.quantidade) for i in await _itens(db, carrinho.id)]
    calculo = await _calcular(db, itens, carrinho.cupom_codigo, usuario.id)
    resumo = calculo.resumo
    pendencias: list[str] = []

    if usuario.email_confirmado_em is None:  # RN-CLI-04
        pendencias.append("Confirme seu e-mail para poder comprar (veja Minha conta).")
    if resumo.quantidade_total == 0:
        pendencias.append("Seu carrinho está vazio.")
    if resumo.possui_ajustes:  # RN-EST-01 / RN-EST-06
        pendencias.append("A disponibilidade de alguns itens mudou. Revise o carrinho.")
    if resumo.cupom_erro:
        pendencias.append(f"Cupom não aplicado: {resumo.cupom_erro} Remova-o do carrinho.")
    minimo = resumo.valor_minimo_pedido_centavos
    if minimo and resumo.quantidade_total and resumo.valor_produtos_centavos < minimo:  # RN-PED-08
        pendencias.append(f"O valor mínimo do pedido é R$ {minimo / 100:.2f}.".replace(".", ","))

    enderecos = await usuarios.listar_enderecos(db, usuario.id)
    endereco = next((e for e in enderecos if e.id == endereco_id), None) or next(
        (e for e in enderecos if e.eh_principal), None
    )
    if endereco is None:
        pendencias.append("Cadastre um endereço de entrega.")

    opcoes: list[OpcaoFreteSaida] = []
    escolhida: OpcaoFreteSaida | None = None
    if endereco and calculo.volumes:
        try:
            opcoes = [
                _opcao_saida(o)
                for o in await frete.cotar(
                    db, endereco.cep, calculo.volumes, calculo.precificacao.valor_produtos_centavos
                )
            ]
        except ErroAplicacao as erro:
            pendencias.append(erro.mensagem)
        escolhida = next((o for o in opcoes if o.codigo == opcao_frete), None)
        if opcoes and escolhida is None:
            pendencias.append("Escolha a forma de entrega.")

    # RN-PAG-01 / RN-DES-04: formas habilitadas pelo admin e desconto da forma escolhida.
    formas = formas_disponiveis(await obter_configuracoes_pagamento(db))
    forma = next((f for f in formas if f.codigo == forma_pagamento), None)
    if not formas:
        pendencias.append("Nenhuma forma de pagamento disponível no momento. Fale com a loja.")
    elif forma is None:
        pendencias.append("Escolha a forma de pagamento.")
    desconto_pagamento = 0
    if forma and forma.percentual_desconto:
        base = resumo.valor_produtos_centavos
        desconto_pagamento = percentual_de(base, forma.percentual_desconto)

    return CheckoutPreparado(
        calculo=calculo,
        enderecos=enderecos,
        endereco=endereco,
        opcoes_frete=opcoes,
        frete=escolhida,
        formas_pagamento=formas,
        forma_pagamento=forma,
        desconto_pagamento_centavos=desconto_pagamento,
        pendencias=pendencias,
    )


async def resumo_checkout(
    db: AsyncSession,
    usuario: Usuario,
    endereco_id: int | None,
    opcao_frete: str | None,
    forma_pagamento: str | None = None,
) -> ResumoCheckout:
    preparado = await preparar_checkout(db, usuario, endereco_id, opcao_frete, forma_pagamento)
    await db.commit()
    return ResumoCheckout(
        carrinho=preparado.calculo.resumo,
        enderecos=[EnderecoSaida.model_validate(e) for e in preparado.enderecos],
        endereco=EnderecoSaida.model_validate(preparado.endereco) if preparado.endereco else None,
        opcoes_frete=preparado.opcoes_frete,
        frete=preparado.frete,
        formas_pagamento=preparado.formas_pagamento,
        forma_pagamento=preparado.forma_pagamento,
        desconto_pagamento_centavos=preparado.desconto_pagamento_centavos,
        total_centavos=preparado.total_centavos,
        pendencias=preparado.pendencias,
        pode_finalizar=not preparado.pendencias,
    )
