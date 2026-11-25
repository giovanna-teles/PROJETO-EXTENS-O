"""Configurações da aplicação, lidas de variáveis de ambiente / arquivo `.env`.

Nenhum segredo fica no código (doc 06, "NUNCA fazer" #1): tudo vem do ambiente.
"""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz do repositório: backend/app/nucleo/config.py -> sobe 3 níveis.
RAIZ_PROJETO = Path(__file__).resolve().parents[3]


class Ambiente(StrEnum):
    """Ambientes de execução suportados."""

    DESENVOLVIMENTO = "desenvolvimento"
    TESTE = "teste"
    PRODUCAO = "producao"


class Configuracoes(BaseSettings):
    """Parâmetros técnicos do sistema. Parâmetros de negócio ficam na tabela `configuracoes`."""

    model_config = SettingsConfigDict(
        env_file=RAIZ_PROJETO / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ambiente: Ambiente = Ambiente.DESENVOLVIMENTO
    nome_aplicacao: str = "Elicibelts"
    nivel_log: str = "INFO"

    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{(RAIZ_PROJETO / 'dados' / 'elicibelts.db').as_posix()}",
        description="URL do banco. Para migrar a PostgreSQL basta trocar este valor (RNF-11).",
    )

    # Endereço público da loja — usado nos links enviados por e-mail.
    url_publica: str = "http://localhost:5173"

    # Origens liberadas no CORS — usado apenas em desenvolvimento (Vite em outra porta).
    origens_cors: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Pasta com o build do React servido pela própria API (mesma origem em produção).
    caminho_frontend_dist: Path = RAIZ_PROJETO / "frontend" / "dist"

    # ---- Segurança (doc 05)
    # Chave Fernet para cifrar dados sensíveis (ex.: segredo do 2FA). Se ausente, é gerada e
    # guardada em `caminho_chave_local` (fora do Git). Em produção, prefira a variável de ambiente.
    chave_criptografia: str | None = None
    caminho_chave_local: Path = RAIZ_PROJETO / "dados" / ".chave_criptografia"
    sessao_cliente_minutos: int = 480  # 8 h de inatividade
    sessao_admin_minutos: int = 30
    cookie_seguro: bool | None = None  # None = automático (somente em produção)
    limite_tentativas_por_minuto: int = 5  # login/recuperação de senha por IP + e-mail
    limite_cadastros_por_minuto: int = 5  # cadastros por IP
    argon2_tempo: int = 3
    argon2_memoria_kib: int = 65536
    argon2_paralelismo: int = 4

    # ---- Arquivos enviados (fotos de produtos — públicas; comprovantes — PRIVADOS)
    pasta_imagens: Path = RAIZ_PROJETO / "dados" / "imagens"
    pasta_comprovantes: Path = RAIZ_PROJETO / "dados" / "comprovantes"
    tamanho_maximo_imagem_mb: int = 5

    # ---- Pagamentos (ADR-06). "simulado" só existe fora da produção (desenvolvimento/testes).
    gateway_pagamento: Literal["nenhum", "simulado"] = "nenhum"
    webhook_segredo: str | None = None  # segredo HMAC para validar avisos do gateway (RN-PAG-05)
    intervalo_tarefas_segundos: int = 60  # tarefas automáticas (expiração de pedidos, rastreio)

    # ---- Pós-venda (Etapa 6). Documentos PRIVADOS: XML/DANFE da NF-e, etiquetas e comprovantes
    # de estorno — ficam fora da pasta pública e só saem por rotas autenticadas.
    pasta_documentos: Path = RAIZ_PROJETO / "dados" / "documentos"
    # NF-e (RN-NFE-02): "simulado" gera notas SEM VALOR FISCAL, só fora da produção. O provedor
    # real (Focus NFe, NFE.io, PlugNotas…) entra quando a PO definir (pendência P-07).
    provedor_nfe: Literal["nenhum", "simulado"] = "nenhum"
    # Etiquetas: com MELHOR_ENVIO_TOKEN usa o Melhor Envio; "etiquetas_simuladas" é só para
    # desenvolvimento/testes. Sem nenhum dos dois, o admin informa o rastreio à mão.
    etiquetas_simuladas: bool = False
    # SOMENTE PARA TESTES NESTE COMPUTADOR: botão na tela de login que gera o código 2FA do
    # administrador (dispensa o aplicativo do celular). Anula a proteção do 2FA — por isso é
    # proibido em produção (a aplicação não inicia) e só atende pedidos vindos do localhost.
    gerador_2fa_teste: bool = False
    # 2FA (aplicativo autenticador) obrigatório no login do administrador (RF-ADM-01).
    # EXIGIR_2FA_ADMIN=false desliga: o admin entra só com e-mail e senha. MENOS SEGURO —
    # com o site na internet, quem descobrir a senha entra na área administrativa.
    exigir_2fa_admin: bool = True

    # ---- Integrações (adaptadores — ADR-06)
    # E-mail (Etapa 7). "console" grava em arquivo (desenvolvimento); "smtp" envia de verdade.
    # A senha SMTP NUNCA fica no código nem no banco: só na variável SMTP_SENHA (pendência P-08).
    provedor_email: Literal["console", "smtp"] = "console"
    pasta_emails: Path = RAIZ_PROJETO / "dados" / "emails"
    smtp_host: str | None = None
    smtp_porta: int = 587
    smtp_usuario: str | None = None
    smtp_senha: str | None = None
    smtp_seguranca: Literal["starttls", "ssl", "nenhuma"] = "starttls"
    smtp_tempo_limite_segundos: float = 20.0
    email_remetente: str = "Elicibelts <nao-responda@elicibelts.invalid>"
    email_responder_para: str | None = None  # ex.: e-mail de atendimento da loja
    provedor_cep: Literal["viacep", "simulado"] = "viacep"
    # Melhor Envio (agregador de frete — RN-FRE-02). O token NUNCA fica no código nem no banco:
    # só nesta variável de ambiente. Sem token, o sistema usa a tabela de frete manual.
    melhor_envio_token: str | None = None
    melhor_envio_ambiente: Literal["sandbox", "producao"] = "sandbox"
    melhor_envio_user_agent: str = "Elicibelts"

    # ---- Backup (RNF-08, RF-ADM-23): diário e automático, retenção de 30 dias. Recomenda-se
    # copiar a pasta para outro disco ou nuvem (OneDrive, Google Drive, HD externo).
    pasta_backups: Path = RAIZ_PROJETO / "dados" / "backups"
    retencao_backups_dias: int = 30
    backup_automatico: bool = True

    # ---- LGPD: versões vigentes dos documentos aceitos no cadastro
    versao_termos: str = "1.0"
    versao_privacidade: str = "1.0"

    @model_validator(mode="after")
    def _proibir_atalhos_em_producao(self) -> "Configuracoes":
        if self.ambiente == Ambiente.PRODUCAO and self.gerador_2fa_teste:
            raise ValueError("GERADOR_2FA_TESTE não pode ser usado com AMBIENTE=producao.")
        return self

    @property
    def eh_producao(self) -> bool:
        return self.ambiente == Ambiente.PRODUCAO

    @property
    def eh_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def usar_cookie_seguro(self) -> bool:
        return self.cookie_seguro if self.cookie_seguro is not None else self.eh_producao


@lru_cache
def obter_configuracoes() -> Configuracoes:
    """Retorna a instância única (cacheada) das configurações."""
    return Configuracoes()
