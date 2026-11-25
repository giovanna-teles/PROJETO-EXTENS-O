"""Rotas de "Minha conta": /api/v1/minha-conta/..."""

from fastapi import APIRouter, Response, status
from fastapi.responses import JSONResponse

from app.modulos.autenticacao.dependencias import UsuarioLogado, limpar_cookies
from app.modulos.autenticacao.esquemas import Mensagem
from app.modulos.usuarios import repositorio, servico
from app.modulos.usuarios.esquemas import (
    AtualizarPerfil,
    EnderecoEntrada,
    EnderecoSaida,
    ExcluirConta,
    PerfilSaida,
)
from app.nucleo.banco import BancoDados
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/minha-conta", tags=["Minha conta"])


@roteador.get("", summary="Dados do meu cadastro")
async def obter_perfil(autenticado: UsuarioLogado) -> PerfilSaida:
    return PerfilSaida.model_validate(autenticado.usuario)


@roteador.patch("", summary="Atualiza dados do meu cadastro")
async def atualizar_perfil(
    dados: AtualizarPerfil, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> PerfilSaida:
    usuario = await servico.atualizar_perfil(db, autenticado.usuario, dados, ctx)
    return PerfilSaida.model_validate(usuario)


@roteador.get("/enderecos", summary="Lista meus endereços")
async def listar_enderecos(autenticado: UsuarioLogado, db: BancoDados) -> list[EnderecoSaida]:
    enderecos = await repositorio.listar_enderecos(db, autenticado.usuario.id)
    return [EnderecoSaida.model_validate(e) for e in enderecos]


@roteador.post("/enderecos", status_code=status.HTTP_201_CREATED, summary="Cadastra um endereço")
async def criar_endereco(
    dados: EnderecoEntrada, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> EnderecoSaida:
    endereco = await servico.criar_endereco(db, autenticado.usuario, dados, ctx)
    return EnderecoSaida.model_validate(endereco)


@roteador.put("/enderecos/{endereco_id}", summary="Atualiza um endereço")
async def atualizar_endereco(
    endereco_id: int,
    dados: EnderecoEntrada,
    autenticado: UsuarioLogado,
    db: BancoDados,
    ctx: Contexto,
) -> EnderecoSaida:
    endereco = await servico.atualizar_endereco(db, autenticado.usuario, endereco_id, dados, ctx)
    return EnderecoSaida.model_validate(endereco)


@roteador.delete(
    "/enderecos/{endereco_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove um endereço",
)
async def remover_endereco(
    endereco_id: int, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> Response:
    await servico.remover_endereco(db, autenticado.usuario, endereco_id, ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@roteador.post("/enderecos/{endereco_id}/principal", summary="Define o endereço principal")
async def definir_principal(
    endereco_id: int, autenticado: UsuarioLogado, db: BancoDados
) -> EnderecoSaida:
    endereco = await servico.definir_endereco_principal(db, autenticado.usuario, endereco_id)
    return EnderecoSaida.model_validate(endereco)


@roteador.get("/exportar", summary="Baixa todos os meus dados (LGPD)")
async def exportar_dados(autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto) -> JSONResponse:
    dados = await servico.exportar_dados(db, autenticado.usuario, ctx)
    return JSONResponse(
        dados,
        headers={"Content-Disposition": 'attachment; filename="meus-dados-elicibelts.json"'},
    )


@roteador.post("/excluir", summary="Exclui minha conta (LGPD)")
async def excluir_conta(
    dados: ExcluirConta,
    autenticado: UsuarioLogado,
    db: BancoDados,
    ctx: Contexto,
    resposta: Response,
) -> Mensagem:
    await servico.excluir_conta(db, autenticado.usuario, dados.senha, ctx)
    limpar_cookies(resposta)
    return Mensagem(mensagem="Sua conta foi excluída e seus dados pessoais foram anonimizados.")
