"""Etiquetas SIMULADAS — somente desenvolvimento/testes (bloqueado em produção).

Gera um código de rastreio fictício (prefixo "SM", que não existe nos Correios) e uma
etiqueta em PDF com "SIMULADO — NÃO POSTAR". O rastreio fica sempre "postado": a entrega é
confirmada manualmente pelo admin (RN-PED-05).
"""

import secrets
import uuid

from app.compartilhado.pdf import gerar_pdf_texto
from app.integracoes.envio.base import DadosEtiqueta, EtiquetaGerada, PessoaEnvio, Rastreio


def _endereco(pessoa: PessoaEnvio) -> list[str]:
    return [
        f"  {pessoa.nome}",
        f"  {pessoa.logradouro}, {pessoa.numero} {pessoa.complemento or ''}".rstrip(),
        f"  {pessoa.bairro} - {pessoa.cidade}/{pessoa.uf}",
        f"  CEP {pessoa.cep[:5]}-{pessoa.cep[5:]}",
    ]


class EmissorEtiquetasSimulado:
    nome = "SIMULADO"

    def atende(self, servico_codigo: str) -> bool:
        return True

    async def gerar(self, dados: DadosEtiqueta) -> EtiquetaGerada:
        codigo = f"SM{secrets.randbelow(10**9):09d}BR"
        linhas = [
            "SIMULADO - NAO POSTAR (ambiente de desenvolvimento)",
            "",
            f"Pedido {dados.referencia}   {dados.transportadora} {dados.servico_nome}",
            f"Rastreio: {codigo}",
            f"NF-e: {dados.chave_nfe or '-'}",
            f"Peso: {dados.volume.peso_gramas} g",
            "",
            "DESTINATÁRIO",
            *_endereco(dados.destinatario),
            "",
            "REMETENTE",
            *_endereco(dados.remetente),
        ]
        return EtiquetaGerada(
            provedor=self.nome,
            id_externo=f"sim_{uuid.uuid4().hex}",
            transportadora=dados.transportadora,
            servico=dados.servico_nome,
            codigo_rastreio=codigo,
            etiqueta_pdf=gerar_pdf_texto("Etiqueta de envio", linhas),
            custo_centavos=dados.frete_cobrado_centavos,
        )

    async def rastrear(self, id_externo: str) -> Rastreio:
        return Rastreio(
            status="POSTADO",
            codigo_rastreio=None,
            eventos=[{"descricao": "Objeto postado (simulado)."}],
        )
