"""Teste de carga (RNF-01): visitantes navegando na loja ao mesmo tempo.

Executado por `scripts/teste_carga.ps1` (não faz parte do pytest). Meta da Etapa 4:
p95 < 500 ms e menos de 1% de erros com 1.000 usuários simultâneos.

Perfil de navegação (pesos): catálogo com filtros > vitrine/produto > simulação de carrinho.
O frete não entra: ele tem limite de requisições por IP (proteção contra abuso) e todos os
usuários simulados saem do mesmo IP.
"""

import random

from locust import between, task
from locust.contrib.fasthttp import FastHttpUser

PERFIS = ["A", "B", "C", "SPZ", "SPA", "PK", "HTD 8M"]
ORDENACOES = ["relevancia", "menor_preco", "maior_preco", "nome"]


class VisitanteLoja(FastHttpUser):
    wait_time = between(1, 3)  # tempo de "leitura" entre cliques, como uma pessoa real

    def on_start(self) -> None:
        resposta = self.client.get("/api/v1/catalogo/produtos?tamanho=100", name="setup")
        itens = resposta.json().get("itens", []) if resposta.ok else []
        self.produtos = [(p["slug"], p["id"]) for p in itens] or [("x", 1)]

    @task(3)
    def vitrine(self) -> None:
        self.client.get("/api/v1/catalogo/vitrine", name="vitrine")

    @task(5)
    def catalogo_filtrado(self) -> None:
        parametros = {"ordenar": random.choice(ORDENACOES), "pagina": random.randint(1, 2)}
        if random.random() < 0.5:
            parametros["perfil"] = random.choice(PERFIS)
        if random.random() < 0.3:
            parametros["disponivel"] = "true"
        consulta = "&".join(f"{chave}={valor}" for chave, valor in parametros.items())
        self.client.get(f"/api/v1/catalogo/produtos?{consulta}", name="catalogo")

    @task(3)
    def produto(self) -> None:
        slug, _ = random.choice(self.produtos)
        self.client.get(f"/api/v1/catalogo/produtos/{slug}", name="produto")

    @task(1)
    def filtros(self) -> None:
        self.client.get("/api/v1/catalogo/filtros", name="filtros")

    @task(2)
    def simular_carrinho(self) -> None:
        escolhidos = random.sample(self.produtos, k=min(3, len(self.produtos)))
        corpo = {
            "itens": [
                {"produto_id": pid, "quantidade": random.randint(1, 3)} for _, pid in escolhidos
            ]
        }
        self.client.post("/api/v1/carrinho/simular", json=corpo, name="carrinho_simular")
