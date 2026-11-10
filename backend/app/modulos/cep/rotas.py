"""O navegador não acessa o ViaCEP direto (a CSP só permite a própria origem):
a consulta passa pela API, que aplica validação, limite de requisições e cache."""

from fastapi import APIRouter

from app.compartilhado.validadores import somente_digitos
from app.integracoes.cep import EnderecoCep, obter_consultor_cep
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/cep", tags=["CEP"])

LIMITE_CONSULTAS_POR_MINUTO = 30
TAMANHO_CEP = 8


@roteador.get("/{cep}", summary="Busca o endereço de um CEP")
async def consultar_cep(cep: str, ctx: Contexto) -> EnderecoCep:
    digitos = somente_digitos(cep)
    if len(digitos) != TAMANHO_CEP:
        raise DadosInvalidosErro(
            "CEP inválido.", detalhes=[{"campo": "cep", "mensagem": "CEP deve ter 8 dígitos."}]
        )
    limitador.registrar(f"cep:{ctx.ip}", LIMITE_CONSULTAS_POR_MINUTO)
    endereco = await obter_consultor_cep().consultar(digitos)
    if endereco is None:
        raise NaoEncontradoErro("CEP não encontrado.", codigo="CEP_NAO_ENCONTRADO")
    return endereco
